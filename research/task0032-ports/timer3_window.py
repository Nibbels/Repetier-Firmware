"""Timer3 rollover sensitivity at two fixed hot RF2000 RX cuts.

Rebuild the heated 98 mm/s cut and fork before the packet starts.
At the selected CLI, vary Timer3 and its dates, the heater PWM phase
and the age of the last Z edge. These local sensitivity cases have
not been shown reachable from reset and the run ends inside the packet.

Use the four pinned replay.py inputs followed by X19 or X44. Optionally
append a starting TCNT3 (27648/27647 for X19, 33792/33791 for X44)
to run a separate control from the beginning of the powered fixture.
That control makes no state changes at the later CLI.
"""

from collections import deque
from functools import partial
from hashlib import sha256
from itertools import product
import json
import os
import sys
from unittest.mock import patch

import packet_phase
import replay
import uart_sweep
from packet_check import WIRE


def counter_contract(archive):
    """Relate OCR0B targets to the independent heater phase after reset."""
    from zipfile import ZipFile

    with ZipFile(archive) as z:
        prefix = "RF2000-X44/build/sketch/"
        main = z.read(prefix + "FirmwareMain.cpp").decode()
        hal = z.read(prefix + "HAL.cpp").decode()
        assert "#define PWM_OCR OCR0B" in z.read(prefix + "HAL.h").decode()
        assert main.count("OCR0B") == 1 and "OCR0B = 64;" in main
        assert hal.count("PWM_OCR") == 1 and "PWM_OCR += 64;" in hal
        assert "static uint8_t pwm_count_heater = 0;" in hal
        assert "constexpr uint8_t heaterPwmStep = 2;" in hal
        assert hal.index("pwm_count_heater += heaterPwmStep;") < hal.index(
            "if (pwm_count_heater & 4)"
        )
    # Each invocation advances both counters once. With the production
    # reset values, a B matching zero cannot itself perform a key scan.
    # This does not exclude old pending flags or a different B invocation.
    target, phase = 64, 0
    for _ in range(128):
        phase = (phase + 2) % 256
        if target == 0:
            assert not phase & 4 and (phase + 204) & 4
        target = (target + 64) % 256
    assert (target, phase) == (64, 0)


