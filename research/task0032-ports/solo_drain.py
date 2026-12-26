"""Finite RF2000 Solo #2992 E handoffs and receive chains while waiting for Z.

Supply the four inputs of solo_stream.py. Reprice the Single intervals,
then run the actual caller, drain and COMPA instructions as fragments.
Normal ownership, no fault, unchanged counters, no missing prerequisites.
This does not bound the time to the first or next foreground visit.
"""

from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch

import cold_boot
import phasebounds
import rx_chain
import solo_age
import startup_refill
import timing
from startup_serial import candidate_image

# CALL drain -> IN instruction preceding the relevant CLI.
WAIT = 0x24B74
SITES = {0x11398: 0x1136C, 0x1AE2E: 0x1AE2A, WAIT: 0x24B0C,
         0x2E168: 0x2E10A, 0x32334: 0x322C8}
E = 0xA35
DEBT = (-32767, -2, -1, 1, 2, 16384)


class Done(Exception):
    pass


class Cpu(cold_boot.boot_cpu()):
    """A fixed TCNT0 sample represents an arbitrary byte at that one IN."""

    def __init__(self, img, q=-1, lead=0, direction=1, interval=36, remaining=0,
                 delta=255, armed=False, drain=False, advance=True):
        super().__init__(img)
        self.put(E, q + lead, 2)
        self.put(E+2, lead, 2)
        self.put(E+5, interval, 4)
        self.put(E+9, remaining, 4)
        self.put(E+13, direction)
        self.put(E+14, drain)
        self.put(E+15, advance)
        self.mem[0x22] = 64 if direction > 0 else 0
        self.mem[0x71] = 0
        self.mem[0x6E] = 5 | 2 * armed
        self.mem[0x46], self.mem[0x47] = 158, (158 + delta) % 256
        self.mem[0x20E] = 255  # panel owner absent
        self.r[14] = 1  # AllOutputs
        self.call = None
        self.writes, self.ports, self.samples, self.starts, self.resume = [], [], [], [], []
        self.after = None

    def boundary(self, pc):
        if pc in SITES:
            self.call = (pc, self.cy)
        if pc == 0x38E14:
            self.starts.append(self.cy)
        if pc == 0x3FFFE:
            raise Done
        if self.flag(7) and self.cy > 1:
            if self.after is None:
                self.after = self.cy
                assert self.sp == 0x21FF and not self.return_stack
            if pc != 0x24B3A and not self.resume:
                raise Done
            self.resume.append(self.cy - self.after)
            if len(self.resume) == 8:
                raise Done

    def read(self, addr):
        if addr == 0x46:
            self.samples.append(self.cy)
        return super().read(addr)

    def write(self, addr, value):
        if addr == 0x22:
            self.ports.append((self.cy, value))
        if addr in (0x47, 0x35, 0x6E):
            self.writes.append((self.cy, addr, value))
        super().write(addr, value)

    def fragment(self, site):
        self.mem[0xA9D] = 7 if site == 0x2E168 else 0
        self.setflag(7, True)
        if site == 21:
            self.setflag(7, False)
            self.pushreturn(0x3FFFE)
            self.cy = rx_chain.ENTRY - 3  # charge the vector JMP in the interpreter
        try:
            self.run(4 * 21 if site == 21 else SITES[site], 500)
        except Done:
            pass
        assert self.flag(7) and (self.resume or self.sp == 0x21FF and not self.return_stack)
        if site != 21:
            assert self.after is not None
        return self

    def z(self, pending, homed, awake, limit, endstop):
        self.mem[0x487], self.mem[0x673] = homed, 4 * awake
        self.put(0x46A, pending, 4)
        self.put(0x47E, 256000, 4)
        self.put(0x482, 1664, 2)
        self.put(0x45E, {-1: -1664, 0: 1000, 1: 256000}[limit], 4)
        self.mem[0x100] = 253 if endstop else 255
        self.mem[0x26] = 191 if endstop else 255
        return self


