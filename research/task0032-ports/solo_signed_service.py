#!/usr/bin/env python3
"""RF2000-X44 #2994. Signed E service during motion and at the final handoff.

python3 -B solo_signed_service.py FW_SOURCE INPUT.zip
Uses solo_handoff.py and the neutral Bresenham window checker of joint_eservice.py.
"""
import hashlib
from itertools import product
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import joint_eservice as joint
import solo_handoff as hand

UNIT = 1 << 23
RATIO, REM = 0x7da, 0x7de
BOOK, NEXT = 0x32644, 0x3256a
COMMIT = '92c853c816a87ebafe1fb12def40e025cdf3eb31'


def price(source, z):
    a, _ = hand.pricing(source, z)

    def data(name):
        return json.loads(z.read(name + '.json'))['boards'][hand.BOARD]

    irq = data('task0032/irq-cpu')
    arm = irq['17']['acyclicAdmissionMaskedBodyCycles']
    assert arm == 1378 and not irq['17']['unresolvedAdmissionMaskedCycles']
    fore = data('a73-linked')['foregroundMask']
    drain, = [r['fullyMaskedAcyclicCalleeCycles'] for r in fore['rows']
              if r['function'].startswith('ExtrusionOutput::drain(')]
    assert drain == 323
    r = a['pendingToSelectionUpperCycles'] + irq['21']['ownCpuBodyCycles'] + 10 + 9
    # Retained target, full old cooldown, then one DIR and one STEP.
    # A fresh two-tick target with no cooldown also fits these allowances.
    block = 38 * 64 + r
    initial = 2 * 64 + r + 2 * (42 * 64 + r) + 1
    assert (r, block, initial + arm) == (4234, 6666, 19585)
    return dict(premises=a['premises'], response=r, block=block, first=initial + arm,
                fromDrain=initial + drain)


