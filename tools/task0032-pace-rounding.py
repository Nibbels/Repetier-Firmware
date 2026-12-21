"""Binary32 low-fill duration and step-rate inversions at fixed occupancy.

Pass ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT. By default the two replay
drivers are siblings of this file. Override their directory with --tools.
Use --arithmetic alone for the scalar checks. Each witness changes the
positive Binary V2 feed by one binary32 step. Prefixes use F3600. Except where stated,
moves have eight X steps and two E base steps, on a warm RF1000 at L20.
For q=9 the first of nine prefixes has 65 X steps so the short-command
estimator starts afresh at the second. Its rate must stay zero throughout
preparation of the measured G1. The linked supply logic stays active.
No physical wire, RX interrupt, real TX service, heater, DMS or UI.
The pinned MotionPlanner source selects the expected rounding. The native
loader checks the entire source manifest and the archive digest separately.
This is a fixed-depth comparison, not a wire timing or release proof.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
import struct
import sys


HZ, T, N = 16_000_000, 250_000, 8
# Depth, positive binary32 F bits, predicted legacy vMax before and after.
PAIRS = (
    (2, 0x453ef000, 512, 512),
    (3, 0x453ef50a, 668, 667),
    (4, 0x453ef00a, 817, 817),
    (5, 0x4540131b, 961, 960),
    (6, 0x453ed15f, 1098, 1097),
    (7, 0x453ebc10, 1230, 1229),
    (8, 0x45401f10, 1358, 1357),
    (9, 0x453ee096, 1479, 1478),
)
PLANNERS = {
    'a12ffa57325dd66c60916ec7986a286efdde93176cef6826ee1ed7b69152f024': 'legacyRate',
    'f605ae95aa912cde195acbcc2383363effb0e1079dcee3e321e328f9607efbcf': 'reorderedRate',
}
FLOAT = struct.Struct('<f')
WORD = struct.Struct('<I')


def f32(x):
    return FLOAT.unpack(FLOAT.pack(x))[0]


def as_float(bits):
    return FLOAT.unpack(WORD.pack(bits))[0]


def nominal(feed):
    # MotionNumericDomain::scaleFeedrate, M220=100. Pure X dominates E.
    speed = f32(f32(feed * 100) * f32(0.00016666666))
    x = f32(N * f32(1 / f32(152.38)))
    return f32(f32(HZ * x) / speed)


def original(t, q):
    return f32(t + f32(f32(f32(T-t) * 3) / (q+1))) if t<T and q<10 else t


def reordered(t, q):
    # Equivalent in real arithmetic. For constant q=2..9 every rounded
    # operation between the two subtractions is order preserving. At q=2
    # the factor vanishes. At T the identity branch takes over.
    assert 2<=q<=40
    return f32(T - f32(f32(f32(T-t) * (q-2)) / (q+1))) if t<T and q<10 else t


def rate(t, n=N):
    return HZ // max(512, int(f32(t/n)))


def boundaries():
    # Visit integer ticks at the knee, power-of-two boundaries, and all
    # real-valued changes of the integer ceiling for n=8 on the low branch.
    # Include the two adjacent binary32 durations on each side.
    checks = 0
    for q in range(2, 11):
        anchors = {1, T, *[2**k for k in range(18)]}
        if 2<q<10:
            for v in range(HZ*N//T, HZ*N*(q+1)//(3*T)+2):
                # floor(HZ/d) drops below v at integer d=floor(HZ/v)+1.
                t = (N*(HZ//v+1)*(q+1) - 3*T) / (q-2)
                if 0<t<T:
                    anchors.add(t)
        words = {WORD.unpack(FLOAT.pack(t))[0] + k for t in anchors for k in range(-2,3)}
        prior = 0
        for word in sorted(words):
            t = as_float(word)
            value = reordered(t,q)
            assert prior<=value and t<=value<=max(T,t)
            if t>=T or q==10:
                assert value==t
            if t<T and q==2:
                assert value==T
            prior = value
            checks += 1
    return checks


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tools',type=Path,default=Path(__file__).resolve().parent)
    p.add_argument('--arithmetic',action='store_true')
    if '--arithmetic' not in sys.argv:
        p.add_argument('root',type=Path)
        p.add_argument('archive',type=Path)
        p.add_argument('sha256')
        p.add_argument('commit')
    args = p.parse_args()
    if not args.arithmetic:
        loader = runpy.run_path(str(args.tools/'task0032-refill-trace.py'))
        measure = runpy.run_path(str(args.tools/'task0032-pace-avr.py'))['measure']
        timed,img,identity = loader['load'](args)
        assert timed['CPU_HZ']==HZ
        key = PLANNERS[sha256((args.root/'Repetier/MotionPlanner.cpp').read_bytes()).hexdigest()]
        print(json.dumps(dict(identity,rateCheck=key),sort_keys=True),flush=True)
    print(json.dumps(dict(boundaryChecks=boundaries(),releaseProof=False)),flush=True)
    for q,bits,first,second in PAIRS:
        feeds = [as_float(bits+k) for k in (0,1)]
        ticks = [nominal(f) for f in feeds]
        assert feeds[0]<feeds[1] and 0<ticks[1]<ticks[0]<T
        old = [original(t,q) for t in ticks]
        new = [reordered(t,q) for t in ticks]
        assert old[0]<old[1] and [rate(t) for t in old]==[first,second]
        assert new[0]>=new[1] and rate(new[0])<=rate(new[1])
        result = dict(depth=q,firstBits=hex(bits),feed=feeds,nominal=ticks,
                      legacy=old,legacyRate=[first,second],reordered=new,
                      reorderedRate=[rate(t) for t in new])
        if not args.arithmetic:
            prefix = ([65]+[N]*8) if q==9 else [N]*q
            a,b = [measure(timed,img,N,q,f,prefix) for f in feeds]
            result['prefixSteps'] = prefix
            assert a['prior']==b['prior']
            result['linkedRate'] = [a['vMax'],b['vMax']]
            assert result['linkedRate']==result[key], result
            result['linkedSpan'] = [a['span'],b['span']]
        print(json.dumps(result,sort_keys=True),flush=True)


if __name__=='__main__':
    sys.dont_write_bytecode = True
    main()
