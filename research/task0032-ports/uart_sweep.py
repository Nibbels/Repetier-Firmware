"""Retest a directed RX arrival with 640 independently executed wire phases."""

from collections import deque
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from unittest.mock import patch

import packet_phase
from packet_check import WIRE, sweep

# Chosen from the two unused openings in the paused finite run. X19 is a
# separate post-stream probe. X44 shifts packet 223, still fully charged.
PROBES = {"X19": (256, 43253658), "X44": (223, 24903535)}


def append(host, now, begin):
    """Continue the same heated host stream by one ordinary 22-byte G1."""
    from g1_manifest import encode_binary_v2_g1

    rx = host.rx
    assert len(host.scheduled) == len(host.received) == 256 and not host.outstanding
    assert not rx.events and not host.pending and host.next_start < now < begin
    x = 257 * 400 / 2000
    frame = encode_binary_v2_g1(271, dict(x=x, e=x / 16, f=5880))
    assert frame.hex() == "cd1100000f0101009a994d429a994d4000c0b74533a8"
    assert host.received[-1]["receivedAt"] < now
    # Charge all bytes through the real host adapter before even the
    # earliest wire start. End each branch at the last UDR read.
    host.frames += (frame,)
    host.next_start = begin
    host._fill(now)
    assert host.outstanding == 22 and host.scheduled[-1]["wireStart"] == begin
    assert len(rx.events) == 44


def trace_first(port, ready):
    """Observe the mask and the first three UDR services in phase zero.

    Hooks are local to the fork. The linked clock has registered the
    complete enclosing Timer1 by the time the last packet byte is read.
    """
    from foreground_fixture import Foreground
    from nested_e_linked import NestedE

    observe_mask = Foreground.observe_mask
    run = NestedE.run
    begin_peripheral = NestedE.begin_peripheral
    emit = packet_phase.emit
    edges, overflows = [], []
    heat, step, service = {}, {}, {}

    def peripheral(clock, vector, *args, **kwargs):
        result = begin_peripheral(clock, vector, *args, **kwargs)
        if vector == 22 and ready < clock.now() < ready + 1280:
            assert not service
            current = clock.peripherals.current
            assert current["vector"] == 22
            service.update(
                seed=clock.peripherals.initial["initialHeaterPwmPhase"],
                phase=clock.c.symget("__vector_22::pwm_count_heater"),
                pcs=[],
            )
            # Record selected PCs even when COMPB is nested in Timer1.
            # For top-level COMPB the last boundary is the foreground
            # return address, verified separately after RETI.
            previous = clock.original_boundary

            def record(pc):
                if clock.peripherals.current is current:
                    service["pcs"].append(pc)
                return previous(pc)

            clock.original_boundary = record
        return result

    def timer(clock, vector, entry, *args, **kwargs):
        if vector != 17 or not ready <= entry < ready + 1280:
            return run(clock, vector, entry, *args, **kwargs)
        assert not step
        c = clock.c
        idle = clock.idle_checks
        step.update(
            entry=entry,
            wait=c.symget("stepperWait", 4),
            age=c.symget("ZMotion::physicalClock_", 4),
            correction=[c.symget("Printer::zMotion", 4, offset) for offset in (12, 16)],
        )
        result = run(clock, vector, entry, *args, **kwargs)
        step.update(
            idle=clock.idle_checks - idle,
            xRise=any(pin == "X" and value for pin, value, _ in c.edges),
        )
        return result

    def boundary(fg, now, enabled):
        prior = fg.mask_start
        observe_mask(fg, now, enabled)
        if ready <= now < ready + 1280:
            t3 = fg.peripherals.t3
            if t3.flags & 1:
                overflows.append(now)
            if (prior is None and fg.mask_start == ready) or (prior == ready and enabled):
                pc = fg.clock.instruction_pc
                edges.append((now, hex(pc), fg.c.img.code[pc][1], t3.counter_at(now)))
                if now == ready and port == "X19":
                    heat.update(
                        channel=fg.c.r[17], duty=fg.c.r[11], requested=list(fg.c.mem[0x7EC:0x7EE])
                    )
                elif now == ready:
                    step_top.append(sum(fg.c.r[12 + i] << (8 * i) for i in range(4)))
                    assert fg.c.symget("Printer::zMotion", 4, 12) == fg.c.symget(
                        "Printer::zMotion", 4, 16
                    )
                context.append(fg)

    def witness(rx):
        fg, same = context
        assert fg is same and fg.clock.rx is rx
        read = rx.reads[-22]["readComplete"]
        spans = [
            (v["vector"], v["start"], v["end"], v["nested"])
            for v in fg.clock.joint_spans
            if v["end"] > ready and v["start"] < rx.reads[-20]["readComplete"]
        ]
        pwm = fg.peripherals.services[22]
        (ordinal,) = [i for i, v in enumerate(pwm, 1) if ready < v["start"] < read]
        assert ordinal % 32 == 0
        print(
            "UART_PATH",
            json.dumps(
                dict(
                    port=port,
                    edges=edges,
                    spans=spans,
                    step=step,
                    previousTop=step_top,
                    pwm=ordinal,
                    **service,
                    clockBefore=pwm[ordinal - 1]["clockBefore"],
                    tov3=overflows,
                    heat=heat,
                    releaseProof=False,
                )
            ),
            flush=True,
        )
        emit(rx)

    context, step_top = [], []
    NestedE.begin_peripheral = peripheral
    NestedE.run = timer
    Foreground.observe_mask = boundary
    packet_phase.emit = witness


