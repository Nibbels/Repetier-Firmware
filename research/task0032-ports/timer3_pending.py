"""Timer3 overflow age, including ADC stalls, RF2000 Single #2992 only.

Run with startup_phase.py on PYTHONPATH and the original Arduino ZIP as
the sole argument. Assumptions: its ordinary startup, active clocks,
correct ADC (/128 after the discarded conversion), uninterrupted timer
configuration and OCR0B rewrite strictly before each next equality.
We bound a pending overflow, not a pending heater compare or UART response.
"""
from functools import cache
from hashlib import file_digest
import json
from pathlib import Path
import sys
import zipfile

from startup_phase import image, irq_gap, B, LAP, WRAP
from startup_serial import candidate_image

ARCHIVE = '12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1'
ADC = (1 + 13) * 128   # latest next ADC edge, then 13 periods
BATCH = 32


def edges(code, pc):
    """Branch alternatives. Charge calls separately, no crossing a return."""
    size, op, args, comment = code[pc]
    nxt = pc + size
    if op in ('brcc', 'brcs', 'breq', 'brne', 'brlt', 'brge', 'rjmp'):
        dst = nxt + int(args[0][1:])
        assert int(comment.split()[0], 16) == dst
        return [(dst, 2)] if op == 'rjmp' else [(nxt, 1), (dst, 2)]
    if op in ('cpse', 'sbrs', 'sbrc', 'sbic', 'sbis'):
        skip = code[nxt][0]
        return [(nxt, 1), (nxt + skip, 1 + skip // 2)]
    if op == 'ret':
        return []
    if op == 'call':
        return [(nxt, 5)]
    if op == 'lpm':
        return [(nxt, 3)]
    if op in ('sbi', 'cbi', 'lds', 'sts', 'ld', 'st', 'std', 'ldd', 'adiw', 'sbiw', 'pop', 'push'):
        return [(nxt, 2)]
    assert op in ('adc', 'add', 'and', 'andi', 'cli', 'cp', 'cpc', 'cpi', 'eor', 'in',
                  'inc', 'ldi', 'lsr', 'mov', 'movw', 'or', 'ori', 'out', 'sbc',
                  'sbci', 'sub', 'subi'), (hex(pc), op)
    return [(nxt, 1)]


def linked(path):
    with path.open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == ARCHIVE
    clear = image(path)
    delay = irq_gap(path)
    code = candidate_image(path).code
    with zipfile.ZipFile(path) as z:
        row = json.loads(z.read('task0032/irq-cpu.json'))['boards']['RF2000-X44']['22']
    assert not row['interruptOpenSites'] and not row['unresolvedOwnCpuCycles']
    body = row['ownCpuBodyCycles']
    phase = row['eventCostDiagnostic']['phaseAndRearmDiagnostic']
    assert body == 1557 and phase['visibleFlagToNextEqualityCycles'] == B - 64
    assert phase['compareSpacingCycles'] == B and phase['ocr0bWrite'] == '0x289ee'
    # The rewrite deadline is measured from the hardware flag. It already
    # charges entry. Charging the entire body again covers its remainder.
    end = B - 65 + body
    latest = ((clear + delay + LAP + 255) // 64) * 64
    assert latest == 17408 and end == 5588

    def pin(pc, op, *args):
        assert code[pc][1:3] == (op, args), hex(pc)

    # Dummy, then start. ADEN, /128, W1C ADIF. Each ready COMPB takes
    # exactly one result, increments its count, publishes every 32nd and
    # restarts. A not-ready read branches past both count and restart.
    pin(0x66ea, 'sts', '0x04CD', 'r1')
    pin(0x673e, 'ldi', 'r24', '0xD7')
    pin(0x6740, 'sts', '0x007A', 'r24')
    for p in (0x677c, 0x28c3a):
        pin(p, 'lds', 'r24', '0x007A')
        pin(p+4, 'ori', 'r24', '0x50')
        pin(p+6, 'sts', '0x007A', 'r24')
    pin(0x28b18, 'lds', 'r24', '0x007A')
    pin(0x28b1c, 'andi', 'r24', '0xD0')
    pin(0x28b1e, 'cpi', 'r24', '0x90')
    pin(0x28b20, 'breq', '.+2')
    pin(0x28b22, 'rjmp', '.+288')
    pin(0x28b38, 'lds', 'r24', '0x04CD')
    pin(0x28b3c, 'subi', 'r24', '0xFF')
    pin(0x28b3e, 'cpi', 'r24', '0x20')
    pin(0x28b40, 'brcc', '.+2')
    pin(0x28b42, 'rjmp', '.+768')
    pin(0x28e4c, 'sts', '0x04CD', 'r24')
    pin(0x28e50, 'rjmp', '.-536')
    pin(0x28b56, 'call', '0x28950')
    pin(0x28c04, 'sts', '0x04CD', 'r1')
    pin(0x28956, 'sbic', '0x18', '0')
    pin(0x28958, 'call', '0x27c40')
    pin(0x27cfa, 'ldi', 'r24', '0x01')
    pin(0x27cfc, 'out', '0x18', 'r24')

    def dominated(start, stop, required):
        # Exclude the tested node. The target must then disappear.
        def reaches(blocked):
            todo, seen = [start], set()
            while todo:
                pc = todo.pop()
                if pc == blocked or pc in seen:
                    continue
                if pc == stop:
                    return True
                seen.add(pc)
                todo.extend(nxt for nxt, _ in edges(code, pc))
            return False
        assert reaches(None) and not reaches(required)

    # Every return from the sync body has cleared TOV3. Every positive
    # duty publication performs its own snapshot while interrupts are masked.
    assert [pc for pc in sorted(code) if 0x27c40 <= pc < 0x27d54 and code[pc][1] == 'ret'] == [0x27cfe]
    dominated(0x27c40, 0x27cfe, 0x27cfa)
    dominated(0x27c40, 0x27cfe, 0x27cfc)
    pin(0x28f3a, 'cli')
    pin(0x28f7a, 'call', '0x28950')
    pin(0x2906c, 'st', 'X', 'r11')
    dominated(0x28f3a, 0x2906c, 0x28f7a)
    # If a publication did not consume this wrap then its final successful
    # TOV3 check was no later than the wrap. Bound the path from that check
    # through the next ADSC write. No second wrap within an ISR.
    pin(0x28968, 'sbic', '0x18', '0')
    pin(0x28986, 'sbis', '0x18', '0')
    pin(0x28988, 'rjmp', '.-30')
    pin(0x2896c, 'ldi', 'r24', '0x01')

    @cache
    def longest(pc, stop):
        if pc == stop:
            return 0
        extra = 0
        if code[pc][1] == 'call':
            assert pc == 0x28bd8
            pin(pc, 'call', '0x23682')
            pin(0x23698, 'ret')
            extra = longest(0x23682, 0x23698) + 5
        return extra + max(t + longest(n, stop) for n, t in edges(code, pc))

    # First clean check skips RJMP; second clean check executes RJMP.
    tail = max(2, 1 + 2) + longest(0x2896c, 0x28972) + 5 + longest(0x28b5a, 0x28c44)
    # A lower bound from a vector entry to the ADC control read. Allow
    # either direction of every branch and omit all called bodies.
    @cache
    def earliest(pc):
        if pc == 0x28b18:
            return 0
        return min(cost + earliest(nxt) for nxt, cost in edges(code, pc))

    pin(4*22, 'jmp', '0x28994')
    pin(4*25, 'jmp', '0x33fcc')
    pin(0x33fe8, 'lds', 'r18', '0x00C6')
    read = earliest(0x28994)
    # Even d=2,4,...62 are not heater-frame starts. If d=64 has
    # g=64 none of those 31 samples publishes. Exclude compensation on
    # at least 30 of them (the span is only 60 PWM calls).
    assert row['eventCostDiagnostic']['candidateMinAverageSpacingInvocations']['compensation'] == 62
    pin(0x289fa, 'cpse', 'r24', 'r1')
    pin(0x289fc, 'rjmp', '.+34')
    pin(0x28a24, 'cpse', 'r24', 'r1')
    pin(0x28a26, 'rjmp', '.+56')

    @cache
    def to_restart(pc):
        if pc == 0x28c44:
            return 0
        if pc in (0x289fa, 0x28a24, 0x28b40):
            # countdown nonzero, heater phase nonzero, count < 32
            return 1 + to_restart(pc + 2)
        if pc == 0x28b20:
            return 2 + to_restart(0x28b24)  # result ready
        assert code[pc][1] != 'call'
        return max(cost + to_restart(nxt) for nxt, cost in edges(code, pc))

    after = to_restart(0x289f0)
    assert (read, after, tail) == (145, 167, 207)
    assert 2281 + after + ADC < B + read == 2282 + after + ADC
    print('ADC poll no earlier than', read, 'ordinary OCR0B to ADC start <=', after,
          'skip requires OCR0B delay >=', B + read - after - ADC)
    print('LINKED flag to return <=', end, 'last clear poll to ADC restart <=', tail)
    return latest, end, tail, read


def earlier_rx(phases):
    """Exclude d=g=64 with earlier, independently timely traffic.

    Under the replay's priority and FIFO semantics a byte completing
    strictly after a visible enabled B flag must be read after that B
    service. This requires normal RX by vector 25, no loss, no polling,
    no nesting within B and no disabling or clearing of the B request.
    A byte in (flag, flag+1024] read within <1280 clocks therefore puts
    the restart before flag+2304. Even at /128 the result is then ready
    strictly before the next flag, contradicting the alternating skips.
    """
    byte = 640
    width = B - ADC - 2*byte
    assert width == 1024 and width + (2*byte - 1) + ADC == B - 1
    intervals = []
    for q in sorted(phases):
        windows = []
        for d in range(0, 64, 2):
            flag = q + (d - 1)*B
            for i in range(22):
                # Translate every possible witness to the completion
                # time of byte zero of this gapless 22-byte packet.
                windows.append((flag + 1 - i*byte, flag + width - i*byte))
        lo, hi = min(windows)
        for a, b in sorted(windows):
            assert a <= hi + 1
            hi = max(hi, b)
        assert hi + 21*byte < WRAP
        assert hi + 2*byte < q + 63*B  # the selected witness is earlier
        intervals.append((lo, hi))
    left = max(a for a, _ in intervals)
    right = min(b for _, b in intervals)
    assert (left, right) == (-15743, 250944)
    for t, covered in ((left - 1, False), (left, True), (right, True), (right + 1, False)):
        assert all(any(0 < t + i*byte - (q + (d-1)*B) <= width
                       for d in range(0, 64, 2) for i in range(22))
                   for q in phases) == covered
    print('126 excluded with earlier timely packet, byte zero relative to TOV3:', left, right)


def sweep(latest, end, tail, read):
    # Between successful ADC reads, a skip is possible but two consecutive
    # skips are not. Even the latest restart has completed before flag i+2.
    assert end + ADC == 7380 < 2*B
    assert 2*B - end == 2604            # equality would remove strictness
    # Between ADC publications a full batch contains 32 such one- or
    # two-call gaps. This recurrence includes any ADC history before it.
    gaps = {0: 1}
    for _ in range(BATCH):
        gaps = {g: gaps.get(g-1, 0) + gaps.get(g-2, 0) for g in range(1, max(gaps)+3)}
        gaps = {g: n for g, n in gaps.items() if n}
    assert set(gaps) == set(range(32, 65)) and sum(gaps.values()) == 1 << 32
    assert gaps[64] == 1
    # An overflow immediately after a snapshot cannot be pending beyond
    # 64 further periods plus the last ISR. A foreground clear only helps.
    age = max(gaps) * B + end
    assert age == 267732 < WRAP
    print('AGE TOV3 <=', age, 'clocks; ADC skipped polls per batch 0..32')

    # h >= 1, n = 4096*h + d. No OCR0B deadline slips since startup.
    # q = first OCF0B time + initial shared divider phase. Even when
    # equality and flag clear coincide, 64 <= q <= latest, q % 64 == 0.
    # F = q + (d-1)*B is the flag time relative to the overflow.
    # P = F - g*B is the previous publication flag. Its last poll must
    # not be AFTER the overflow or the current service cannot consume it.
    # g=64 forces a skipped poll immediately after that publication:
    # P+B cannot exceed the last possible restart + ADC conversion.
    assert latest + (-5-1)*B + end < 0 and 64 + (65-1)*B - max(gaps)*B > 0
    hits, regular = {}, set()
    for d in range(-4, 65):
        old = 2*(d-1) % 256
        if d % 4:
            assert old not in (126, 254)
            continue
        assert not ((old + 2) & 4)
        for q in range(64, latest+1, 64):
            f = q + (d-1)*B
            if f + end < 0:
                continue
            for g in gaps:
                prior = f - g*B
                if prior > 0 or (g == 64 and prior + B + read > tail + ADC):
                    continue
                hits.setdefault(old, []).append((d, q, g, f))
                if d % BATCH == 0 and g == BATCH:
                    regular.add(old)
    assert regular == {254, 62} and 74 not in hits
    assert {d for d, *_ in hits[62]} == {32}
    assert max(f + end for d, q, g, f in hits[62] if g == 32) == 136660
    assert max(f + end for *_, f in hits[62]) == 149972
    assert {d for d, *_ in hits[254]} == {0}
    assert max(f + end for *_, f in hits[254]) == 18900
    assert {(d, g) for d, q, g, f in hits[126]} == {(64, 64)}
    assert tail + ADC - read == 1854 and 1792 <= 1854 < 1856
    assert {q for d, q, g, f in hits[126]} == set(range(64, 1793, 64))
    earlier_rx({q for _, q, _, _ in hits[126]})
    assert min(f for *_, f in hits[126]) == 258112
    assert max(f + end for *_, f in hits[126]) == 265428
    print('OCR0B=0, old phase bounds. Regular ADC from boot', sorted(regular),
          'with ADC skips', sorted(hits))
    print('126 needs d=g=64, q<=1792, age 258112..265428 and 32 alternating skipped polls.')
    # An earlier skipped PWM lap is a different failure. The age bound
    # can recover locally while the absolute phase formula is still wrong.
    assert (254 - 8*16) % 256 == 126
    assert (254 - 8*1) % 256 != 254
    print('PENDING PASS RF2000-X44 releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit('Supply the #2992 Arduino archive with assertions enabled')
    sweep(*linked(Path(sys.argv[1])))