def family(t, period, cap, ratio):
    """Bound signed arrivals for every window of complete booking transactions."""
    b, f = t['block'], t['first']
    assert 0 <= ratio <= UNIT
    # Arbitrary E-free lines can be deleted at zero boundary cost.
    lines = [(1402, 4, 1072)] + [(n, e, period) for n in (30, 31) for e in range(1, 5)]
    # For varying ratios r_i and signed base bookings d_i, the signed
    # extra sum times UNIT is sum(r_i*d_i) + remainder_in - remainder_out.
    # One remainder difference per WINDOW, including all reversals.
    scaled = [(n, e, gap * UNIT) for n, e, gap in lines]
    burst = joint.envelope(scaled, b, UNIT + ratio)
    if burst is None:
        return None
    if 0 < ratio < UNIT:
        burst += 10 * b * (UNIT - 1)
    # Endpoints: no extra at all, or the simpler two-per-slot bound.
    burst //= UNIT   # LHS minus 9*t is always integral
    if ratio in (0, UNIT):
        assert burst == joint.envelope(lines, b, 1 + ratio // UNIT)
    # x = q for forward, -q-cap for reverse. A pulse alone cannot cross
    # x<=1 to x>=2. Throughout x>=2, pending has the required sign and
    # magnitude >=2, independently of lead changes. Starting at the
    # crossing booking, 10B(x-1) <= burst + 9t - 10 max(0,t-F).
    u = 1 + (burst + 9 * f) // (10 * b)
    width = cap + u
    assert u <= 16382 and width <= 32765  # either two-step admission
    # For s*p >= 2 the signed lead difference adds at most cap per
    # window. Use the same inequality with an extra 10B*cap on the RHS.
    x_end = burst + 10 * f - 10 * b + 1
    p_end = x_end + 10 * b * cap
    assert x_end > f
    for extra, end in ((0, x_end), (cap, p_end)):
        assert burst + 10 * b * extra + 9 * end - 10 * (end - f) < 10 * b
    # With no desired pulse, opposite pulses only increase s*q.
    # Even from the least favourable starting q, width+2 net bookings
    # force x>=2. Keep adding in that direction for F or stop booking.
    # Under arbitrary subsequent signs use the independent q-width bound.
    force = width + 2
    any_sign = width + u + 1
    # Short productive lines only. Skip a potentially already booked
    # initial rise. At most one free join fits in the final F cycles.
    spacing = 0
    for n, e, gap in lines[1:]:
        if e < 3:
            continue
        slots = [j for j, (d, _) in enumerate(joint.debt['slots'](n, e, gap)) if d]
        assert slots[0] == 0
        spacing = max(spacing, max(j - i for i, j in zip(slots, slots[1:] + [n])))
    extra_rises = 2 + f // period
    assert spacing == 11 and extra_rises < 30
    return dict(minimum=period, leadCap=cap, maxRatioUnits=ratio, burst=burst,
                q=[-width, u], pending=[-width, width], forcingEpochExclusive=x_end,
                signedPendingEpochExclusive=p_end, netUntilForced=force,
                netGuaranteeingPulse=any_sign, productiveMaxXRisesWithoutPulse=1 + force * spacing + extra_rises,
                drainThroughLastPulse=t['fromDrain'] + (width - 1) * b,
                afterFinalReleaseIfEligible=f + (width - 1) * b)


def bounds(t):
    # Largest fractional ECMP cap that still passes this 9/10 test on
    # the fast (30,4) repeat. Larger ratios may need a different proof.
    limit = (9 * 29 * 1072 * UNIT) // (10 * t['block'] * 4) - UNIT
    assert limit == 413767
    assert family(t, 1072, 34, limit + 1) is None
    assert family(t, 1072, 34, UNIT) is None
    assert family(t, 2043, 17, UNIT) is None and family(t, 2044, 17, UNIT)
    rows = [family(t, *args) for args in ((2103, 17, 0), (2103, 17, UNIT),
                                         (1072, 34, 0), (1072, 34, limit))]
    assert all(rows)
    return rows


def eligible(p, direction, draining=False):
    return p != 0 and (draining or abs(p) >= 2 or p * direction > 0)


def book(c, sign, ratio):
    """Linked masked queue slot from isEPositiveMove through ECMP normalization."""
    p, l, relax, wait, direction, draining, mask = c.state()
    assert sign in (-1, 1) and not draining and 0 <= ratio <= UNIT
    rem = c.get(REM, 4)
    assert 0 <= rem < UNIT
    carry, new = divmod(rem + sign * ratio, UNIT)
    added = sign + carry
    assert added in (sign, 2 * sign)
    arm = mask == 7 or eligible(p + sign, direction) or eligible(p + added, direction)
    c.put(RATIO, ratio, 4)
    c.setpair(28, 0x1e00)
    c.mem[0x1e03] = 0x98 if sign > 0 else 0x90  # moving X and E
    sp = c.sp
    before = c.mem[0x47]
    assert not c.r[1]
    c.execute(BOOK, masked=True, fragment=True, stop=(NEXT,))
    assert c.trace[-1][0] == NEXT and not any(i for _, _, i in c.trace) and c.sp == sp
    assert c.get(REM, 4) == new and c.get(RATIO, 4) == ratio
    assert c.state() == (p + added, l, relax, wait, direction, 0, 7 if arm else 5)
    assert not any(a == 0x22 for _, a, _, _ in c.events)
    if mask == 7:
        assert c.mem[0x47] == before and not any(a in (0x35, 0x47, 0x6e) for _, a, _, _ in c.events)
    return added


def compare(c):
    """Single COMPA at the next match. No virtual wall clock."""
    p, l, relax, wait, direction, draining, mask = c.state()
    assert mask == 7 and wait in (0, 36, 40)
    c.vector(21)
    pins = [v for _, a, v, _ in c.events if a == 0x22]
    out = 0
    if wait:
        assert not pins
        target = wait + 1
    elif eligible(p, direction, draining):
        sign = 1 if p > 0 else -1
        pin = 64 if sign > 0 else 0
        if sign == direction:
            assert pins == [pin + 16, pin]
            out, target = sign, 37
        else:
            assert pins == [pin]
            direction, target = sign, 41
    else:
        assert not pins
        mask, target = 5, None
    if target is not None:
        assert (c.mem[0x47] - c.mem[0x46]) % 256 == target
    assert c.state() == (p - out, l, relax, 0, direction, draining, mask)
    assert c.cy <= 262
    return out


def settle(c):
    initial = c.state()[0]
    pulses = []
    calls = 0
    while c.state()[-1] == 7:
        calls += 1
        assert calls <= abs(initial) + 3  # old wait, DIR, final mask
        step = compare(c)
        if step:
            assert calls <= len(pulses) + 3 and step * initial > 0
            pulses.append(step)
    assert initial - sum(pulses) == c.state()[0]
    return pulses


def booking_probes(img, width, limit):
    count = carries = 0
    for p, direction, sign, armed in product(range(-width, width + 1), (-1, 0, 1), (-1, 1), (False, True)):
        # Include unreachable masked inputs as a conservative unit test.
        for r in (0, 1, limit, UNIT - 1, UNIT):
            cut = UNIT - r if sign > 0 else r
            for rem in sorted({0, UNIT - 1, min(cut, UNIT - 1), max(0, cut - 1)}):
                c = hand.Cpu(img, q=p, direction=direction, armed=armed)
                c.put(REM, rem, 4)
                carries += abs(book(c, sign, r)) == 2
                count += 1
    assert carries * 2 == count
    return dict(slots=count, pairs=carries)


def tail_probes(img, q_range, cap):
    # A previous compare can be armed, a cooldown can be unconsumed on
    # a retained target or the clock can be masked. Test both lead ends.
    count = pulses = held = 0
    for q, lead, direction in product(range(q_range[0], q_range[1] + 1), (0, cap), (-1, 0, 1)):
        for wait, armed, delta in ((0, False, 255), (40, False, 0), (36, False, 1),
                                   (40, False, 2), (36, True, 1), (0, True, 41)):
            c = hand.Cpu(img, q=q, lead=lead, direction=direction, armed=armed, delta=delta)
            c.put(hand.E + 9, wait, 4)
            c.execute(hand.DRAIN, masked=True)
            assert c.r[24] == (q == 0) and c.state()[:2] == (q, 0)
            assert c.state()[5] == (q != 0)
            if q != 0:
                assert c.state()[-1] == 7
                held += not armed and abs(q) == 1 and q * direction <= 0
            got = settle(c)
            assert sum(got) == q and len(got) == abs(q)
            assert c.state()[0] == 0
            c.execute(hand.DRAIN, masked=True)
            assert c.r[24] == 1 and not c.state()[5]
            count += 1
            pulses += len(got)
    return dict(tails=count, tailPulses=pulses, singletonRearms=held)


def transitions(img, cap, limit):
    # Deliberately vary admission of COMPA between slots. These traces
    # exercise linked transitions only. They are not timing witnesses.
    results = []
    for sign, delta, during in product((-1, 1), (0, 1, 2, 255), (False, True)):
        c = hand.Cpu(img, q=0, direction=sign, delta=delta)
        assert book(c, -sign, 0) == -sign and c.state()[-1] == 5
        assert book(c, sign, 0) == sign and c.state()[0] == 0 and c.state()[-1] == 5
        assert book(c, -sign, 0) == -sign and book(c, -sign, 0) == -sign
        assert compare(c) == 0 and compare(c) == -sign
        if during:
            assert book(c, sign, UNIT) == 2 * sign and compare(c) == 0
        else:
            assert compare(c) == -sign and compare(c) == 0
            assert book(c, sign, 0) == sign
        assert c.state() == (sign, 0, 0, 0, -sign, 0, 5)
        c.command(400)
        assert c.state() == (sign, 0, 0, 0, -sign, 1, 7)
        assert settle(c) == [sign]
        results.append((sign, delta, during))
    balance = out = changes = 0
    c = hand.Cpu(img, q=0, direction=0)
    # Changing ECMP/lead while issuing signed bookings and servicing the
    # already running compare. Preserve the same remainder and E owner.
    for i in range(256):
        s = 1 if i % 16 < 8 else -1
        add = book(c, s, (0, 1, limit, limit - 1)[i % 4])
        balance += add
        new = (i * 13) % (cap + 1)
        c.setpair(24, new)
        c.execute(img.find('ExtrusionOutput::setLeadSteps('), masked=True)
        assert c.state()[:2] == (balance - out + new, new)
        for _ in range(i % 4):
            if c.state()[-1] == 7:
                old_dir = c.state()[4]
                out += compare(c)
                changes += c.state()[4] != old_dir
                assert c.state()[0] - c.state()[1] == balance - out
    c.command(400)
    out += sum(settle(c))
    assert changes > 1 and c.get(REM, 4) == 0 and balance == out == 0
    assert c.state()[:2] == (0, 0)
    return dict(reversals=len(results), changingSlots=256, directionWrites=changes)


def main(source, archive):
    if not __debug__:
        raise SystemExit('assertions required')
    with archive.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == hand.DIGEST
    with ZipFile(archive) as z:
        info = json.loads(z.read('summary.json'))
        assert info['sha'] == COMMIT and info['host_requested'] and not info['failures']
        assert hashlib.sha256(z.read(hand.BOARD + '/build/Repetier.ino.elf')).hexdigest() == hand.ELF
        t = price(source, z)
    rows = bounds(t)
    img = hand.cold_boot.linked.Image(archive, hand.BOARD)
    hand.callers(img)
    row = rows[-1]
    cap, limit = row['leadCap'], row['maxRatioUnits']
    tests = {**transitions(img, cap, limit),
             **booking_probes(img, row['pending'][1], limit),
             **tail_probes(img, row['q'], cap)}
    print(json.dumps(dict(board=hand.BOARD, build=2994, commit=COMMIT, archive=hand.DIGEST, elf=hand.ELF,
                          conditional=True, releaseProof=False, timing=t, families=rows, functional=tests),
                     indent=2))


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
