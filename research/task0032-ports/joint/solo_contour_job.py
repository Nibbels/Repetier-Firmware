"""Offline RF2000-X44 fixture. Absolute dimensions and credited V2 packet data."""
import struct


LAYERS=16
# Travel to the origin of the contour, then three segments per side. One Z move
# between layers. The E coordinate and XYZ destinations are absolute.
MODES={'steady':(940,0),'pause':(940,500),'mesh':(3317,0),'mesh-pause':(3317,500),
       'mesh-drain':(3317,1000),'mesh-z':(3317,1000),'mesh-overlap':(3317,852)}
PAUSE_INDEX=104
FRAME=640


def pause_index(name):
    return {'mesh-drain':24,'mesh-z':15,'mesh-overlap':15}.get(name,PAUSE_INDEX)


def path(x0):
    """Integer hundredths of mm, E in 64ths. No integration of rounded deltas."""
    if x0!=940:
        yield 'X',x0,None
    yield 'Y',127,None
    e=0
    for layer in range(LAYERS):
        if layer:
            yield 'Z',20+12*layer,None
        for axis,zero,d in [('X',x0,52),('Y',127,41),('X',x0+156,-52),('Y',250,-41)]:
            for j in (1,2,3):
                e+=1
                yield axis,zero+j*d,e


def packets(x0):
    from solo_endpoint_binary import encoded
    out=[]
    for n,(axis,target,e) in enumerate(path(x0),15):
        flags=0x1185|(8<<'XYZ'.index(axis))
        if e is None:
            data=struct.pack('<HHHHff',flags,0,n,1,target/100,300 if axis=='Z' else 5880)
        else:
            data=struct.pack('<HHHHfff',flags|64,0,n,1,target/100,e/64,5880)
        out.append(encoded(data))
    for op in (400,114):
        out.append(encoded(struct.pack('<HHHH',0x1083,0,15+len(out),op)))
    out.append(encoded(struct.pack('<HHHHi',0x1483,0,15+len(out),104,0)))
    return out
