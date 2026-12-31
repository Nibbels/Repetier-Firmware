"""X44 #2995. Compare complete 16-layer histories, including an idle Z correction."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_contour_e as flow, solo_contour_wire as wire, solo_contour_xyz as xyz

job=xyz.job


def supply(data):
    """What was actually left when transmission resumed?"""
    name=data['case']
    _,ms=job.MODES[name]
    rows=data['retired']
    empty=[r for r in rows[:-1] if r[1]==0]
    if rows[-1][1] or len(empty)!=int(name=='mesh-z'):
        raise ValueError('Unexpected drain history',name)
    if not ms:
        return dict(drains=0)
    start=data['gap']
    resume=data['packets'][job.pause_index(name)][1]
    if resume-start!=ms*16000:
        raise ValueError('Different interruption')
    levels=[r[1] for r in rows if start<=r[0]<resume]
    if not levels:
        raise ValueError('Missing retirement in gap')
    result=dict(drains=len(empty),minimumAtRetirement=min(levels))
    if not empty:
        return result
    row,=empty
    t=row[0]
    if not start<=t<resume or row[2:5]!=[5054,194,403] or row[8:]!=[403,410,0,-4,-7]:
        raise ValueError('Different Z transition at drain',row)
    # No new V2 command is even on the wire. The idle service must finish
    # precisely the outstanding correction, with XY and E already at rest.
    settle=[(u,a,pos) for u,a,pos,high,_,_ in data['pulses'] if high and t<u<resume]
    if ([(a,pos) for _,a,pos in settle]!=[(2,True)]*3 or row[5:8]!=[53,0,0]
            or any(t<u<resume and high for u,_,high,_ in data['extruder'])):
        raise ValueError('Unexpected idle movement',settle)
    first=next(r for r in data['pulses'] if r[0]>=resume and r[3])
    if first[1:3]!=[0,True] or first[0]<=data['packets'][job.pause_index(name)][2]:
        raise ValueError('Different restart')
    return dict(**result,emptyAt=t,settledAt=settle[-1][0],resumeAt=resume,
                idleCorrection=3,firstX=first[0])


def elapsed(rows,corners):
    # The reference distance is the nominal XY contour, excluding approach.
    # Measure wall time between queue retirements, including all 15 rises.
    begin=next(r[0] for r in rows if r[3]==xyz.xy(127))
    total=corners[-1][0]-begin
    rises=[(a,b) for a,b in zip(rows,rows[1:]) if b[9]!=a[9]]
    if ([a for a,_ in rises]!=corners[3:-1:4] or len(rises)!=15 or
            any(a[2:4]!=b[2:4] or b[9]-a[9] not in (153,154) for a,b in rises)):
        raise ValueError('Different layer changes')
    z=sum(b[0]-a[0] for a,b in rises)
    if not 0<z<total:
        raise ValueError('Different contour duration')
    return dict(clocks=total,riseClocks=z,meanXYmmPerS=round(89.28*16000000/total,4))


def check(data):
    credit=wire.check(data)
    corners=xyz.check(data)
    e=flow.check(data,corners)
    supply_state=supply(data)
    net=842 if job.MODES[data['case']][0]==3317 else 840
    if e['net']!=net or data['depth']!=40:
        raise ValueError('Different ECMP or queue peak')
    return dict(wire=credit,supply=supply_state,extrusion=e,
                endXYZ=data['states'][-1]['xyz'],peakQueue=data['depth'],
                duration=elapsed(data['retired'],corners))


def compare(root):
    if not __debug__:
        raise ValueError('Assertions required')
    results={}
    for name in job.MODES:
        data=json.loads((root/name).read_bytes())
        if data['case']!=name:
            raise ValueError('Mislabeled trial')
        results[name]=check(data)
    return dict(build=2995,releaseProof=False,physicalAcceptance=False,
                corners=sum(r['extrusion']['corners'] for r in results.values()),results=results)


if __name__=='__main__':
    root,=sys.argv[1:]
    print('SOLO_LAYERS',json.dumps(compare(Path(root)),sort_keys=True))
