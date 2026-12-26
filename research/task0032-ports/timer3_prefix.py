"""Follow RF2000 UART windows from the beginning of a hot 98 mm/s trial.

Use replay.py's four pinned inputs, X19 or X44, and one selector.
#2988 retains the original interface (heater seed zero). For the second
image use 'aligned' with no seed or 'first' and append 0 or 204.
For the latter also apply three different GPIO pulses for three PWM
intervals. These are sample changes, shorter than foreground debounce.
Seed 204 is a stress case, not an observed power-on phase.
Append --all-phases for the corrected image to check each of the 640
integer start delays. The original 27 witnesses remain mandatory.

* first: hold packet 130 for the first Timer3 wrap with both counters zero.
* zero: original late window, Timer3 counter initially zero.
* early: original late window with a Timer3 offset from the outset.
* aligned: same late window and Timer3 offset on the second image,
  projecting m=1728/2112 completed PWM services onto the software counters.
  At the selected wrap this aligns their values with regular service from
  phase zero. It does not reconstruct the preceding startup. With both
  counters starting together at zero, COMPB m would only flag 64 cycles
  after the nominal m*4096 origin of this prepared fixture. The fresh ADC
  conversion, zero millis origin and independent watchdog timer are retained.

The heater seed is fixed before the first instruction. All thermal service, ADC,
serial reception, TX completion and motion run forward from the powered
fixture. The fixture still starts with prepared motion and warm peripherals.
Timer3 and Timer0 enable timing on a physical boot is outside its scope.
Each branch checks two consecutive packets through the last UDR read.
It does not establish parsing or execution of the two commands.
"""

from collections import deque
from functools import partial
from hashlib import sha256
import json
import os
import sys
from typing import NamedTuple
from unittest.mock import patch

import packet_phase
from packet_check import WIRE, ZIP
import replay
from rx_observer import EVENT_SITES, event_mask
from timer3_window import counter_contract
import uart_sweep

COUNTER = {"X19": 27648, "X44": 33792}
N = {"X19": 10560, "X44": 6080}
LEAD = {"X19": 102, "X44": 145}

# Packet, port, TCNT3 -> ISR clocks, maxima (UDR age, wire delay, byte in packet).
# Each number is a regression observation for this particular archive.
EXPECTED = {
    (130, "X19", 0): (594, [(785, 64, 0), (833, 448, 3)]),
    (130, "X44", 0): (594, [(920, 0, 0), (667, 480, 16)]),
    (223, "X44", 0): (485, [(600, 145, 0), (638, 416, 16)]),
    (223, "X44", 33792): (592, [(710, 145, 0), (472, 480, 3)]),
    (256, "X19", 0): (488, [(709, 448, 12), (494, 512, 3)]),
    (256, "X19", 27648): (597, [(862, 102, 0), (666, 192, 16)]),
}


class Image(NamedTuple):
    source: str
    elf: str
    hex_file: str
    listing: str
    sites: tuple


class Trial(NamedTuple):
    image: Image
    seed: int
    clocks: int
    worst: tuple
    buttons: int = 0


ARCHIVE = Image(
    replay.QUALIFICATION, replay.ELF, replay.HEX, replay.LISTING_BODY, tuple(EVENT_SITES)
)
# The CI evidence binds the exact checkout used for the build.
# Register any future CI bundle separately, only after verifying all pins.
CANDIDATE = Image(
    "357988099d0d52480b8ea785bb44b8549069eb46",
    "5a61a5cf499e61e3be886b259613d2255e41f6de6c5faec9df590e7309bd25d8",
    "da1ef8d75b2d1b3fb86fcf92a5d836dfefcccf460691ba13aa9a35b8554177e1",
    "5b1bbfc5ebb9a06308da34157373638587513a1e68269262d86ee68fe3a02885",
    (0x28A3C, 0x28A1C, 0x28C04, 0x28C4C),
)
IMAGES = {
    ZIP: ARCHIVE,
    "12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1": CANDIDATE,
}
# Candidate first-wrap measurements. No inheritance of earlier clock limits.
FIRST = {
    ("X19", 0): (594, [(785, 64, 0), (833, 448, 3)]),
    ("X19", 204): (661, [(1123, 0, 0), (588, 512, 3)]),
    ("X44", 0): (594, [(920, 0, 0), (667, 480, 16)]),
    ("X44", 204): (661, [(1162, 0, 0), (599, 544, 3)]),
}

