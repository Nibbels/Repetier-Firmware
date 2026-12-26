"""Timer1 Z-age ledger at the X19 98 mm/s receive cut, away from a printer.

Same first four inputs as replay.py at ce532c78, with optional --clock-only.
The default observes the prefix. Use --clock-only separately for the
standalone Timer1 correction and isolated accounting controls.
The full prefix independently observes what the actual powered replay did.
Neither experiment synthesizes a successful physical printer trajectory.
"""

from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import packet_phase
from packet_check import WIRE
import replay
import uart_sweep

NAME = "ZMotion::physicalClock_"
LIMIT = 0xFFFFFF
PACKET, READY = uart_sweep.PROBES["X19"]
ARCHIVE = "d54c0c85719cac0ee9d306e1fd1dc7a2a3d04f938aa0f8cca69046e920d152ef"
SAMPLES = (0xEFFFFF, 0xFFFFFE)


def correction(avr, image):
    """One real linked Timer1 Z correction, then settled Timer1 services only.

    With the Z motor ready, released endstops and one positive correction
    outstanding, prescribe an initial delay of 871 CPU cycles, then zero.
    The isolated register model supplies TCNT1 and excludes nested interrupts.
    No injected physicalClock_ value, forced TOP update or age extrapolation.
    """
    class Clock(avr.CPU):
        def read(self, addr):
            if addr == 0x84:
                self.phase = self.cy + self.delay
                return self.phase & 255
            if addr == 0x85:
                return self.phase >> 8
            return super().read(addr)

    c = Clock(image)
    z = "Printer::zMotion"
    assert image.sizes["motorWake"] == 6 and image.sizes[z] == 43
    c.symput("motorWake", 4, 1, 4)  # awake
    c.symput("motorWake", 4, 1, 5)  # ready
    # In travel, homed, with the RF2000 defaults of 1280 steps/mm,
    # 200 mm travel, 1.3 mm overtravel and a quarter-mm queue threshold.
    for offset, value in ((0, 10000), (4, 10000), (12, 1), (32, 256000)):
        c.symput(z, value, 4, offset)
    c.symput(z, 1664, 2, 36)
    c.symput(z, 320, 2, 38)
    c.symput(z, 1, 1, 41)
    c.symput(z, 1, 1, 42)
    c.mem[0x107], c.mem[0x108] = 1, 1  # PK0 enable
    c.mem[0x30], c.mem[0x10A] = 8, 2  # PF3 step, PL1 direction
    c.mem[0x100] = c.mem[0x26] = 255
    c.mem[0x81] = 9  # CTC, CPU clock
    c.put(0x88, 3000, 2)
    c.mem[0x6F] = 2
    for i in range(5594):
        c.cy = 5
        c.delay = 0 if i else 871
        c.edges = []
        c.setflag(7, False)
        c.run(17 * 4)
        assert c.edges == ([] if i else [("Z", 1, 480), ("Z", 0, 564)])
        assert c.symget("motorWake", 2, 4) == 0x0404 and c.mem[0x108] & 1
        assert c.symget(z, 4) == 10001 and c.symget(z, 4, 16) == 1
        assert c.symget(NAME, 4, signed=True) == min(LIMIT, 3001 * i - 1377)
        assert not c.symget(NAME, 1, 4) and c.get(0x88, 2) == 3000
        assert c.cy == {0: 898, 5592: 624, 5593: 597}.get(i, 621)
        if i in (0, 5591, 5592, 5593):
            print("Z_CORRECTION", i, c.symget(NAME, 4, signed=True), c.cy, flush=True)


