"""Closed grass builders. Every blade or bunch has a capped footprint on the support."""
from __future__ import annotations

import math
import random
from io import BytesIO

import numpy as np
from PIL import Image

import materials
from kit_geometry import Kit, tint

ROLE = "GrassGrowth"
TIERS = ("near", "mid", "far")


def blade_maps(folder, bank):
    """Tile across a rib. V is root to tip. Vertex colors carry species and maturity."""
    name = "live_blade"
    if name not in bank:
        v, u = (np.indices((128, 128)) + .5) / 128
        rib = np.cos(math.tau * u)
        veins = np.sin(math.tau * (7 * u + .21 * np.sin(math.tau * v)))
        light = 240 - 7 * rib + 3 * veins
        dx = .25 * np.sin(math.tau * u) + .07 * veins
        bank[name] = [
            materials.encode(np.stack((light, light + 4, light - 5), -1)),
            materials.encode((1 + np.stack((dx, 0 * dx, np.sqrt(1 - dx ** 2)), -1)) * 127.5),
            materials.encode(np.stack((255 + 0 * dx, 154 + 15 * rib + 6 * veins, 0 * dx), -1)),
        ]
        for key, png in zip(("color", "normal", "orm"), bank[name]):
            (folder / f"{name}_{key}.png").write_bytes(png)
        orm = Image.open(BytesIO(bank[name][2]))
        for index, key in ((1, "roughness"), (2, "metalness")):
            orm.getchannel(index).save(folder / f"{name}_{key}.png")
    return bank[name][0]


def level(px, previous=None, grazing=False):
    """Trial pixel cutovers with a 15% Schmitt band in each direction."""
    px *= 1.35 if grazing else 1
    near = 6.8 if previous == "near" else 9.2 if previous else 8
    mid = 2.3 if previous == "far" else 1.7 if previous else 2
    return "near" if px > near else "mid" if px >= mid else "far"


def resident(current, requested, ready, verified):
    """Never retire the last valid mesh on an incomplete or rejected stream request."""
    if requested in ready and requested in verified:
        return requested
    return current if current in ready and current in verified else "far" if "far" in ready and "far" in verified else None


