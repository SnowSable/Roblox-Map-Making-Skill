"""Physical material profiles. Generated pigment, microheight and response share the same features."""
import math
import numpy as np

# base pigment, angular exponent, ledge spacing, joint depth, lithology
FAMILIES={
 'sandstone':((187,111,72),.60,3.4,.09,'sandstone'),
 'granite':((154,148,146),.74,6.8,.13,'granite'),
 'basalt':((83,87,97),.83,9.4,.075,'basalt'),
 'limestone':((202,186,149),.61,4.3,.11,'limestone'),
 'slate':((106,120,130),.53,1.8,.07,'slate'),
 'marble':((216,208,193),.68,7.8,.048,'marble'),
 'volcanic':((89,73,68),.92,3.7,.17,'volcanic'),
 'moss':((120,133,97),.79,5.4,.12,'granite'),
 'coastal':((136,119,103),.88,4.8,.12,'limestone'),
 'glacial':((162,187,206),.77,7.1,.09,'granite'),
 'desert':((189,104,64),.58,3.8,.092,'sandstone'),
 'alpine':((137,131,126),.64,5.3,.16,'granite')}
ALIASES={'ice':'glacial','rock':'granite','lava':'volcanic','soil':'desert','mesa':'sandstone'}
def identify(kind):
    name=ALIASES.get(kind,kind)
    if name not in FAMILIES:raise ValueError('Unknown geological profile '+str(kind))
    return name
SPAN={'geo_'+k:8 for k in FAMILIES}
SPAN.update({'cut_trail':6,'salt_oak':6,'dry_sand':8,'tidal_silt':6,'frost_stone':6})
def field(kind,n,noise,x,y,grain,chips,zone):
    """Height is a periodic authoring field in relative relief units. No baked key light."""
    tau=math.tau
    bend=.015*noise(4,6)+.005*noise(11,16)
    drift=noise(7,11)
    pigment=223+10*zone+6*drift+8*grain
    relief=.04*chips+.018*grain
    rough=.8+.03*zone
    tint=.03*zone
    if kind=='salt_oak':
        stripe=np.sin(tau*(12*y+.14*drift+.28*zone))
        stain=np.clip(zone+.28*drift+.45,0,1)
        return pigment+11*stripe-32*stain,relief+.07*stripe,rough-.39*stain,tint
    if kind in ('cut_trail','dry_sand','tidal_silt'):
        fine=noise(75,128)
        low=np.cos(tau*(12*y+2*bend+.12*drift))
        stain=np.clip(.63+zone*.45,0,1) if kind=='tidal_silt' else 0.
        return pigment+9*fine+5*low-35*stain,relief+.032*low+.02*fine,rough-.36*stain,tint
    name=kind[4:] if kind!='frost_stone' else 'glacial'
    rock=FAMILIES[name][4]
    ridge=lambda s,p:np.maximum(0,np.cos(tau*s))**p
    ledge=ridge(y*7+2*bend+.055*drift,14)
    cracks=ridge(x*3+2*bend+.045*drift,65)*np.clip(.46+noise(5),0,1)
    pits=np.clip((-chips-1.04)*1.7,0,1)
    if rock=='sandstone':
        lamina=noise(5,81)+.42*noise(13,172)
        flow=np.sin(tau*(23*y+6*bend+.135*drift))
        relief+=.065*lamina+.038*flow-.14*ledge-.10*cracks
        pigment+=10*lamina+6*flow-27*ledge-21*cracks
        tint+=.044*drift
    elif rock=='granite':
        crystals=np.tanh(1.7*noise(125))+.5*np.sign(grain)
        relief+=.04*crystals-.14*cracks
        pigment+=16*crystals-33*cracks
        rough-=.12*np.clip(crystals,0,1)
    elif rock=='basalt':
        split=ridge(8*x+2*bend,26)
        relief+=.042*noise(72,8)-.17*split
        pigment-=18*split+20*pits
    elif rock=='limestone':
        groove=noise(47,6)
        relief+=.06*groove-.15*pits-.11*cracks
        pigment+=9*groove-25*pits-23*cracks
    elif rock=='slate':
        shear=ridge(17*y-3*x+2*bend,6)
        relief-=.16*shear+.04*ledge
        pigment-=24*shear
        rough-=.18+.04*shear
    elif rock=='marble':
        vein=ridge(x+2*y+.15*drift+.28*zone,28)
        pigment-=55*vein
        rough-=.22
        relief=.016*grain-.012*vein
    else:
        bubbles=np.clip((-noise(65)-.74)*1.5,0,1)
        pigment-=35*pits+40*bubbles
        relief-=.18*pits+.25*bubbles
    if name=='moss':
        moss=np.clip(.45+.92*zone+.25*grain,0,1)
        tint-=.36*moss
        relief+=.07*moss*grain
        pigment-=37*moss
    if name=='glacial':
        relief=.33*relief+.034*noise(4,111)
        rough-=.24
    if name=='coastal':rough-=.22*np.clip(.5+zone,0,1)
    if name=='desert':pigment-=15*np.clip(noise(41,5),0,1)
    if name=='alpine':relief-=.18*cracks+.08*pits
    return pigment,relief,rough,tint