def clock_only(archive):
    """Run guardedRise and the inlined Timer1 accounting block as separate fragments."""
    sys.path.insert(0, str(replay.TOOLS / "avr-motion-diagnostics"))
    try:
        import linked_motion as avr
    finally:
        sys.path.pop(0)
    assert sha256(Path(avr.__file__).read_bytes()).hexdigest() == (
        "bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e"
    )
    image = avr.Image(archive, replay.BOARD)
    assert image.addr(NAME) == 0x208 and image.sizes[NAME] == 5
    correction(avr, image)
    rise = image.find("ZMotion::guardedRise(")
    assert rise == 0x375B0

    class Instructions(dict):
        def __getitem__(self, pc):
            # Break before the unrelated machine-fault check. No code change.
            if pc == 0x12C26:
                raise StopIteration
            return super().__getitem__(pc)

    image.code = Instructions(image.code)

    def advance(cpu, period):
        cpu.put(0x88, period - 1, 2)
        cpu.cy = 0
        try:
            cpu.run(0x12C12, limit=64)
        except StopIteration:
            assert cpu.pc == 0x12C26 and cpu.popreturn() == 0x3FFFE
        else:
            raise AssertionError("missed accounting block")
        assert cpu.sp == 0x21FF and cpu.symget(NAME, 1, 4) == 0
        return cpu.symget(NAME, 4, signed=True), cpu.cy

    # Nominal idle TOP is 3000. Check pending comparisons separately
    # before the uninterrupted arithmetic controls.
    period = 3001
    idle = avr.CPU(image)
    assert idle.symget(NAME, 4) == LIMIT
    normal = advance(idle, period)[1]
    assert normal == 25
    # Compare already pending before the guarded edge blocks the step.
    blocked = avr.CPU(image)
    blocked.setpair(24, 0x31)
    blocked.r[22] = 8
    blocked.setpair(20, 3200)
    blocked.put(0x84, 700, 2)
    blocked.mem[0x36] = 2
    assert blocked.run(rise) == 3900 and not blocked.edges
    assert blocked.symget(NAME, 4) == LIMIT

    # Force the flag and a post-compare register value at STEP.
    # Charge the resampled phase and skip the next compare exactly once.
    class Pending(avr.CPU):
        def write(self, a, v):
            super().write(a, v)
            if a == 0x31 and v & 8:
                self.mem[0x36] = 2
                self.put(0x84, 7, 2)

    pending = Pending(image)
    pending.setpair(24, 0x31)
    pending.r[22] = 8
    pending.setpair(20, 3200)
    pending.put(0x84, 2992, 2)
    assert pending.run(rise) == 0 and pending.symget(NAME, 1, 4) == 1
    assert pending.symget(NAME, 4, signed=True) == -7
    pending.mem[0x36] = 0
    assert advance(pending, period) == (-7, 10)
    assert advance(pending, period) == (period - 7, normal + 24)

    for age in (*SAMPLES, LIMIT - period, LIMIT - period + 1):
        cpu = avr.CPU(image)
        stamp = -age % period
        n = (age + stamp) // period
        cpu.setpair(24, 0x31)  # PORTF
        cpu.r[22] = 8  # PF3, Z STEP
        cpu.setpair(20, 3200)
        cpu.put(0x84, stamp - 10, 2)  # phase read before the step
        assert cpu.run(rise) == 0 and [e[:2] for e in cpu.edges] == [("Z", 1)]
        assert cpu.symget(NAME, 4, signed=True) == -stamp
        for i in range(1, n + 1):
            assert advance(cpu, period) == (period * i - stamp, normal + 24)
        delay = 27 if age + period > LIMIT else 24
        assert advance(cpu, period) == (min(LIMIT, age + period), normal + delay)
        print("Z_AGE_CLOCK", age, stamp, n, normal, delay, flush=True)


