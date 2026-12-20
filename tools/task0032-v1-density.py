"""Conditional E bound for repeating short V1 geometry on #2943.

Run with tools/task0032-point5 on PYTHONPATH. Same response and clock
premises as queue_e_2943. Check both measured step calibrations. Profile
limits and the mechanical tolerance are not inferred from wire payload.
"""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

from queue_e_2943 import BOARDS, DIGEST, FIVE, UNIT, bound, service


def wire():
    # N15..270 from the server. First X move starts at the fixture's
    # warm position, subsequent absolute endpoints are 1/16 mm apart.
    frames = bytearray()
    def f32(x):
        return struct.unpack('<f', struct.pack('<f', x))[0]
    last = 1432
    slots = []
    for i in range(1, 257):
        payload = struct.pack('<HHBfff', 0x1cd, i+14, 1, i/16, i/256, 4500)
        a = b = 0
        for v in payload:
            a = (a+v) % 255
            b = (b+a) % 255
        frames.extend(payload + bytes((a, b)))
        x = math.floor(f32(f32(152.38)*i/16)+0.5)
        slots.append(abs(x-last))
        assert slots[-1] in ((1422,) if i == 1 else (9, 10))
        last = x
    assert last == 2438
    assert hashlib.sha256(frames).hexdigest() == '5099457754f6dcf076016d4302b2875794c3ed37436b1a0df6ba0bcb56ecbff7'
    return slots


def envelope(scale, slots):
    # For 1/256 mm requests the planner adds 1 or 35/32 exact steps.
    # Enumerate every normalized residual on this grid. All cycles
    # telescope. The number of doubles in S consecutive segments is
    # <= extra*S + 1, zero for unit steps. No reset inside a window.
    extra = F(scale, 256) - 1
    assert extra in (0, F(3, 32))
    for start in range(-16, 16):
        carry, doubles = F(start, 32), 0
        for n in range(1, 33):
            carry += 1+extra
            total = math.floor(carry+F(1, 2))
            carry -= total
            assert total in (1, 2) and -F(1, 2) <= carry < F(1, 2)
            doubles += total-1
            assert doubles <= math.ceil(extra*n)
        assert carry == F(start, 32) and doubles == 32*extra

    # In N slots the unit part contributes <=N/9+1 base steps.
    # Full lines and initial suffixes need no rounding bonus. A last
    # prefix or one internal piece needs at most one. A double adds
    # at most one per touched line regardless of its position.
    # At most 2+N/9 lines touch the window. N<=3+t/M follows from
    # the dense cadence argument with nine instead of 38 slots.
    slope = (1+extra)/9
    burst = 1 + (1 + 2*extra if extra else 0) + 3*slope
    # For every carry phase check all contiguous slot windows in
    # the fixture. The minimum prefix gives the largest later excess.
    for phase in range(-16, 16):
        carry = phase
        excess = minimum = 0
        for length in slots:
            amount = (carry + scale//8 + 16)//32
            carry += scale//8 - 32*amount
            assert -16 <= carry < 16 and amount in (1, 2)
            previous = 0
            for k in range(1, length+1):
                prefix = (k*amount+length-1)//length
                excess += (prefix-previous)*slope.denominator-slope.numerator
                previous = prefix
                minimum = min(minimum, excess)
                assert excess-minimum <= (burst-3*slope)*slope.denominator
        assert carry == phase
    for n in range(27):
        assert n-math.ceil(F(n,9)) >= (n-1)*F(8,9)
    return burst, slope


def check(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == DIGEST
    slots = wire()
    with ZipFile(path) as z:
        proofs = json.loads(z.read('task0032/advance-service.json'))['boards']
        ticks = json.loads(z.read('task0032/e-service-admission.json'))['boards']
        for board in BOARDS:
            info = proofs[board]
            assert info['elapsedArrivalSourceReview']['reviewed']
            response = info['pendingAdmission']['pendingToSelectionUpperCycles'] + info['ownInvocationUpperCycles']
            block, setup = service(ticks[board]['periodTicks'], response)
            burst, slope = envelope(256 if board == 'RF2000v2' else 280, slots)
            for ratio, cap in ((FIVE, 12000), (UNIT, 7000)):
                # Both roots <= cap, no shorter reused/rest interval.
                # Assume Q16 gain <=160. Round the lead upward.
                lead = math.ceil(F(cap*160, 65536))
                m = F(8,9)*math.ceil(F(16000000,cap))
                # Reuse the original signed-debt theorem via its two
                # sufficient statistics, not a fictional physical rate.
                density = (burst-1)/2
                slot = density*m/slope
                assert 1+2*density == burst and density/slot == slope/m
                high = bound(slot,block,setup,density,ratio,lead)
                assert high and high['fixedSignHighCycles'] and high['pendingAbs'] <= (36 if ratio == FIVE else 26)
                assert bound(slot/2,block,setup,density,ratio,lead) is None
                print('SHORT_E', board, 'ratio', ratio, 'cap', cap, 'lead', lead,
                      high, 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    check(Path(sys.argv[1]))