def blend(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


class Batch:
    """Keep every connected solid in a single streaming cell and a single primitive."""
    def __init__(self, origin, height, texture, seed, settings, stud):
        self.kit = Kit()
        self.faces = self.kit.groups[ROLE]
        self.stud = stud
        self.uv = self.kit.uv[ROLE] if texture is not None else None
        if texture is not None:
            self.kit.textures[ROLE] = texture
        self.origin = origin
        self.height = height
        self.seed = seed
        self.settings = settings

    def face(self, a, b, c, ca, cb, cc, uv):
        # A local interleaved stream avoids allocating a Kit for every blade.
        u, v, w = b[0]-a[0], b[1]-a[1], b[2]-a[2]
        x, y, z = c[0]-a[0], c[1]-a[1], c[2]-a[2]
        p, q, r = v*z-w*y, w*x-u*z, u*y-v*x
        length = math.hypot(p, q, r)
        if not length:
            raise ValueError("zero area grass face at " + str(a))
        self.faces.append(((a, b, c), (p/length, q/length, r/length), (ca, cb, cc)))
        if self.uv is not None:
            self.uv.extend(uv)

    def solid(self, base, top, color, tip=None):
        # Base vertices are counter-clockwise in XZ, hence downward-facing in XYZ.
        # Face zero encodes the first three roots. The remaining roots are reached
        # through the base fan, allowing readback without transient vertex labels.
        n = len(base)
        dark, mid, light = tint(color, .48), tint(color, .91), tint(color, 1.22)
        cap = ((.12, .84), (.81, .84), (.37, .09))
        for j in range(1, n-1):
            self.face(base[0], base[j], base[j+1], dark, dark, dark, cap)
        if top:
            for i, a in enumerate(base):
                j = (i + 1) % n
                ct = mid if tip else light
                self.face(a, top[i], top[j], dark, ct, ct, ((.05,.97),(.12,.31),(.88,.31)))
                self.face(a, top[j], base[j], dark, ct, dark, ((.05,.97),(.88,.31),(.95,.97)))
        if tip:
            for i, a in enumerate(top or base):
                ring = top or base
                low = mid if top else dark
                self.face(a, tip, ring[(i+1) % n], low, light, low, ((.1,.87),(.5,.03),(.9,.87)))
        else:
            # Diagonal 0..2 is a valley. Corners 1 and 3 remain distinct peaks.
            self.face(top[0], top[2], top[1], mid, mid, light, cap)
            self.face(top[0], top[3], top[2], mid, light, mid, cap)

    def grow(self, x, z, rx, rz, tier, edge_dist, lane, slope, fraction, moisture, merged):
        """One deterministic fan, ridged bundle or broad two-peak parent.

        rx and rz bound growth in XZ. On a clipped piece they use the radius of an
        inscribed circle, including tiny islands that miss every grid center.
        """
        local_seed = self.seed ^ round(x * 131071) * 92821 ^ round(z * 131071) * 68917
        rng = random.Random(local_seed)
        opts = self.settings
        phase = .13 * math.sin(z*.22) + .55 * math.sin(.23*x+.12*z) + .32 * math.cos(.49*z-.17*x)
        light = .5 + .5 * math.sin(.135*x-.07*z+phase)
        wet = min(1, moisture + .24 * (1 + math.sin(z*.173+x*.04)))
        shade = .7 if opts["kind"] == "under-canopy" else 1
        wear = max(0, 1-edge_dist/.68, lane)
        height = opts["height"] * (.93+.19*phase+.11*wet) * rng.uniform(.81, 1.16) * (1-.62*wear)
        height = max(.045, height)
        dry = max(0, min(1, light * .57 - wet * .42 + rng.random()*.16))
        color = blend(opts["color"], (198, 173, 95), dry)
        color = tint(color, (.8+.16*light+.12*rng.random()) * shade)
        wind = math.radians(opts.get("wind", 18)) + phase*.46
        lean = .14+.21*wear
        dx, dz = lean*math.cos(wind) + slope[0], lean*math.sin(wind) + slope[1]
        ox, oy, oz = self.origin
        start = len(self.faces)
        # All roots use real support samples. Keep the blade origin tile-local
        # so extremely thin wedges survive float32 storage far from the origin.
        def foot(u, v):
            a, b = x + rx*u, z + rz*v
            return (a-ox, self.height(a,b)-oy, b-oz)

        def tuft(u, v, w, d, tall, stepped=False):
            ring = [foot(u+w*a, v+d*b) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
            top = []
            for i, (a,b,c) in enumerate(ring):
                if stepped:
                    top.append((a, b+tall, c))
                else:
                    # Sloping flanks leave irregular valleys and negative space.
                    f = (.49, .79, .59, .86)[i] * rng.uniform(.94, 1.06)
                    sx = rng.uniform(.59, .82)
                    sz = rng.uniform(.64, .81)
                    top.append((x-ox+(a-x+ox)*sx+rx*dx*.21, b+tall*f, z-oz+(c-z+oz)*sz+rz*dz*.21))
            self.solid(ring, top, color)

        def blade(angle, length, width, folded, tone, spread):
            a, b = math.cos(angle), math.sin(angle)
            u, v = .27*a, .27*b
            # Triangular section with a raised rib and a bent, narrowing second ring.
            # Local radial X and perpendicular Z form a right-handed XZ frame.
            uv = [(-.35, -1), (.65, 0), (-.35, 1)]
            base = [foot(u+width*(a*s-b*t), v+width*(b*s+a*t)) for s,t in uv]
            center_y = self.height(x+rx*u,z+rz*v)-oy
            bend_x = min(.62, max(-.62, a*spread + .32*dx))
            bend_z = min(.62, max(-.62, b*spread + .32*dz))
            tip = (x-ox + rx*(u+bend_x), center_y+length, z-oz + rz*(v+bend_z))
            upper = []
            if folded:
                upper = [(x-ox + rx*(u+.25*bend_x+.65*width*(a*s-b*t)),
                          center_y+.56*length,
                          z-oz + rz*(v+.25*bend_z+.65*width*(b*s+a*t))) for s,t in uv]
            self.solid(base, upper, tone, tip)

        if self.stud:
            n = 3 if tier == "near" else 2
            for j in range(n):
                # Disjoint stepped solids, no shared internal faces.
                tuft((2*j+1-n)*fraction/n, 0, fraction*.95/n, fraction*rng.uniform(.88, .99),
                     height*(1 if j == 1 else .54 if not j else .78), True)
        elif tier == "near":
            yaw = rng.uniform(0, math.tau)
            for j,scale in enumerate((1, .54, .88, .69, .43)):
                old = j == 4 and rng.random() < .46
                blade(yaw + math.tau*j/5 + rng.uniform(-.23,.23), height*scale*rng.uniform(.9,1.1),
                      rng.uniform(.18,.28), j < 3, blend(color,(167,133,75),.71) if old else color,
                      rng.uniform(.24,.54))
            if dry > .38 and height > .45 and rng.random() < .14:
                blade(wind, height*1.33, .077, True, (196,171,104), .09)
        elif not merged:
            # A single cell at middle distance still resolves individual
            # leaves. Spend the same 20/12 faces on a splayed five/three-leaf
            # bunch instead of enlarging the two-peak field mesh to blade size.
            count = 5 if tier == "mid" else 3
            yaw = rng.uniform(0, math.tau)
            for j in range(count):
                angle = yaw + math.tau*j/count + rng.uniform(-.18,.18)
                scale = (.92,.54,.78,1,.48)[j]
                blade(angle, height*scale*rng.uniform(.91,1.06),rng.uniform(.19,.31),
                      False,tint(color,rng.uniform(.89,1.08)),rng.uniform(.26,.5))
        else:
            tuft(0, 0, fraction*rng.uniform(.91,.99), fraction*rng.uniform(.91,.99), height)
            if tier == "mid":
                for direction in (wind, wind+2.36):
                    blade(direction, height*rng.uniform(.73,1.14), .23, False, color, .48)
        return len(self.faces)-start, height