# Switch mask -> ISR clocks and both maximal byte ages with their witnesses.
# 1024 Pause, 9 OK + Back, 2047 all inputs (synthetic).
PULSES = {
    ("X19", 0, 1024): (594, ((785, 64, 0), (843, 480, 3))),
    ("X19", 0, 9): (594, ((785, 64, 0), (844, 480, 3))),
    ("X19", 0, 2047): (594, ((785, 64, 0), (843, 480, 3))),
    ("X19", 204, 1024): (706, ((1168, 0, 0), (633, 512, 3))),
    ("X19", 204, 9): (714, ((1176, 0, 0), (631, 512, 3))),
    ("X19", 204, 2047): (726, ((1188, 0, 0), (636, 512, 3))),
    ("X44", 0, 1024): (594, ((920, 0, 0), (600, 544, 16))),
    ("X44", 0, 9): (594, ((920, 0, 0), (600, 544, 16))),
    ("X44", 0, 2047): (594, ((920, 0, 0), (601, 544, 16))),
    ("X44", 204, 1024): (706, ((1207, 0, 0), (643, 544, 3))),
    ("X44", 204, 9): (714, ((1215, 0, 0), (644, 544, 3))),
    ("X44", 204, 2047): (726, ((1227, 0, 0), (643, 544, 3))),
}


# Candidate only, no button changes. Maxima measured independently of #2988.
ALIGNED = {
    "X19": (597, ((719, 101, 0), (657, 352, 3))),
    "X44": (594, ((921, 96, 0), (584, 384, 3))),
}


def select(digest, port, mode, option):
    image = IMAGES.get(digest)
    if image is CANDIDATE and port in N and mode == "aligned" and not option:
        return Trial(image, 128, *ALIGNED[port])
    if image is None or port not in N or mode not in ("first", "zero", "early"):
        raise SystemExit("Unknown image, port or trial")
    if image is ARCHIVE:
        if option:
            raise SystemExit("#2988 uses the original zero seed only")
        seed = 0
        packet = 130 if mode == "first" else uart_sweep.PROBES[port][0]
        initial = COUNTER[port] if mode == "early" else 0
        clocks, worst = EXPECTED[packet, port, initial]
    else:
        if mode != "first" or option not in (["0"], ["204"]):
            raise SystemExit("Candidate requires first with seed 0 or 204")
        seed = int(option[0])
        clocks, worst = FIRST[port, seed]
    return Trial(image, seed, clocks, tuple(worst))


