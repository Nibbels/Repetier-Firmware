"""X44 #2995. Match signed port travel to the 64 absolute design corners."""
from bisect import bisect_left
from itertools import groupby
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_contour_job as job, wait_job

START=120474342
ORIGIN=[1432,0,256]


def xy(hundredths):
    return (hundredths*15238+5000)//10000


def reference(x0):
    """Integer design dimensions, independent of the V2 encoder and queue."""
    mesh=wait_job.profile()
    for layer in range(16):
        z=((20+12*layer)*1280+50)//100
        for u,v in ((x0+156,127),(x0+156,250),(x0,250),(x0,127)):
            x,y=xy(u),xy(v)
            height=next(wait_job.heights(mesh,[x],y))
            yield x,y,z,wait_job.mesh.shape(height,z,256,mesh.relief)


def positions(pulses,rows,end):
    """Replay rising STEP edges. Match the first retirement after each XY turn."""
    edges=[(t,axis,1 if positive else -1)
           for t,axis,positive,high,_,_ in pulses if t>START and high]
    if (not edges or edges[-1][0]>=end or any(a[0]>=b[0] for a,b in zip(edges,edges[1:]))
            or any(axis not in (0,1,2) for _,axis,_ in edges)):
        raise ValueError('Invalid STEP history')
    times=[r[0] for r in rows]
    if not times or not START<times[0]<=times[-1]<end or any(t>=u for t,u in zip(times,times[1:])):
        raise ValueError('Invalid queue history')
    xyz=ORIGIN.copy()
    i=0
    for row in rows:
        while i<len(edges) and edges[i][0]<row[0]:
            _,axis,direction=edges[i]
            xyz[axis]+=direction
            i+=1
        motor,nominal,direct,_,applied=row[8:]
        if row[2:5]!=xyz or xyz[2]!=motor or direct or motor!=nominal+applied:
            raise ValueError('Different port or Z balance',row)
    if i!=len(edges):
        raise ValueError('Unaccounted motion after last retirement')
    legs=[]
    for _,group in groupby((r for r in edges if r[1]!=2),key=lambda r:r[1:]):
        first,*rest=group
        last=rest[-1] if rest else first
        j=bisect_left(times,last[0])
        if j==len(rows) or (legs and legs[-1][0]>=first[0]):
            raise ValueError('No retirement at a turn')
        legs.append(rows[j])
    return legs


def check(data):
    x0,_=job.MODES[data['case']]
    end=data['checkpoints'][-2]
    legs=positions(data['pulses'],data['retired'],end[1])
    entry=[[xy(x0),0]] if x0!=940 else []
    entry.append([xy(x0),xy(127)])
    if len(legs)!=64+len(entry) or [r[2:4] for r in legs[:-64]]!=entry:
        raise ValueError('Different approach or turn count')
    corners=legs[-64:]
    for j,(row,(x,y,z,offset)) in enumerate(zip(corners,reference(x0),strict=True),1):
        if row[2:5]!=[x,y,z+offset] or row[9:]!=[z,0,offset,offset]:
            raise ValueError('Different corner',j,row,x,y,z,offset)
    final=data['states'][-1]
    expected=[xy(x0),xy(127),2560]
    if (end[2:5]!=expected or final['xyz']!=expected or final['z']!=[2560,2560,0,0,0]
            or final['xy']!=expected[:2]*2 or final['queued'] or final['lines']):
        raise ValueError('Not settled after M400')
    return corners
