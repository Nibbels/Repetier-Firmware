"""X44 #2995, bound local mesh publications and required correction progress."""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from fractions import Fraction
from math import ceil, floor
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_mesh as mesh, zqueue_sense as sense

MIN,MAX = -2**31,2**31-1
SETTLED = 'settled'


def band(values,low=MIN,high=MAX):
    if not (type(values) is tuple and len(values)==2 and all(type(v) is int for v in values)
            and low<=values[0]<=values[1]<=high):
        raise ValueError('Expected inclusive integer interval')
    return values


@dataclass(frozen=True)
class Profile:
    """Already admitted XY coordinates in calibrated steps, positive depths by Y row."""
    x: tuple
    y: tuple
    depths: tuple
    reference: int = 0
    manual: int = 0

    def __post_init__(self):
        for axis in (self.x,self.y):
            if (type(axis) is not tuple or not 2<=len(axis)<=255
                    or any(type(v) is not int or not MIN<=v<=MAX for v in axis)
                    or any(a>=b for a,b in zip(axis,axis[1:]))):
                raise ValueError('Invalid calibrated axis')
        nx,ny = len(self.x),len(self.y)
        if (2*(nx+ny+nx*ny)>1472 or type(self.depths) is not tuple or len(self.depths)!=ny
                or any(type(row) is not tuple or len(row)!=nx for row in self.depths)
                or any(type(v) is not int or not 0<=v<=65535 for row in self.depths for v in row)
                or min(map(min,self.depths))!=0):
            raise ValueError('Invalid measured depths')
        mesh.interval(self.relief,reference=self.reference,manual=self.manual)

    @property
    def relief(self):
        return max(map(max,self.depths))


def sample(axis,values,p,exact=False):
    j = bisect_left(axis,p)
    if not j:
        return values[0]
    if j==len(axis):
        return values[-1]
    a,b = values[j-1],values[j]
    d,w = p-axis[j-1],axis[j]-axis[j-1]
    return a+(b-a)*Fraction(d,w) if exact else mesh.interpolate(a,b,d,w)


def cuts(axis,bounds):
    a,b = bounds
    return (a,)+axis[bisect_right(axis,a):bisect_left(axis,b)]+(b,)


def axis_band(axis,values,bounds):
    """Extrema of a truncated piecewise interpolation occur at ends or knots."""
    samples = [sample(axis,values,p) for p in cuts(axis,bounds)]
    return min(samples),max(samples)


def local_depth(profile,x,y):
    rows = tuple(tuple(-v for v in row) for row in profile.depths)
    spans = tuple(axis_band(profile.x,row,x) for row in rows)
    lo = axis_band(profile.y,tuple(a for a,b in spans),y)[0]
    hi = axis_band(profile.y,tuple(b for a,b in spans),y)[1]
    # Opposite row slopes can make the independent extremes very loose.
    # Exact unrounded bilinear corners plus <2 steps of truncation error.
    corners = []
    for u in cuts(profile.x,x):
        column = tuple(sample(profile.x,row,u,True) for row in rows)
        corners.extend(sample(profile.y,column,v,True) for v in cuts(profile.y,y))
    lo,hi = max(lo,floor(min(corners))-1),min(hi,ceil(max(corners))+1)
    assert lo<=hi
    return lo,hi


def targets(profile,x,y,z,fade=(1,sense.SCALE),live=(0,300)):
    """Enclose all publications in this box. The two row extremes need not coincide."""
    x,y = band(x),band(y)
    z0,z1 = band(z)
    f0,f1 = band(fade,1,sense.SCALE)
    s0,s1 = band(live,0,300)
    lo,hi = local_depth(profile,x,y)
    shapes = []
    if z0<0:
        shapes.append(mesh.CLEARANCE)
    if z0<=0<=z1:
        shapes.extend((lo+mesh.CLEARANCE,hi+mesh.CLEARANCE))
    if z1>0:
        shapes.extend((mesh.shape(lo,max(z0,1),f1,profile.relief),
                       mesh.shape(hi,z1,f0,profile.relief)))
    return (min(shapes)+mesh.offset(s0,profile.reference,profile.manual),
            max(shapes)+mesh.offset(s1,profile.reference,profile.manual))