def waiting(img):
    times = {}
    # Partition each 32-bit comparison by its sign and equality. No
    # active queue, direct motion, pause, scan, inhibition or faults.
    for z, h, ready, limit, stop in product((-1, 0, 1), range(2), range(2), (-1, 0, 1), range(2)):
        blocked = ((limit == 1 or stop) if z > 0 else (limit == -1 if h else stop))
        moving = bool(z and (h or ready) and not blocked)
        for lead, armed, q in ((1, False, -1), (0, False, -1), (0, True, -1), (0, True, 1)):
            c = Cpu(img, q, lead, armed=armed).z(z, h, ready, limit, stop).fragment(WAIT)
            assert c.resume == [0, 1, 3, 5, 6, 8, 13, 15], c.resume
            assert bool(c.call) != moving and c.mem[E+14] == int(not moving)
            if moving:
                assert not c.writes and c.get(E, 2, True) == q + lead
                tag = "moving"
            else:
                assert c.call[0] == WAIT and c.get(E, 2, True) == q
                assert len(c.starts) == (0 if armed else 1 + lead)
                tag = ("limited" if z else "settled", lead, armed)
            times[tag] = max(times.get(tag, 0), c.after)
    assert times == {
        "moving": 145, ("settled", 1, False): 316, ("settled", 0, False): 244,
        ("settled", 0, True): 153, ("limited", 1, False): 375,
        ("limited", 0, False): 303, ("limited", 0, True): 212,
    }
    print("Z_WAIT", times, c.resume)
    return times, c.resume


def calls(img):
    # For q != 0 the caller only tests the false result. Vary independently
    # the direction class, retained/rewritten target, split chunk, requested
    # lead and object state. Deliberately include overapproximations.
    trials = 0
    values = {}
    for site in SITES:
        for q, lead, d, adv, drain, (armed, remaining, delta) in product(
                DEBT, (0, 1, 2, 16383), (-1, 0, 1), range(2), range(2),
                [(True, 0, 1)] + [(False, r, o) for r in (0, 254, 255) for o in (0, 1, 2, 255)]):
            if not adv and lead:
                continue
            c = Cpu(img, q, lead, d, 255, remaining, delta, armed, drain, adv)
            if site == WAIT:
                c.z(-1, 1, 0, -1, False)
            if site == 0x2E168:  # stopped boundary with queued owner and zero rate
                c.put(0x168B, 0x1000, 2)
                c.mem[0x78B] = 1
            c.fragment(site)
            assert c.call[0] == site and c.mem[E+14] and c.mem[0x6E] == 7
            assert c.get(E, 2, True) == q and c.get(E+2, 2) == 0 and not c.ports
            assert len(c.samples) == 1 - armed
            if armed:
                assert not c.writes
            else:
                assert c.writes[0][1:] == (0x35, 2) and c.writes[-1][1:] == (0x6E, 7)
                if delta > 1:
                    n = min(remaining, 254)
                    assert c.writes[1][1:] == (0x47, (158 + (n+1 if n else 2)) % 256)
                    assert c.writes[2][1:] == (0x35, 2) and c.writes[2][0] - c.samples[0] < 64
                    assert c.get(E+9, 4) == remaining - n
                else:
                    assert len(c.writes) == 2 and c.get(E+9, 4) == remaining
            trials += 1
            values[site] = max(values.get(site, 0), c.after)
    assert trials == 11700
    assert values == {0x11398: 263, 0x1AE2E: 254, WAIT: 398, 0x2E168: 320, 0x32334: 259}
    print("CALLS", trials, values)
    return max(values.values())