def branch(host, now, port):
    packet, ready = PROBES[port]
    begin = ready - 616
    if packet_phase.child is not None or now < begin - 4000:
        return
    rx = host.rx
    assert rx.last_cycle <= now < begin and len(rx.reads) == 22 * packet
    assert not rx.fifo and not rx.shift and not rx.pending_read
    assert host.credit == 127 and host.frame_period == 14080
    assert sha256(b"".join(host.frames)).hexdigest() == WIRE[98]
    if packet == 256:
        append(host, now, begin)
    else:
        assert len(host.scheduled) == 227 and len(host.received) == packet - 1
        assert not host.pending and host.outstanding == 110 and len(rx.events) == 176
    prev = host.scheduled[packet]["wireStart"]
    assert now < prev == rx.next_event and begin >= host.scheduled[packet - 1]["wireStart"] + 14080
    assert all(r["queued"] <= now for r in host.scheduled[packet:])
    assert all(i >= packet * 22 for _, _, i in rx.events)
    print("UART_SPLIT", port, packet, now, prev, begin, host.outstanding, flush=True)
    assert (
        bytes(x["value"] for x in rx.frames[22 * packet : 22 * (packet + 1)]) == host.frames[packet]
    )
    traces = []
    for delay in range(640):
        rd, wr = os.pipe()
        pid = os.fork()
        if not pid:
            os.close(rd)
            packet_phase.case = packet, delay
            packet_phase.child = rx, begin, delay, wr
            change = begin + delay - prev
            for c in host.scheduled[packet:]:
                c["wireStart"] += change
                c["lastFrameComplete"] += change
            host.next_start += change
            for f in rx.frames[packet * 22 :]:
                f["start"] += change
                f["complete"] += change
            rx.events = deque((t + change, k, i) for t, k, i in rx.events)
            assert now < rx.next_event == begin + delay
            if delay == 0:
                trace_first(port, ready)
            return
        os.close(wr)
        _, code = os.waitpid(pid, 0)
        with os.fdopen(rd, "rb") as f:
            assert code == 0, (port, delay, code)
            ticks = json.load(f)
        assert len(ticks) == 22
        traces.append(" ".join(map(str, [delay, *ticks])))
        print("READS", traces[-1], flush=True)
    sweep(traces, packet, begin)
    print("UART_SWEEP", port, 640, "releaseProof=False", flush=True)
    raise packet_phase.Complete


@contextmanager
def observe(port):
    from mesh_host_credit import CreditHost

    previous = CreditHost.observe

    def wire(host, now, tx):
        previous(host, now, tx)
        branch(host, now, port)

    # packet_phase.protect is already outside this hook. The parent
    # alone owns the copied observer files, never a forked simulator.
    with patch.object(CreditHost, "observe", wire):
        yield
        raise AssertionError("missing UART split")