def path(goals,initial,progress=0,repeat=False):
    """Arbitrary publications per box. Count only successful updates within that box."""
    if type(goals) is not tuple or not goals or type(repeat) is not bool:
        raise ValueError('Expected a nonempty tuple of target intervals')
    credits = progress if type(progress) is tuple else (progress,)*len(goals)
    if len(credits)!=len(goals):
        raise ValueError('One progress bound per box required')
    def run(start):
        a,b = band(start)
        peak,first = 0,None
        for i,(goal,p) in enumerate(zip(goals,credits),1):
            lo,hi = band(goal)
            pending = max(hi-lo,hi-a,b-lo)
            if pending>MAX:
                raise ValueError('Signed correction distance outside the arithmetic domain')
            if pending>sense.WAIT and first is None:
                first = i
            peak = max(peak,pending)
            if p==SETTLED:
                a,b = lo,hi
            elif type(p) is int and p>=0:
                a,b = min(lo,a+p),max(hi,b-p)
            else:
                raise ValueError('Expected confirmed progress or settlement')
        return dict(peak=peak,margin=sense.WAIT-peak,firstOver=first,start=start,final=(a,b),
                    admitted=first is None)
    result = run(initial)
    if repeat:
        # The complete lower transfer is min(c,a+P) or a constant, upper dual.
        # The hull of initial and final is already an inductive loop invariant.
        a,b = result['final']
        cover = min(a,initial[0]),max(b,initial[1])
        result = run(cover)
        assert cover[0]<=result['final'][0]<=result['final'][1]<=cover[1]
    return result


def minimum(goals,initial,repeat=False):
    """Least uniform credit proving this path. None if even settlement is insufficient."""
    def ok(p):
        return path(goals,initial,p,repeat)['admitted']
    if not ok(SETTLED):
        return None
    low,high = -1,sense.WAIT
    while low+1<high:
        mid = (low+high)//2
        if ok(mid):
            high = mid
        else:
            low = mid
    assert ok(high) and (not high or not ok(high-1))
    return high


def examples():
    # Calibrated 150 XY steps/mm, 80 mm knot spacing. Synthetic profile.
    axis = (0,12000,24000)
    profile = Profile(axis,axis,((0,260,520),(60,340,630),(150,430,810)))
    patch = targets(profile,(0,2400),(0,2400),(200,500),(300,360),(0,180))
    diagonal = []
    for i in range(20):
        xy = (1200*i,1200*(i+1))
        diagonal.append(targets(profile,xy,xy,(200+50*i,250+50*i),(260,320),(0,25)))
    loop = tuple(diagonal+diagonal[::-1])
    edge = tuple(targets(profile,(x,x),(0,0),(300,300),(320,320),(0,0)) for x in range(600,24001,600))
    return profile,patch,loop,edge


def check(root: Path):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    mesh.check(root)
    files = sense.sources(Path(root))
    mesh.ordered(files,'BedMeshProfile.h','pageSize = 64;', 'sectorSize = 1536;',
                 'payloadCapacity = sectorSize - pageSize;', '2UL * (uint32_t(x) + y + uint32_t(x) * y)')
    mesh.ordered(files,'BedMesh.cpp','InterruptProtectedBlock lock;',
                 'x=Printer::xyMotion.nominalStepsLocked(X_AXIS);',
                 'y=Printer::xyMotion.nominalStepsLocked(Y_AXIS);','z=Printer::zMotion.nominalStepsLocked();',
                 'layers.fadeStartSteps(),','getZMeshShape(x,y);','Printer::zOffset.effectiveSteps();',
                 'InterruptProtectedBlock lock;','Printer::zMotion.requestCorrection(result.zCorrectionSteps);')
    mesh.ordered(files,'ZMotion.h','correctionSettledLocked() const { return appliedCorrection_ == correctionTarget_; }')
    profile,patch,loop,edge = examples()
    assert profile.relief==810 and patch==(-64,230)
    assert path((patch,),patch,repeat=True)['margin']==26
    assert edge==tuple((-13*i,-13*i) for i in range(1,41))
    p = minimum(loop,loop[0],True)
    result = path(loop,loop[0],p,True)
    assert (p,result['peak'],result['start'],result['final'])==(27,314,(-255,32),(-255,32))
    assert path(loop,loop[0],26,True)['peak']==332
    assert path(loop,loop[0],SETTLED,True)['peak']==138
    assert minimum(edge,(0,0))==6 and minimum(edge,(0,0),True) is None
    assert path(edge,(0,0),5)['peak']==325 and sense.delays(-520,-195,True,False)
    return dict(relief=profile.relief,patch=patch,loopCredit=p,loopPeak=result['peak'],
                edgeCredit=6,conditional=True,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=2 or not __debug__:
        raise SystemExit('wait_mesh_local.py SOURCE with assertions')
    print('WAIT_MESH_LOCAL',check(Path(sys.argv[1])))