def vector(img):
    times = {}
    for q, d, interval, rest, drain, adv in product(
            (*DEBT, 0), (-1, 0, 1), (18, 36, 72, 254, 255, 0xffffffff),
            (0, 1, 254, 255, 0xffffffff), range(2), range(2)):
        if rest > interval:
            continue
        c = Cpu(img, q, 0, d, interval, rest, armed=True, drain=drain, advance=adv).fragment(21)
        sign = 1 if q > 0 else -1
        pending = q
        if rest:
            tag, n = "chunk", rest
            assert not c.ports
        elif q and d == sign:
            tag, n = "step", interval
            pending -= sign
            level = int(d > 0)*64
            assert c.ports == [(117, level+16), (148, level)]
            assert c.cy == (233 if interval <= 254 else 236)
            assert c.samples == [186 if interval <= 254 else 189]
        elif q and (not adv or abs(q) >= 2 or drain):
            tag, n = "direction", 40
            assert len(c.ports) == 1 and c.ports[0][1] == int(q > 0)*64
            assert c.ports[0][0] <= (127 if q > 0 else 128)
            assert c.get(E+13, 1, True) == sign
        else:
            tag, n = "held" if q else "off", 0
            assert not c.ports and not c.samples and c.mem[0x6E] == 5
        assert c.get(E, 2, True) == pending and c.cy <= 262
        if n:
            start, = c.samples
            assert c.writes[0][1:] == (0x47, (159 + min(n, 254)) % 256)
            assert c.writes[1][1:] == (0x35, 2) and c.writes[1][0] - start < 64
            assert c.get(E+9, 4) == max(n - 254, 0)
            assert c.mem[0x6E] == 7
        else:
            start = 0
        t, s = times.get(tag, (0, 0))
        times[tag] = max(t, c.cy), max(s, start)
    # A pending enabled Timer3 heater compare takes precedence even
    # when a drain has already aligned the final reverse pulse.
    for q in (-1, 1):
        for d in (-1, 1):
            c = Cpu(img, q, direction=d, armed=True, drain=True)
            c.mem[0x71] = c.mem[0x38] = 2
            c.fragment(21)
            assert c.mem[0x809] and c.mem[0x6E] == 5 and not c.ports
    print("VECTOR", times)
    return times


def crossings(img):
    for lead, armed, d in product((0, 1, 2, 16383), range(2), (-1, 0, 1)):
        c = Cpu(img, 0, lead, d, armed=armed, drain=True).fragment(WAIT)
        assert c.call[0] == WAIT and not c.mem[E+14] and not c.get(E, 4)
        assert c.r[17] == 1 and not c.writes and not c.ports
        if armed:
            empty = Cpu(img, 0, 0, d, armed=True).fragment(21)
            assert not empty.ports and empty.mem[0x6E] == 5
    for lead in (1, 2, 16383):
        # Release through zero or from exactly zero to a negative balance.
        c = Cpu(img, -1, lead, armed=True).fragment(WAIT)
        assert c.get(E, 2, True) == -1 and c.mem[E+14] and not c.writes
    c = Cpu(img, -1, drain=True)
    c.mem[0x856] = 1  # direct motion not finished
    c.fragment(WAIT)
    assert c.call is None and not c.mem[E+14] and not c.writes


def tail(max_mask, waiting_times, service, selection):
    assert selection == 3963
    assert service == {"step": (236, 189), "chunk": (161, 115), "direction": (188, 141),
                       "held": (170, 0), "off": (147, 0)}
    # Direction and chunk estimates go up to the TCNT0 sample, not the
    # later OCR write. Charge each flag from that sample. Never subtract
    # overdue clocks from a new physical cooldown.
    align = selection + service["direction"][1] + 42*64
    last = selection + service["step"][0]

    def chunks(i):
        k = (i+253) // 254
        return k*(selection+service["chunk"][1]) + 64*(i+2*k)

    # A retained old target can cost an extra service without reducing
    # the remaining wait. It was current or one tick ahead at the IN.
    for i in (18, 36, 72, 254, 255, 508, 509, 0xffffffff):
        first = max_mask + 128 + chunks(max(40, i)) + align + last
        extra = chunks(i) - service["chunk"][1] + service["step"][1]
        print("DRAIN_RETI", i, first, extra, [first+(n-1)*extra for n in (2, 22, 56)])
    # Already held, compare masked, no cooldown. A new target uses
    # the guard of two ticks; the old, near target is no later.
    for z in ("settled", "limited"):
        mask = waiting_times[z, 0, False]
        print("SINGLETON", z, mask + 3*64 + align + selection + 117,
              mask + 3*64 + align + last)


