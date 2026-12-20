"""Shallow vignettes in normalized window coordinates. Never add these to real rooms."""


def furnish(k, use, depth, lit, rng, full, head=1.1):
    def block(x, y, z, w, h, d, col, role="Display"):
        k.box(role, col, (x, y, z), (w, h, d))

    wall = (174, 121, 79) if lit else (74, 77, 82)
    oak = (98, 58, 38)
    dark = (39, 33, 38)
    linen = (220, 193, 150)
    block(0, (head - 0.1) / 2, depth, 1.13, head + 0.1, 0.018, wall, "RoomBack")
    for side in (-1, 1):
        block(0.556 * side, (head - 0.1) / 2, depth / 2, 0.02, head + 0.1, depth, wall)
        block(0, head if side > 0 else -0.1, depth / 2, 1.1, 0.018, depth, oak if side < 0 else linen)
    z = depth - 0.038
    block(-0.18, 0.65, z, 0.38, 0.34, 0.038, dark)
    block(-0.18, 0.65, z - 0.024, 0.333, 0.287, 0.012, (145, 117, 87))
    block(
        -0.18,
        0.65,
        z - 0.032,
        0.295,
        0.245,
        0.007,
        rng.choice([(57, 92, 91), (115, 68, 63), (83, 90, 111)]),
    )
    if not full:
        return
    # Work surface or upholstered furniture.
    z = depth * 0.56
    if use in ("house", "bedroom", "hotel", "apartment", "living"):
        bed = use in ("bedroom", "hotel")
        block(-0.12, 0.18, z, 0.66, 0.3, 0.22 if bed else 0.16, (102, 83, 66))
        block(-0.12, 0.32, z, 0.68, 0.095, 0.24 if bed else 0.18, linen)
        if not bed:
            block(-0.12, 0.39, z + 0.09, 0.68, 0.3, 0.04, (131, 90, 72))
        for x in (-0.32, 0.06):
            block(x, 0.414, z + 0.03, 0.16, 0.11, 0.062, (179, 112, 77))
    elif use in ("office", "lab", "laboratory"):
        block(-0.07, 0.3, z, 0.81, 0.06, 0.18, oak)
        for x in (-0.36, 0.22):
            block(x, 0.11, z, 0.06, 0.35, 0.13, oak)
        block(-0.1, 0.41, z, 0.045, 0.2, 0.025, dark)
        block(-0.1, 0.558, z, 0.336, 0.226, 0.025, dark)
        block(-0.1, 0.558, z - 0.014, 0.304, 0.193, 0.004, (94, 153, 174))
        block(0.22, 0.245, z - 0.13, 0.19, 0.34, 0.038, (67, 58, 51))
    else:
        for j in range(3):
            y = 0.095 + j * 0.223
            block(0, y, z, 0.85, 0.03, 0.17, oak)
            for i in range(6):
                x = -0.36 + i * 0.144
                c = rng.choice([(98, 140, 88), (192, 108, 58), (218, 167, 93), linen])
                bottle = use in ("bar", "pub", "restaurant")
                h = rng.uniform(0.073, 0.127)
                block(x, y + 0.016 + h / 2, z, 0.063 if bottle else 0.105, h, 0.07, c)
                if bottle:
                    block(x, y + 0.035 + h, z, 0.025, 0.05, 0.026, c)
    block(0.318, 0.38, z, 0.16, 0.65, 0.1, oak)
    block(0.318, 0.76, z, 0.025, 0.15, 0.023, dark)
    block(
        0.318,
        0.85,
        z,
        0.171,
        0.135,
        0.105,
        (255, 196, 107) if lit else linen,
        "Glow" if lit else "Display",
    )
