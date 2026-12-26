"""Retain authored grain direction and physical repeat on exposed and folded faces."""
import numpy as np

def condition(faces, coords, span=None, scale=1., max_aspect=3.35):
    """Correct only outlier triangles. Preserve winding, atlas quadrant and local grain.

    Treat a planar triangle as two coordinates in its own tangent frame. The polar
    factor of its UV derivative keeps rotation and handedness without the shear.
    For atlas leaves, keep the centre and fit inside the original atlas cell.
    """
    x=np.asarray([f[0] for f in faces],float)*scale
    if not len(x):return 0
    uv=np.asarray(coords,dtype=float).reshape(-1,3,2)
    assert len(x)==len(uv)
    v=x[:,1:]-x[:,:1]
    norm=np.linalg.norm(v[:,0],axis=1)
    a=np.zeros((len(x),2,2))
    a[:,0,0]=norm
    a[:,1,0]=np.sum(v[:,0]*v[:,1],axis=1)/np.maximum(1e-12,norm)
    a[:,1,1]=np.linalg.norm(np.cross(v[:,0],v[:,1]),axis=1)/np.maximum(1e-12,norm)
    if np.any(a[:,1,1]<1e-10):raise ValueError('Cannot unwrap a degenerate triangle')
    jac=np.linalg.solve(a,uv[:,1:]-uv[:,:1])
    sv=np.linalg.svd(jac,compute_uv=False)
    mask=sv[:,0]>max_aspect*sv[:,1]
    if span:
        stretch=np.sqrt(sv[:,0]*sv[:,1])*span
        mask|=(stretch<.81)|(stretch>1.41)
    if not mask.any():return 0
    left,s,right=np.linalg.svd(jac[mask])
    rot=left@right
    # Keep every island on its original side of the tangent frame.
    local=np.zeros_like(uv[mask])
    local[:,1:]=(a[mask]@rot)
    mid=(local.max(1)+local.min(1))/2
    local-=mid[:,None]
    original=uv[mask].mean(1)
    if span:
        local/=span
        room=np.max(abs(local),axis=1)
        # Keep the existing phase unless this small face straddles a tile boundary.
        original=np.where(room<.4998,np.clip(original,room+.0001,1-room-.0001),original)
    else:
        # Tree atlases bake one spray per quadrant. Bark uses the complete tile.
        pitch=.5 if span is None else 1.
        origin=np.floor(original/pitch)*pitch
        mag=np.minimum(np.sqrt(s[:,0]*s[:,1]),(.492*pitch)/np.max(abs(local),axis=(1,2)))
        local*=mag[:,None,None]
        room=np.max(abs(local),axis=1)+.006*pitch
        original=np.clip(original,origin+room,origin+pitch-room)
    uv[mask]=local+original[:,None]
    coords[:]=list(map(tuple,uv.reshape(-1,2)))
    return int(mask.sum())