def schedule(host, now, port, start):
    """Charge the extension or release two already charged commands together."""
    from g1_manifest import encode_binary_v2_g1

    rx = host.rx
    packet, _ = uart_sweep.PROBES[port]
    if packet == 256:
        uart_sweep.append(host, now, start)
        x = 258 * 400 / 2000
        frame = encode_binary_v2_g1(272, dict(x=x, e=x / 16, f=5880))
        host.frames += (frame,)
        host.ack_frames += (b"ok 271\r\n", b"ok 272\r\n")
        host._fill(now)
    assert len(host.scheduled) >= packet + 2
    assert now < min(start, rx.next_event) and host.outstanding in (44, 110)
    assert host.scheduled[packet - 1]["lastFrameComplete"] + 24 <= start
    assert all(c["queued"] <= now for c in host.scheduled[packet:])
    assert all(i >= 22 * packet for _, _, i in rx.events)
    # Retain all later gaps. Translate only future host transmit events.
    offsets = []
    offset = 0
    for i, row in enumerate(host.scheduled[packet:]):
        if i < 2:
            offset = start + i * 14080 - row["wireStart"]
        offsets.append(offset)
        row["wireStart"] += offset
        row["lastFrameComplete"] += offset
    host.next_start += offsets[-1]
    index = packet * 22
    for i, f in enumerate(rx.frames[index:]):
        f["start"] += offsets[i // 22]
        f["complete"] += offsets[i // 22]
    rx.events = deque((t + offsets[(i - index) // 22], k, i) for t, k, i in rx.events)
    assert rx.next_event == start
    assert bytes(x["value"] for x in rx.frames[index:index + 44]) == b"".join(host.frames[packet:packet + 2])


def observe(host, port, initial, delay, output, trial):
    from foreground_fixture import Foreground
    from nested_e_linked import NestedE

    packet, ready = uart_sweep.PROBES[port]
    k = 4096 if packet == 130 else N[port]
    assert ready + LEAD[port] == k * 4096
    rx = host.rx
    idx = 22 * packet
    original = Foreground.observe_mask
    begin = NestedE.begin_peripheral
    pcs, phases, ages_z = [], [], []
    sites = trial.image.sites
    seed = trial.seed

    samples = []
    publication = []
    if trial.buttons:
        from panel_edge import JOG, KEY, PINS, priority

    def peripheral(clock, vector, *args, **kwargs):
        result = begin(clock, vector, *args, **kwargs)
        p = clock.peripherals
        if vector != 22:
            return result
        j = len(p.services[22]) + 1 - k
        if trial.buttons and 0 <= j <= 5:
            cpu = clock.c
            assert not cpu.get(JOG, 4)
            samples.append(cpu.get(KEY, 2))
            if j in (0, 3):
                for i, (pin, shift) in enumerate(PINS):
                    if trial.buttons & (1 << i):
                        assert not cpu.mem[pin+1] & (1 << shift)
                        assert bool(cpu.mem[pin] & (1 << shift)) == (j == 0)
                        cpu.mem[pin] ^= 1 << shift
        if j == 0:
            current = p.current
            phases.append(clock.c.mem[p.power.pwm])
            ages_z.append(clock.c.symget("ZMotion::physicalClock_", 4))
            previous = clock.original_boundary
            if seed == 128:
                n = initial // 16 + k - 1
                c = clock.c
                assert len(p.adc.reads) == k - 1 and p.t0.ocr[1] == 0
                assert p.get("temperatureAdcCount") == 31 and p.get("temperatureAdcSum", 2) == 31 * 512
                assert p.get("temperatureAdcPosition") == (n // 32) % 3
                assert c.symget("__vector_22::pwm_count_cooler") == n % 256 == 255
                assert c.symget("__vector_22::counter100Periodical", 2) == n % 391
                assert c.symget("__vector_22::counter10Periodical") == n % 39
                long_period = n % 125 >= 62
                assert c.symget("__vector_22::longCompensationPeriod") == long_period
                assert c.symget("__vector_22::compensationCountdown") == (125 if long_period else 62) - n % 125
                assert c.mem[p.power.pos] == 254 and c.mem[0x71] == 2

            def record(pc):
                if p.current is current and pc in sites:
                    pcs.append(pc)
                if seed == 128 and p.current is current and pc == 0x28BFC:
                    # First boundary after ST Z,r24 set temperatureAdcReady[index].
                    index = (n // 32) % 3
                    address = c.img.addr(p.names["temperatureAdcReady"]) + index
                    assert c.r[30] + 256 * c.r[31] == address and c.mem[address] == 1
                    assert c.get(c.img.addr(p.names["temperatureAdcValues"]) + 2 * index, 2) == 2048
                    stamp = c.get(c.img.addr(p.names["temperatureAdcPublishedAt"]) + 4 * index, 4)
                    assert stamp == p.get("elapsedMs", 4)
                    when = clock.now()
                    lease = (p.t3.ocr[0] - p.t3.counter_at(when)) & 65535
                    watchdog = (p.t5.ocr[0] - p.t5.counter_at(when)) & 65535
                    assert p.t3.ocr[0] == p.power.grants[-1]["deadline"]
                    assert 4 < min(lease, watchdog) <= max(lease, watchdog) <= 12500
                    publication.append((when, stamp, lease, watchdog))
                return previous(pc)

            clock.original_boundary = record
        return result

    def expect_tail(fg):
        # Extend only the diagnostics of the two new host packets.
        from dataclasses import replace
        from g1_manifest import G1Entry, decode_binary_v2_g1

        cmd = fg.commands
        assert cmd.input_frames == host.frames[:256] and cmd.lines[-1] == 270
        entries = tuple(G1Entry(*decode_binary_v2_g1(f), f) for f in host.frames[256:])
        assert tuple(e.line for e in entries) == (271, 272)
        cmd.input_frames = host.frames
        cmd.lines += (271, 272)
        cmd.manifest = replace(cmd.manifest, lines=cmd.lines, frames=host.frames,
                               entries=cmd.manifest.entries + entries)
        cmd.expected_feeds = dict(cmd.expected_feeds)
        velocity = cmd.expected_feeds[270][-1]
        cmd.expected_feeds.update({n: (velocity, velocity) for n in (271, 272)})
        if seed == 128:
            # At this phase the parser can reach N271 before the last byte
            # of N272. Extend the diagnostic motion oracle as well. Keep
            # the original 256 frames, feeds and geometry exactly intact.
            from types import FunctionType
            from g1_manifest import expected_motion, expected_feed_sequence
            from g1_stream_linked import make_manifest

            digest = "ff402b7daa2c7af86fa18cad787e91063fe462f64f861c943b050279f7a2d3ce"
            assert make_manifest.__globals__["DIGEST"] == WIRE[98]
            assert sha256(b"".join(host.frames)).hexdigest() == digest
            extend = FunctionType(make_manifest.__code__, dict(make_manifest.__globals__, DIGEST=digest))
            manifest, expected = extend(fg.planner.initial, {"count": 258})
            assert manifest.frames == host.frames and manifest.lines == cmd.lines
            assert tuple(fg.planner.expected.values()) == tuple(expected[:256])
            assert expected_feed_sequence(manifest, expected) == cmd.expected_feeds
            fg.planner.expected.update((row["line"], row) for row in expected[256:])
            cmd.expected_motion = expected_motion(manifest.lines, expected)
        # The series observer compares the whole expected ACK byte string.
        # Extend its copy in this child only, before any new UART start.
        ns = host.observe.__func__.__globals__
        assert ns["ACK"] == b"".join(host.ack_frames[:256])
        ns["ACK"] += b"".join(host.ack_frames[256:])

    def boundary(fg, now, enabled):
        if packet == 256 and len(fg.commands.lines) == 256:
            assert now < ready + delay - 616
            expect_tail(fg)
        original(fg, now, enabled)
        if now < ready + delay + 43 * 640:
            return
        assert now < ready + delay + 43 * 640 + 3000
        if len(rx.reads) < idx + 44:
            return
        p = fg.peripherals
        t3 = p.t3
        assert t3.initial == initial and not t3.phase
        assert p.initial["initialHeaterPwmPhase"] == seed
        assert not p.get("heaterLeaseFailed") and fg.c.mem[p.power.duty] == 255
        p.power.check_live()
        assert phases == [(seed + 2 * (k - 1)) % 256]
        events = event_mask(k + initial // 16, 0) if seed == 128 else event_mask(k, seed)
        assert events == (12 if seed == 204 else 4)
        assert pcs == ([sites[2], sites[3]] if seed == 204 else [sites[2]]), pcs
        pwm = p.services[22][k - 1]
        adc = p.adc.reads[k - 1]
        assert pwm["due"] == k * 4096 + 64
        assert pwm["due"] <= pwm["start"] < adc["lowCycle"] < adc["highCycle"] < pwm["end"]
        assert adc["value"] == 512 and adc["channel"] == p.channels[((k - 1) // 32) % 3]
        wraps = list(range(256 * (65536 - initial), now + 1, 1 << 24))
        assert wraps == t3.events[1] and not t3.coalesced[1]
        clears = [v for v in t3.clears if v["bit"] == 1]
        assert [v["firstPending"] for v in clears] == wraps
        # No synthetic edits to Z age. The first-wrap and X44 trials are
        # unsaturated at COMPB entry, both post-stream trials saturated.
        assert 0 <= ages_z[0] <= 0xFFFFFF
        assert (ages_z[0] == 0xFFFFFF) == (packet == 256)
        assert pwm["end"] - pwm["start"] == trial.clocks
        if packet == 130 or initial:
            assert wraps[-1] == k * 4096
            assert adc["highCycle"] < clears[-1]["cycle"] < pwm["end"]
        else:
            assert wraps[-1] < ready
        assert not rx.dropped and not rx.max_shift_hold
        assert not rx.fifo and not rx.shift and not rx.pending_read
        rows = rx.reads[idx:]
        assert len(rows) == 44
        for i, row in enumerate(rows):
            assert row["id"] == idx + i and row["status"] == 0
            assert row["value"] == rx.frames[idx + i]["value"]
            assert row["complete"] == ready + delay + 640 * i
        if trial.buttons:
            action = priority(trial.buttons, False)
            expected = [0, action, action, action, action, 0] if seed else [0, 0, 0, action, 0, 0]
            assert samples == expected and not fg.c.get(KEY, 2), (samples, expected)
        ages = [row["readComplete"] - row["complete"] for row in rows]
        assert min(ages) >= 33 and max(ages) < 1280
        assert not fg.c.symget("UsbSerial::lossFlags_")
        data = dict(phase=phases[0], age=ages_z[0], pwm=[pwm[key] - ready for key in ("start", "end")],
                    adc=adc["highCycle"] - ready, wraps=wraps,
                    clear=clears[-1]["cycle"] - ready if wraps[-1] == k * 4096 else None,
                    ages=ages)
        if seed == 128:
            (published, stamp, lease, watchdog), = publication
            assert clears[-1]["cycle"] < published < pwm["end"]
            data.update(publish=published - ready, stampMs=stamp, channel=adc["channel"],
                        leaseTicks=lease, watchdogTicks=watchdog)
        if trial.buttons:
            data["keys"] = samples
        payload = json.dumps(data).encode()
        assert len(payload) < 1024 and os.write(output, payload) == len(payload)
        os._exit(0)

    NestedE.begin_peripheral = peripheral
    Foreground.observe_mask = boundary


def branch(host, now, port, initial, trial, all_phases):
    packet, ready = uart_sweep.PROBES[port]
    begin = ready - 616
    if getattr(host, "t3_probe", False) or now < begin - 4000:
        return
    host.t3_probe = True
    rx = host.rx
    assert rx.peripheral_first and not rx.fifo and not rx.shift and not rx.pending_read
    assert len(rx.reads) == packet * 22 and not rx.dropped and not rx.max_shift_hold
    assert host.credit == 127 and host.frame_period == 14080
    assert sha256(b"".join(host.frames)).hexdigest() == WIRE[98]
    assert all(r["id"] == i and not r["status"] and r["value"] == rx.frames[i]["value"]
               and 0 < r["readComplete"] - r["complete"] < 1280 for i, r in enumerate(rx.reads))
    assert all(r["wireComplete"] < r["receivedAt"] <= now for r in host.received)
    assert all(v["outstanding"] <= host.credit for v in host.ledger)
    if trial.seed == 128 and port == "X44":
        # 223 frames have arrived. The host still awaits ACK 223.
        assert packet == 223 and len(host.scheduled) == 227 and len(host.received) == 222
        assert host.ack_line == 222 and host.ack_byte == 0 and not host.pending
        assert host.scheduled[222]["lastFrameComplete"] == 24462373
        assert host.outstanding == 110 and host.received[-1]["line"] == 222
        assert host.received[-1]["wireComplete"] == 24854784 and host.received[-1]["receivedAt"] == 24864000
        assert host.scheduled[226]["queued"] == 24864004 and host.scheduled[226]["wireStart"] == 29178241
    else:
        assert len(host.received) == packet
    if trial.seed == 128:
        # Distinguish the prior ACK on the wire and the modeled host poll
        # from a later command's reception and the independent ADC update.
        print("ALIGNED", port, "prior", initial // 16, "previousAck", host.received[-1],
              "firstByteCompleteAtDelay0", ready, flush=True)
    print("SPLIT", port, initial, now, packet, len(host.received), host.outstanding, flush=True)
    # Sample the byte period every 32 clocks and its final clock. Include
    # both sides of the wrap and the later Compare B flag in the same grid.
    offsets = set(range(0, 640, 32)) | {639}
    for clock in (LEAD[port], LEAD[port] + 64):
        offsets.update((clock - 1, clock, clock + 1))
    trials = [trial]
    if trial.image is CANDIDATE and packet == 130:
        for mask in (1024, 9, 2047):
            clocks, worst = PULSES[port, trial.seed, mask]
            trials.append(Trial(trial.image, trial.seed, clocks, worst, mask))
    for variant in trials:
        if sweep(host, now, port, initial, variant, begin, offsets, all_phases):
            return  # child continues running through the last UDR read
    raise packet_phase.Complete


def sweep(host, now, port, initial, trial, begin, offsets, all_phases):
    packet, _ = uart_sweep.PROBES[port]
    worst = [None, None]
    reference = [None, None]
    delays = range(640) if all_phases else sorted(offsets)
    for delay in delays:
        rd, wr = os.pipe()
        pid = os.fork()
        if not pid:
            os.close(rd)
            # protect() must not unwind shared temporary files on failure.
            packet_phase.child = (None,)
            schedule(host, now, port, begin + delay)
            observe(host, port, initial, delay, wr, trial)
            return True
        os.close(wr)
        _, code = os.waitpid(pid, 0)
        with os.fdopen(rd, "rb") as f:
            assert not code, (port, initial, delay)
            data = json.load(f)
        if trial.buttons:
            print("PULSE_ROW", trial.buttons, delay, data, flush=True)
        else:
            print("ROW", delay, data, flush=True)
        for i, age in enumerate(data["ages"]):
            if delay in offsets and (reference[i // 22] is None or age > reference[i // 22][0]):
                reference[i // 22] = (age, delay, i % 22)
            if worst[i // 22] is None or age > worst[i // 22][0]:
                worst[i // 22] = (age, delay, i % 22)
    assert len(offsets) == 27 and tuple(reference) == trial.worst, reference
    print("T3_PREFIX", port, packet, initial, len(delays), worst, "buttons", trial.buttons,
          "releaseProof=False", flush=True)
    return False


def run(port, mode, trial, all_phases=False):
    initial = COUNTER[port] if mode in ("early", "aligned") else 0
    original = replay.low_supply.install
    probes = {port: (130, (1 << 24) - LEAD[port])} if mode == "first" else {}

    def install(loader, tools, edit, name, port):
        original(loader, tools, edit, name, port)
        per = tools / "task0032/peripheral_fixture.py"
        edit(per, "timer3_counter=0, adc_start_tie=", f"timer3_counter={initial}, adc_start_tie=")
        power = tools / "task0032/mesh_powered.py"
        edit(power, "c.mem[self.pwm]=204", f"c.mem[self.pwm]={trial.seed}")
        edit(power, "initialHeaterPwmPhase=204", f"initialHeaterPwmPhase={trial.seed}")
        if mode == "aligned":
            # One COMPB period = 16 Timer3 ticks. Both offsets span whole
            # 3-channel ADC scans and land in the long compensation interval.
            prior, rem = divmod(initial, 16)
            assert rem == 0 and (prior + N[port]) % 4096 == 0
            assert prior % 96 == 0 and 2 * prior % 256 == trial.seed
            assert 62 <= prior % 125 < 125
            at = "        self.pwm=c.img.addr('__vector_22::pwm_count_heater')"
            setup = [at,
                     "        assert p.channels == [13, 15, 12] and p.t0.ocr[1] == 64",
                     "        assert not p.get('temperatureAdcPosition') and not p.get('temperatureAdcCount')",
                     "        assert not p.get('temperatureAdcSum', 2)"]
            for symbol, size, before, value in (
                    ("pwm_count_cooler", 1, 0, prior % 256),
                    ("counter100Periodical", 2, 0, prior % 391),
                    ("counter10Periodical", 1, 0, prior % 39),
                    ("compensationCountdown", 1, 62, 125 - prior % 125),
                    ("longCompensationPeriod", 1, 0, 1)):
                sym = f"__vector_22::{symbol}"
                setup.append(f"        assert c.symget({sym!r}, {size}) == {before}")
                setup.append(f"        c.symput({sym!r}, {value}, {size})")
            edit(power, at, "\n".join(setup))
            for period in (39, 391):
                edit(per, f" == pwm % {period}\n", f" == ({prior} + pwm) % {period}\n")
        if mode == "first":
            # Keep the credited packets off the wire until the common branch
            # point. All chosen wire starts precede this provisional hold.
            host = tools / "task0032/mesh_host_credit.py"
            previous = "            if self.tail_release is not None and line>self.tail_release[0]:"
            edit(host, previous, "            if line == 131:\n                at = max(at, 17200000)\n" + previous)

    # Restrict the existing inventory checks to one exact source. Pin both
    # source aliases so no other checkout can satisfy the runner's roster.
    image = trial.image
    with patch.multiple(
        replay, QUALIFICATION=image.source, FIRMWARE=image.source, ELF=image.elf,
        HEX=image.hex_file, LISTING_BODY=image.listing,
    ), patch.dict(uart_sweep.PROBES, probes), patch.object(
        uart_sweep, "branch", partial(branch, initial=initial, trial=trial, all_phases=all_phases)
    ), patch.object(replay.low_supply, "install", install):
        replay.main()


if __name__ == "__main__":
    all_phases = sys.argv[-1] == "--all-phases"
    if all_phases:
        sys.argv.pop()
    if not __debug__ or len(sys.argv) not in (7, 8):
        raise SystemExit("Supply firmware, observer, archive, SHA-256, X19 or X44, first/zero/early/aligned and optional seed")
    port, mode = sys.argv[5:7]
    trial = select(sys.argv[4], port, mode, sys.argv[7:])
    if all_phases and trial.image is not CANDIDATE:
        raise SystemExit("Full phases require the corrected image")
    counter_contract(sys.argv[3])
    print("T3_INPUT", trial.image.source, "seed", trial.seed, flush=True)
    sys.argv[5:] = ("stream", "--port", port, "--speed", "98", "--refill", "uart")
    run(port, mode, trial, all_phases)
