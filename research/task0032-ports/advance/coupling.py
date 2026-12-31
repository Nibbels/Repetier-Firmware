"""X44 #2995. Sufficient rate coupling for the variable-flow terminal proof."""
from fractions import Fraction
from hashlib import file_digest
from math import isqrt
import json
import os
from pathlib import Path
from struct import pack, unpack
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from advance import terminal

bookings = terminal.bookings
old = terminal.old
STEPS = terminal.LIMIT+1


def applicable(left,right):
    """The right G1 must finish before the stationary cut."""
    return right>STEPS or min(left,right)<=31


def endpoints():
    jobs,_,_ = bookings.bounds()
    widths = {n for job in jobs for n,_,_ in job[3]}
    assert widths==set(bookings.CAP)
    pairs = {(a,b) for a in widths for b in widths}
    # Cover arbitrary neighbours of the seven tested sizes. Also
    # covers repeated queue cells and a change of profile at rest.
    assert all(applicable(a,b) for a,b in pairs)
    return {n:terminal.ceil(bookings.CAP[n],1000) for n in sorted(widths)}


def projection(high=1000244):
    """Bound the quotient of the untruncated projected endpoint rates."""
    err = Fraction(1,1<<23)
    ratio = Fraction(high,999999)*((1+err)/(1-err))**5
    short = isqrt(31*old.G)
    assert short==3764
    # Maximum saturation cannot skip an integer at either endpoint.
    assert (1+err)**3*old.V_MAX < old.V_MAX+1
    if (short+1)*(ratio-1)>=1:
        raise ValueError('Projected rates can differ by more than one')
    # Losing a fractional square root costs less than one additional
    # step/s. Bound |old_energy - transferred_rate^2| by factoring.
    bound = 2*2*(short+1+1)
    assert old.G+bound<=terminal.wait_end.MAX_SLOPE
    return bound


def anchors(files):
    order = terminal.wait_end.forward.mesh.ordered
    order(files,'Printer.cpp','const float mmPerStep = 1.0f / axisStepsPerMM_[axis];',
          'axisMMPerSteps_[axis] = mmPerStep;',
          'uint32_t(maxAccelerationMMPerSquareSecond_[axis] * axisStepsPerMM_[axis]);')
    order(files,'Motion.cpp','lookahead.distance = axisDistanceMM[E_AXIS];',
          'conservativeUpper ? fastGeometryUpperRoot(distanceSquared) : (float)sqrt(distanceSquared);',
          'lookahead.distance = RMath::max(distance, lookahead.distance);',
          'const float scale = Printer::mmPerStep(axis);','steps * scale;')
    order(files,'MotionPlanner.cpp','uint32_t primaryAcceleration = axisAcceleration[move.primaryAxis];',
          'move.lookahead.accelerationPrim = primaryAcceleration;',
          'float(stepProfile.vMax) / primarySteps','move.fullSpeed = lookahead.distance * inverseTimeS;',
          'lookahead.invFullSpeed = 1.0f / move.fullSpeed;',
          'float join=RMath::min(previous.fullSpeed,next.fullSpeed);',
          'limitRestProfileSpeed(join,from.invFullSpeed,','limitRestProfileSpeed(first,to.invFullSpeed,',
          'exitRate=MotionNumericDomain::quantizedProfileRate(second,from.invFullSpeed,',
          'next.stepProfile.vStart=entryRate;')
    order(files,'StepExecutor.cpp','if (!grid) return uint32_t(exit)*exit;',
          'const uint32_t end=PreparedQueuedProfile::boundedReducedEnergy(',
          'if (!(move.joinFlags & FLAG_JOIN_GRID)) {',
          'entry=PreparedQueuedProfile::continuationRate(',
          'next->stepProfile.vStart,move.stepProfile.vEnd,queuedRate);',
          'stepClocks[FOR_QUEUE].ticks=uint32_t(entry)*entry;')


def lengths(archive,widths):
    """Call the X44 floating-point operations on each segment size."""
    img = bookings.hand.cold_boot.linked.Image(archive,bookings.interval.BOARD)
    def call(name,a,b=0.):
        c = bookings.hand.Cpu(img)
        c.r[18:26] = pack('<ff',b,a)
        c.execute(img.symbols[name])
        assert c.r[1]==0
        return unpack('<f',c.r[22:26])[0]
    x = call('__divsf3',1,152.38)
    filament = call('__divsf3',1,280)
    assert 2*call('__mulsf3',1500,152.38)==old.G
    ratios = []
    for n,e in widths.items():
        distance = call('__mulsf3',n,x)
        square = call('__mulsf3',distance,distance)
        exact = call('sqrt',square)
        upper = call('fastGeometryUpperRoot(float)',square)
        assert call('__mulsf3',e,filament)<exact<=upper
        ratios.extend(Fraction(v)/(n*Fraction(x)) for v in (exact,upper))
    assert min(ratios)>=Fraction(999999,1000000)
    assert Fraction(1000243,1000000)<max(ratios)<=Fraction(1000244,1000000)
    return len(ratios)


def host(root,archive):
    source = terminal.wait_end.forward.sense.sources(root)
    anchors(source)
    with archive.open('rb') as f:
        if file_digest(f,'sha256').hexdigest()!=bookings.profiles.book.DIGEST:
            raise ValueError('Expected Arduino #2995')
    names = ('FastRoot98.h','PreparedQueuedProfile.h','PreparedDirectProfile.h','StopTailEnergy.h',
             'MotionNumericDomain.h','Motion.cpp','MotionPlanner.cpp','StepExecutor.cpp','Printer.cpp')
    with TemporaryDirectory() as work, ZipFile(archive) as z:
        tmp = Path(work)
        for name in names:
            directive,data = z.read('RF2000-X44/build/sketch/'+name).split(b'\n',1)
            assert directive.startswith(b'#line 1 "') and data==source[name].encode()
            if name.endswith('.h'):
                (tmp/name).write_bytes(data)
        subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-ffp-contract=off',
                        '-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',
                        '-I',work,Path(__file__).resolve().with_suffix('.cpp'),'-o','check'],
                       cwd=tmp,check=True)
        raw = subprocess.check_output([tmp/'check'],text=True)
    return tuple(map(int,raw.split()))


def check(root,archive):
    widths = endpoints()
    bound = projection()
    pairs,roots,jump = host(root,archive)
    count = lengths(archive,widths)
    assert count==2*len(widths) and jump<=bound
    assert (pairs,roots,jump)==(11292,21272246,15059)
    return dict(widths=widths,metrics=count,window=STEPS,pairs=pairs,roots=roots,jump=jump,
                combined=old.G+jump,conditional=True,runHistory=False,releaseProof=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('coupling.py SOURCE ARDUINO_2995_ZIP with assertions')
    print(json.dumps(check(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