def verify(rows, due):
    """Check all closed epochs, then locate the two hypothetical last edge stamps."""
    expected, x, age = 0, 0, LIMIT
    stamps, saturation = [], []
    for epoch, entry, end, old, new, a0, s0, a1, s1, rises, z in rows:
        assert epoch == expected and epoch <= entry < end < epoch + new + 1
        if epoch:
            assert epoch - previous == old + 1
        assert not s0 and not s1 and a0 == age & 0xFFFFFFFF
        if z:
            # The post-edge sample is the negative of a phase inside this ISR.
            assert z == 1
            age = a1 - (1 << 32)
            assert -65535 <= age < 0 and entry <= epoch - age < end
            stamps.append(epoch - age)
        else:
            age = min(LIMIT, age + old + 1)
            assert a1 == age
            if age == LIMIT and a0 != LIMIT:
                saturation.append(epoch)
        previous, expected = epoch, epoch + new + 1
        x += rises
    assert (len(rows), x, len(stamps), stamps[-1]) == (12705, 9606, 30, 12425685)
    assert saturation == [29207721] and age == LIMIT
    assert (previous, due) == (43250737, 43253738) and previous < READY <= due == expected
    # Even age -65535 just after this earlier service would be saturated
    # at 'previous', with this suffix of credited periods and no new edge.
    threshold = LIMIT + 65535
    start = max(i for i, row in enumerate(rows) if previous - row[0] >= threshold)
    credit = sum(r[3] + 1 for r in rows[start + 1 :])
    assert previous - rows[start][0] == credit >= threshold
    assert credit - rows[start + 1][3] - 1 < threshold and stamps[-1] < rows[start][0]
    print("Z_AGE_PREFIX", len(rows), x, len(stamps), stamps[-1], saturation, previous, due)
    print("Z_AGE_SUFFIX", rows[start][0], credit, len(rows) - 1 - start)

    # Timer1 counts CPU ticks. Timer3 rolls over after 65536 * 256 of
    # those ticks. The +102 rollover in timer3_window.py is hypothetical.
    wrap = READY + 102
    assert wrap % 256 == 0
    earlier = wrap - (65536 * 256)
    # With no lost credit, age = previous - t for the last stamp t.
    # Overshoot requires age < LIMIT and age + (due - previous) > LIMIT.
    first, last = previous - LIMIT + 1, due - LIMIT - 1
    assert last - first + 1 == due - previous - 1
    needed = [previous - age for age in SAMPLES]
    assert needed == [27522098, 26473523] and needed[1] == first
    # Even in a relaxation allowing any timestamp within an existing T1
    # service, only one can overlap this interval. The 0xfffffe sample
    # would fall outside every actual T1 service in the prefix.
    inside = [(r[1], r[2]) for r in rows if r[1] <= last and r[2] > first]
    assert inside == [(26474642, 26476158)]
    assert not any(r[1] <= needed[1] < r[2] for r in rows)
    print("Z_AGE_STAMPS", needed, (first, last), (first - earlier, last - earlier), inside)
    print("Z_AGE_DONE releaseProof=False")


@contextmanager
def observe(port):
    """Watch the same prefix as timer3_window without any cut-time substitutions."""
    from nested_e_linked import NestedE
    from mesh_host_credit import CreditHost
    from foreground_fixture import Foreground

    assert port == "X19"
    previous, original, mask = CreditHost.observe, NestedE.run, Foreground.observe_mask
    data = []
    final = []

    def timer(clock, vector, entry, t1_elapsed=0, **kw):
        if vector != 17:
            return original(clock, vector, entry, t1_elapsed, **kw)
        c = clock.c
        before = c.symget(NAME, 4), c.symget(NAME, 1, 4)
        top = c.get(0x88, 2)
        epoch = entry - t1_elapsed
        done = original(clock, vector, entry, t1_elapsed, **kw)
        after = c.symget(NAME, 4), c.symget(NAME, 1, 4)
        x = sum(pin == "X" and value for pin, value, _ in c.edges)
        z = sum(pin == "Z" and value for pin, value, _ in c.edges)
        data.append((epoch, entry, done, top, c.get(0x88, 2), *before, *after, x, z))
        return done

    def wire(host, now, tx):
        previous(host, now, tx)
        begin = READY - 616
        if final or now < begin - 4000:
            return
        assert sha256(b"".join(host.frames)).hexdigest() == WIRE[98]
        uart_sweep.append(host, now, begin)
        final.append(host)

    def stop(fg, now, enabled):
        mask(fg, now, enabled)
        if now >= READY:
            assert now == fg.mask_start == READY and fg.clock.instruction_pc == 0x12A2C
            assert len(final) == 1 and len(final[0].rx.reads) == PACKET * 22
            assert fg.c.symget(NAME, 4) == LIMIT and not fg.c.symget(NAME, 1, 4)
            assert fg.peripherals.t3.prescale == 256 and not fg.peripherals.t3.initial
            verify(data, fg.t1_due)
            raise packet_phase.Complete

    with patch.object(NestedE, "run", timer), patch.object(CreditHost, "observe", wire), patch.object(
        Foreground, "observe_mask", stop
    ):
        yield
        raise AssertionError("missing X19 receive cut")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (5, 6):
        raise SystemExit("Supply firmware, observer, archive, hash and optionally --clock-only")
    archive = Path(sys.argv[3])
    assert sys.argv[4] == ARCHIVE and sha256(archive.read_bytes()).hexdigest() == ARCHIVE
    if len(sys.argv) == 6:
        assert sys.argv[5] == "--clock-only"
        clock_only(archive)
    else:
        sys.argv.extend(("stream", "--port", "X19", "--speed", "98", "--refill", "uart"))
        with patch.object(uart_sweep, "observe", observe):
            replay.main()
