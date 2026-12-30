"""X44 #2995. Project clipped Timer1 work onto the three F5880 profiles."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
from math import ceil, floor
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

PORTS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PORTS),str(PORTS.parent/'task0044-lookahead'),
                str(PORTS.parents[1]/'tools/task0032')]
import solo_e_inputs as inputs
from joint import step_capacity_clip as clip

book = inputs.book
UNIT,RHO = book.UNIT,book.AUTO
PRICE = clip.PERIOD          # credited work, NOT physical time
FIRST,FOLLOW = clip.f.FIRST,clip.f.PERIOD
f = book.f32


def ranges(job,low,high):
    """E counts per line over any admissible incoming quantizer remainder."""
    if type(low) is not int or type(high) is not int or not 33<=low<=high<=300:
        raise ValueError('Require integer M221 in 33..300')
    _,x0,targets,base = job
    scale = f(152.38)
    last = floor(f(f(x0)*scale)+.5)
    prior = 0.
    lo,hi = f(f(low/100)*f(.30)),f(high/100)
    for (x,e),(n,_,_) in zip(targets,base,strict=True):
        end = floor(f(x*scale)+.5)
        diff = f(e-prior)
        assert abs(end-last)==n and diff>0
        # The production order is (delta * flow) * stepsPerMm.
        yield n,floor(f(f(diff*lo)*280)),ceil(f(f(diff*hi)*280))
        prior,last = e,end


def worst(n,low,high):
    """Positive counts increase d. Zero gets no work, even on a long line."""
    if any(type(x) is not int for x in (n,low,high)) or not 0<=low<=high<n:
        raise ValueError('Forward E with X primary required')
    d = PRICE*(UNIT+RHO)*high-UNIT*clip.credit('X',n,high)
    return (0,0) if not low and d<0 else (d,high)


def envelope(lines):
    charged = []
    values = []
    for n,lo,hi in lines:
        d,e = worst(n,lo,hi)
        values.append(d)
        charged.append(('X',n,e,RHO))
    if not values:
        raise ValueError('Empty geometry')
    peak = clip.excess(values,True)
    # Maximizing d may select E=0 on *every* line. Keep the final
    # positive booking and the clipped-work end corrections regardless.
    units = (PRICE+FIRST+clip.PARTIAL)*UNIT+PRICE*RHO+peak
    upper = 1+clip.f.ceil(units,PRICE*UNIT)
    if any(e for _,_,e,_ in charged):
        assert clip.bound(charged,repeat=True)==(upper,0)
    if upper>16382:
        raise ValueError('Insufficient E admission headroom')
    # Fixed forward threshold b(a), including ECMP. For d=1 with the
    # wrong direction no unconditional last-pulse bound is claimed.
    return dict(peakUnits=peak,upper=upper,withinOne=FIRST+(upper-2)*FOLLOW,
                fullIfAlignedOrTwoMissing=FIRST+(upper-1)*FOLLOW)


def host(jobs,archive):
    """Run the existing C++ probe against the pinned archive's own sources."""
    with archive.open('rb') as stream:
        if file_digest(stream,'sha256').hexdigest()!=book.DIGEST:
            raise ValueError('Require original Arduino #2995 ZIP')
    with TemporaryDirectory() as work, ZipFile(archive) as z:
        _,timing = book.timing(z)
        assert (timing['first'],timing['block'])==(FIRST,FOLLOW)
        root = Path(work)
        source = root/'Repetier'
        source.mkdir()
        for name in ('Commands.cpp','Motion.cpp','MotionPlanner.cpp','StepExecutor.cpp',
                     'RFx000Defaults.h','Configuration.h','MotionNumericDomain.h',
                     'ExtrusionPlanner.h','PreparedQueuedProfile.h','PreparedDirectProfile.h',
                     'StopTailEnergy.h','FastRoot98.h','DigitCompensation.h'):
            directive,data = z.read(book.BOARD+'/build/sketch/'+name).split(b'\n',1)
            assert directive.startswith(b'#line 1 "')
            (source/name).write_bytes(data)
        rows = inputs.probe(root,jobs)
        count = 0
        for job in jobs:
            for m in range(33,301):
                for i,(n,lo,hi) in enumerate(ranges(job,m,m),15):
                    x,b,e,gain,cap,line = map(int,next(rows).split())
                    assert (x,b,line)==(n,hi,i) and lo<=e<=hi and 0<=gain<=cap
                    count += 1
            for _ in range(25,501):
                assert 0<int(next(rows))<=31250
        assert next(rows,None) is None and count==137484
        return count


def check(archive=None):
    if not __debug__:
        raise ValueError('Enable assertions')
    assert (UNIT,RHO,PRICE,clip.PARTIAL,FIRST,FOLLOW)==(8388608,419431,2604,2190,19585,6666)
    assert clip.COST['X']==(1045,46) and clip.f.LAST==54
    jobs = list(inputs.inputs())
    assert [job[0] for job in jobs]==['short','mixed','long']
    fixed,variable = {},{}
    for job in jobs:
        name = job[0]
        groups = {}
        for m in range(33,301):
            result = envelope(ranges(job,m,m))
            key = '229-300' if name=='mixed' and m>=229 else (
                   '33-228' if name=='mixed' else '33-300')
            assert groups.setdefault(key,result)==result
            assert result['upper']==(15 if key=='229-300' else 11)
        fixed[name] = groups
        variable[name] = envelope(ranges(job,33,300))
        assert variable[name]['upper']==(26 if name=='mixed' else 11)
    return dict(fixed=fixed,variable=variable,conditional=True,releaseProof=False,
                clippedGraphRechecked=False,physicalAcceptance=False,
                serviceRechecked=archive is not None,
                hostRows=host(jobs,archive) if archive is not None else None)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--host',type=Path,metavar='ARDUINO_2995_ZIP')
    print(json.dumps(check(parser.parse_args().host),sort_keys=True))