def uart(img, w, fg, service, profiles, events, own, quiet):
    assert (own[21], own[23], own[25]) == (262, 87, 86)
    pulse = 233  # I=36, checked in vector()
    off = service["held"][0]
    direction = service["direction"][0]
    touched = profiles["keys"]["both"]
    adc = profiles["ticks"]["temperature"]
    plain = events[0][0]
    assert (adc, touched, plain) == (564, 588, 324)
    settled, correction = quiet[1][0], quiet[2][0]
    # At most one fresh idle Timer1. h previous returns to foreground,
    # then all remaining work nested. Include one foreground instruction
    # immediately after the saved SREG and one per foreground return.
    def series(mask, a, b, overflow, gates, late=False):
        count = bool(a) + bool(b) + bool(overflow)
        work = []
        for i in range(7-count):
            current = a if i or not late else 0
            k = i + bool(current) + bool(b) + bool(overflow)
            price = mask + current + b + (own[23] if overflow else 0)
            bound = fg[k+1]
            if gates:
                bound = max(bound, *(fg[h+1] + gates[k-h] for h in range(k+1)))
            work.append(price + bound)
        return rx_chain.consecutive(work, own[25])

    def check(label, mask, a, b, overflow, gates, late=False):
        seq = series(mask, a, b, overflow, gates, late)
        assert seq and seq[-1][1] < 2400
        # A step at I=36 cannot generate a second selection before the
        # 186-clock sample plus 37 ticks and one clock. Direction setup
        # takes longer; held singleton service disables its compare.
        assert 186 + 37*64 + 1 > 2400 and 41*64 + 1 > 2400
        cap = b
        while series(mask, a, cap+1, overflow, gates, late):
            cap += 1
        print("DRAIN_RX", label, mask, a, b, overflow, seq, "B limit", cap)

    # Z can move: cancelDrain is selected. If A is active, require the
    # old cooldown to be in its last chunk, no lead, pending +/-1.
    check("z_step", w["moving"], pulse, adc, False, correction)
    assert series(w["moving"], pulse, adc+1, False, correction) is None
    check("z_hold", w["moving"], off, touched, False, correction)
    check("z_no_a", w["moving"], 0, touched, True, correction)
    # With an already awake driver allow all branches on OCIE0A and
    # OCF0A. Ignore the extra possible opening at 0x292b8 conservatively.
    ready = [rx_chain.ENTRY + solo_age.longest(img.code, 0x290bc, pc, solo_age.IDLE)
             for pc in solo_age.SLOTS]
    assert ready == [170, 235, 236, 627, 628, 629, 630, 631]
    check("z_awake", w["moving"], pulse, touched, False, ready)
    check("z_awake_late", w["moving"], pulse, touched, True, ready, late=True)
    # Settled correction and a final reversal (known old direction).
    check("held", w["settled", 0, False], direction, profiles["ticks"]["both"], False, settled)
    check("armed", w["settled", 0, True], direction, plain, True, settled)
    # When lead release first fails to arm a reversal, drain retries
    # immediately. Include a correction limited at the travel boundary.
    check("double", w["limited", 1, False], direction, touched, True, None)


def pricing():
    original, saved = timing.price, phasebounds.check
    responses, rows = [], []

    def priced(*args, **kw):
        q, m, response = original(*args, **kw)
        responses.append(response)
        return q, m, response

    def capture(board, fg, profiles, events, own, pre, resume, tail, quiet):
        rows.append((board, profiles["keys"], profiles["ticks"], events[0], own, quiet))
        saved(board, fg, profiles, events, own, pre, resume, tail, quiet)

    with patch.object(phasebounds, "check", capture), patch.object(timing, "price", priced), \
            patch.object(sys, "argv", sys.argv + ["intervals", "--single"]):
        startup_refill.main()
    assert len(rows) == 1 and responses == [4225]
    return rows[0], responses[0]


def check(img, row, response):
    board, keys, ticks, plain, own, quiet = row
    assert board == "RF2000-X44"
    assert img.addr("Printer::extrusionOutput") == E and img.sizes["Printer::extrusionOutput"] == 17
    assert {pc for pc, (_, op, operands, _) in img.code.items()
            if op == "call" and int(operands[0], 0) == 0x38F18} == set(SITES)
    w, fg = waiting(img)
    mask = calls(img)
    crossings(img)
    service = vector(img)
    tail(mask, w, service, response - own[21])
    uart(img, w, fg, service, {"keys": keys, "ticks": ticks}, [plain], own, quiet)
    print("SOLO_DRAIN PASS", board, "releaseProof=False")


def main():
    if not __debug__ or len(sys.argv) != 5 or startup_refill.IMAGES.get(sys.argv[4]) is not startup_refill.CANDIDATE:
        raise SystemExit("Supply firmware, observer, corrected archive and its SHA-256")
    row, response = pricing()
    check(candidate_image(Path(sys.argv[3])), row, response)


if __name__ == "__main__":
    main()