def seed(fg, port, ready, edge, phase_seed, age):
    """Assume a live epoch with the same sample ages and time to lease expiry."""
    from peripheral_fixture import ram_symbol

    cpu, devices = fg.c, fg.peripherals
    power, t3 = devices.power, devices.t3
    assert fg.clock.instruction_pc == (0x12A2C if port == "X19" else 0x12DF2)
    assert not cpu.flag(7) and fg.mask_start == ready
    assert t3.now == ready and not t3.phase and not t3.initial
    assert t3.prescale == 256 and not t3.flags & 3
    assert cpu.mem[0x71] == 2 and power.high is None and power.consumed is None
    assert len(devices.channels) == 3
    assert cpu.mem[power.pwm] == 74 and devices.t0.ocr[1] == 0
    phase = (phase_seed + 2 * len(devices.services[22])) % 256
    assert phase in (74, 126, 254)
    assert list(cpu.mem[power.pos : power.pos + 2]) == [254, 0]
    cpu.mem[power.pwm] = phase
    if age is not None:
        assert port == "X19" and phase_seed in (0, 128)
        assert cpu.symget("ZMotion::physicalClock_", 4) == 0xFFFFFF
        assert not cpu.symget("ZMotion::physicalClock_", 1, 4)
        cpu.symput("ZMotion::physicalClock_", age, 4)
    assert cpu.symget(ram_symbol(cpu.img, "heaterBatchValid"))
    assert not cpu.symget(ram_symbol(cpu.img, "heaterBatchPrevious"))
    states = list(cpu.mem[power.state : power.state + 3])
    assert states == ([31, 3, 3] if port == "X19" else [3, 3, 3])
    stamps = [
        cpu.img.addr(ram_symbol(cpu.img, "heaterBatchStart")),
        power.stamp,
        power.stamp + 2,
        power.stamp + 4,
    ]
    if port == "X19":
        # r14:r15 carries the HeaterSample pointer past the positive CLI.
        # The linked consume reads its stamp at offsets one and two.
        for pc, expected in {
            0x129F4: ("movw", ("r14", "r20")),
            0x12A60: ("movw", ("r26", "r14")),
            0x12A86: ("adiw", ("r26", "0x01")),
            0x12A88: ("ld", ("r18", "X+")),
            0x12A8A: ("ld", ("r19", "X")),
        }.items():
            assert cpu.img.code[pc][1:3] == expected
        record = cpu.r[14] | cpu.r[15] << 8
        assert cpu.sp < record and record + 2 < len(cpu.mem) and cpu.mem[record] == 0
        assert power.reserved and cpu.get(record + 1, 2) == power.reserved["stamp"]
        stamps.append(record + 1)
    else:
        assert power.reserved is None
    ages = [t3.counter - cpu.get(addr, 2) for addr in stamps]
    budget = (t3.ocr[0] - t3.counter) & 65535
    assert all(0 <= v < 6250 for v in ages) and 4 < budget <= 12500
    if not edge:
        return
    assert ready < edge and edge % 256 == 0
    delta = (-edge // 256) & 65535
    t3.initial = delta
    t3.ocr[0] = (t3.ocr[0] + delta) & 65535
    for addr in stamps:
        value = (cpu.get(addr, 2) + delta) & 65535
        cpu.mem[addr : addr + 2] = value.to_bytes(2, "little")
    if power.reserved:
        power.reserved["stamp"] = cpu.get(record + 1, 2)
        assert "replacement" not in power.reserved
    assert ages == [t3.counter - cpu.get(addr, 2) for addr in stamps]
    assert budget == (t3.ocr[0] - t3.counter) & 65535
    assert t3.next_flag(1) == edge
    power.check_live()


def observe(host, packet, ready, port, offset, delay, output, phase_seed, age, initial):
    """Stop once the receiver has processed seven frames, including a DOR if present."""
    from foreground_fixture import Foreground

    rx = host.rx
    begin = ready - 616
    packet_phase.case = packet, delay
    packet_phase.child = rx, begin, delay, output
    change = begin + delay - host.scheduled[packet]["wireStart"]
    for row in host.scheduled[packet:]:
        row["wireStart"] += change
        row["lastFrameComplete"] += change
    host.next_start += change
    index = packet * 22
    for frame in rx.frames[index:]:
        frame["start"] += change
        frame["complete"] += change
    rx.events = deque((t + change, k, i) for t, k, i in rx.events)
    assert rx.next_event == begin + delay
    observe_mask = Foreground.observe_mask
    captured = []

    def boundary(fg, now, enabled):
        observe_mask(fg, now, enabled)
        if now == ready and not captured and initial is None:
            seed(fg, port, ready, ready + offset if offset else 0, phase_seed, age)
            captured.append(len(fg.peripherals.services[22]))
        if now < ready + 4200:
            return
        assert now < ready + 4400 and fg.clock.rx is rx
        ordinal = len(fg.peripherals.services[22]) - 1 if initial is not None else captured[0]
        assert ordinal + 1 == (10560 if port == "X19" else 6080)
        pwm = fg.peripherals.services[22][ordinal]
        t3 = fg.peripherals.t3
        if initial is not None:
            assert t3.initial == initial and not captured
        assert [x - ready for x in t3.events[1] if x > ready] == ([offset] if offset else [])
        clears = [x["cycle"] - ready for x in t3.clears if x["bit"] == 1 and x["cycle"] > ready]
        reads = rx.reads[index:]
        assert not rx.pending_read and not rx.shift and not rx.fifo
        assert all(r["value"] == rx.frames[r["id"]]["value"] for r in reads)
        assert all(r["complete"] == ready + delay + 640 * (r["id"] - index) for r in reads)
        assert not fg.peripherals.get("heaterLeaseFailed")
        fg.peripherals.power.check_live()
        first = reads[0]["readComplete"] - ready
        data = dict(
            first=first,
            times=[r["readComplete"] - ready for r in reads],
            pwm=[pwm[k] - ready for k in ("start", "end")],
            clears=clears,
            dropped=[(t - ready, i - index) for t, i in rx.dropped],
            shift=rx.max_shift_hold,
            reads=[(v["id"] - index, v["status"]) for v in reads],
            loss=fg.c.symget("UsbSerial::lossFlags_"),
        )
        payload = json.dumps(data).encode()
        assert len(payload) < 1024 and os.write(output, payload) == len(payload)
        os._exit(0)

    Foreground.observe_mask = boundary


def branch(host, now, port, initial=None):
    packet, ready = uart_sweep.PROBES[port]
    begin = ready - 616
    if packet_phase.child is not None or now < begin - 4000:
        return
    rx = host.rx
    assert rx.peripheral_first and not rx.fifo and not rx.shift and not rx.pending_read
    assert len(rx.reads) == packet * 22 and not rx.dropped and not rx.max_shift_hold
    assert host.credit == 127 and host.frame_period == 14080
    assert sha256(b"".join(host.frames)).hexdigest() == WIRE[98]
    if port == "X19":
        uart_sweep.append(host, now, begin)
    assert host.outstanding == (22 if port == "X19" else 110)
    assert now < begin <= rx.next_event == host.scheduled[packet]["wireStart"]
    assert begin >= host.scheduled[packet - 1]["wireStart"] + host.frame_period
    assert all(c["queued"] <= now for c in host.scheduled[packet:])
    assert all(i >= 22 * packet for _, _, i in rx.events)

    # Offset from first phase-zero completion to the next Timer3 wrap,
    # absolute time to first UDR from that same origin, PWM start/end,
    # time of TOV3 clear, if any. Include the first late-wrap control.
    cases = (
        [
            (0, 1238, 506, 1063, 0),
            (102, 1347, 615, 1172, 258),
            (358, 1345, 506, 1170, 819),
            (614, 1345, 506, 1170, 819),
            (870, 1238, 506, 1063, 2494),
        ]
        if port == "X19"
        else [
            (0, 1223, 217, 771, 0),
            (145, 1330, 217, 878, 530),
            (401, 1330, 217, 878, 530),
            (657, 1223, 217, 771, 0),
        ]
    )
    # A Timer3 wrap spans 4096 uninterrupted B periods. If the clocks
    # started in step and no target slipped, an earlier 1728/2112 periods
    # would place the X19/X44 cut at B 12288/8192, with old heater phase
    # 254. Check that phase separately. We do not synthesize the rest
    # of this hypothetical history (ADC delays, other ticks or CPU work).
    n = 10560 if port == "X19" else 6080
    before = -n % 4096
    assert (n + before) * 4096 % (1 << 24) == 0
    assert 2 * before % 256 == 128 and 2 * (n + before - 1) % 256 == 254
    variants = [(204, None, 0), (0, None, 0), (128, None, 0)]
    if port == "X19":
        # Separate hypothetical clock ages for the ordinary add and
        # saturating write. Both exceed the active physical guard.
        for phase in (0, 128):
            variants.extend(((phase, 0xEFFFFF, 24), (phase, 0xFFFFFE, 27)))
    if initial is not None:
        # The previous overflow already changes the foreground and ACKs.
        # Use the same absolute wire opening, never the old CPU state.
        offset = 256 * (65536 - initial) - ready % (1 << 24)
        variants = [(204, None, 0)]
        if port == "X19":
            cases = [(offset, 33, 188, 854, 503)]
            expected = [33, 888, 1455, 2241, 2780, 3233, 3873]
        else:
            cases = [(offset, 33, 228, 889, 541)]
            expected = [33, 927, 1313, 1953, 2593, 3409, 3887]
    for (phase_seed, age, z_cost), (offset, t, b, e, c) in product(variants, cases):
        # No key scan saves 69 clocks. Comparing a latched 254 at
        # counter 254 adds two clocks back (no falling edge at full duty).
        # Only X19 has the modified Z age. It delays both endpoints
        # of B and an in-B W1C. A foreground clear precedes Timer1.
        saved = {204: 0, 0: 69, 128: 67}[phase_seed]
        first, start, end = t - saved + z_cost, b + z_cost, e - saved + z_cost
        clear = c
        if c > b:
            clear += z_cost
            if c > e:
                clear -= saved
            elif phase_seed == 128:
                clear += 2  # ADC follows the full-duty test but precedes the key scan.
        # The third completion is 1280 clocks after the first. The fourth
        # detected start follows 24 clocks later. Test both ties and the
        # first safe clock on each side under peripheral-before-read.
        phases = [0]
        if first >= 1304:
            phases.extend(first - bound for bound in (1304, 1303, 1280, 1279) if first > bound)
        for delay in phases:
            rd, wr = os.pipe()
            pid = os.fork()
            if not pid:
                os.close(rd)
                observe(host, packet, ready, port, offset, delay, wr, phase_seed, age, initial)
                return
            os.close(wr)
            _, code = os.waitpid(pid, 0)
            with os.fdopen(rd, "rb") as f:
                assert not code, (port, offset, delay)
                data = json.load(f)
            print("T3_WINDOW", port, phase_seed, age, offset, delay, data, flush=True)
            if initial is not None:
                assert data["times"] == expected
            assert data["pwm"] == [start, end] and data["first"] == first
            assert data["clears"] == ([clear] if clear else [])
            rx_age = first - delay
            loss = rx_age >= 1304
            assert data["shift"] == max(0, min(24, rx_age - 1280))
            assert data["dropped"] == ([[1304 + delay, 2]] if loss else [])
            assert data["loss"] == (8 if loss else 0)
            assert data["reads"] == [
                [i, 8 if loss and i == 3 else 0] for i in range(7) if not loss or i != 2
            ]
    print(
        "T3_CONTROL",
        port,
        "local" if initial is None else initial,
        "PASS releaseProof=False",
        flush=True,
    )
    raise packet_phase.Complete


def controls(initial):
    original = replay.low_supply.install

    def install(loader, tools, edit, name, port):
        original(loader, tools, edit, name, port)
        if initial is not None:
            edit(
                tools / "task0032/peripheral_fixture.py",
                "timer3_counter=0, adc_start_tie=",
                f"timer3_counter={initial}, adc_start_tie=",
            )

    with patch.object(uart_sweep, "branch", partial(branch, initial=initial)), patch.object(
        replay.low_supply, "install", install
    ):
        replay.main()


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (6, 7) or sys.argv[5] not in uart_sweep.PROBES:
        raise SystemExit("Supply firmware, observer, archive, hash, X19 or X44 and optional TCNT3")
    initial = int(sys.argv.pop()) if len(sys.argv) == 7 else None
    port = sys.argv.pop()
    allowed = (27648, 27647) if port == "X19" else (33792, 33791)
    assert initial is None or initial in allowed
    counter_contract(sys.argv[3])
    sys.argv.extend(("stream", "--port", port, "--speed", "98", "--refill", "uart"))
    controls(initial)
