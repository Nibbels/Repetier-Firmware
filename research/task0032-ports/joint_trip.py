"""One N169 control and one synthetic DOR on the automatic Solo link.

No physical loss is assumed. The host transmits exactly the same bytes
at the same times. The fourth byte carries simulated status bit 3 in
the second trial. End at return to serviceTransportFailure, before any
restart or further command processing. No hardware connection.
"""

import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

import joint_auto
import joint_extra
import joint_terminal
import joint_z
import packet_phase as pp
from joint_terminal import stopped
from timer3_prefix import CANDIDATE, IMAGES


# resetClock, mask store, hotend, bed, discard, stop, return
SITES = (0x1D380, 0x8A22, 0x8A4E, 0x8A52, 0x2C61E, 0x2CA22, 0x21C4C)


def adapt(tools, edit):
    def on_candidate(path, old, new):
        # The linked clock reset moved. Only the exact masked register
        # write at this instruction is admitted on the terminal path.
        if "0x1ec6e" in new:
            assert new.count("0x1ec6e") == 1
            new = new.replace("0x1ec6e", hex(SITES[0]))
        else:
            # Keep the ledger identity and physical count. The lead at
            # cancellation is verified independently at the latch.
            reference = "assert issued == physical_e == 425 and nominal_e == 410"
            assert new.count(reference) == 1
            new = new.replace(reference, "assert issued == physical_e and nominal_e > 0")
        edit(path, old, new)

    joint_terminal.adapt(tools, on_candidate)


def configure(host, begin, mode, done):
    from foreground_fixture import Foreground
    from nested_e_linked import NestedE
    from usart_rx import UsartRx

    assert mode in ("control", "dor")
    _, mask, hot, bed, clear, stop, ret = SITES
    fault = mode == "dor"
    rx = host.rx
    event = UsartRx.event
    original = Foreground.boundary
    native = NestedE.run
    trace = []
    masks = []
    clears = []
    pins = []
    pulses = []
    vectors = []

    # Set only the modeled UART status, once, at frame completion.
    # Preserve the data, host credit, FIFO sequence and all interrupt rules.
    def flagged(self, cycle, kind, i):
        if self is rx and kind == "complete" and i == 3391:
            assert cycle == begin + 616 + 3 * 640 and not self.dor
            if fault:
                self.dor = True
        event(self, cycle, kind, i)

    UsartRx.event = flagged

    def timer(clock, vector, entry, *args, **kw):
        end = native(clock, vector, entry, *args, **kw)
        for service in clock.records:
            if service["rise"] is not None:
                pulses.append((service["rise"], service["fall"], -service["stores"][0][1]))
        if trace:
            assert vector != 21
            if vector == 17:
                assert not clock.c.edges
            vectors.append([vector, entry, end])
        return end

    NestedE.run = timer

    def validate():
        rows = rx.reads[3388:]
        assert not rx.dropped and not rx.max_shift_hold and rx.peripheral_first
        assert len(rows) == 22
        for j, r in enumerate(rows):
            assert r["id"] == 3388 + j and r["value"] == rx.frames[3388 + j]["value"]
            assert r["complete"] == begin + 616 + 640 * j and r["status"] == (
                8 if fault and j == 3 else 0
            )
            assert 33 <= r["readComplete"] - r["complete"] < 1280
        return rows[3]["readComplete"]

    def admit(fg):
        c, clock, per = fg.c, fg.clock, fg.peripherals
        power = per.power
        assert fault and c.img.addr("Printer::printJob") + 5 == 0xAA2
        assert c.mem[0xAA2] == 3 and c.symget("UsbSerial::lossFlags_") == 8
        assert c.mem[0x28] & 32 and c.mem[0x31] & 16
        assert power.duty == 0x7EC and c.get(power.duty, 2) == 255 and c.mem[0x71] == 2
        assert fg.planner.count == c.mem[0x168F] == 33 and c.mem[0x6CC]
        assert c.mem[0x25] & 16 and not c.mem[0x2E] & 4
        assert c.get(0x2C8, 4) == 1128792064 and not c.get(0x362, 4)
        assert c.mem[0x6E] == 5 and not c.get(0xA35, 2) and c.get(0xA37, 2) == 15
        per.closed_lead = c.get(0xA37, 2)
        per.terminal_witness = True

        def revoke(value, now, pc):
            assert clock.vector is None and not c.flag(7) and per.foreground_active
            assert pc == mask and value == 0 and c.mem[0x71] == (0 if masks else 2)
            masks.append(now)
            c.mem[0x71] = value
            power.check_live()

        power.mask_write = revoke
        prev = fg.planner.store
        # Observe discardQueuedMoves stores after the CPU has committed them.
        # The normal observer expects single retirement by Timer1.
        expected = [
            (clear, 0x168F, 0),
            (clear + 8, 0x168D, c.mem[0x168E]),
            (clear + 12, 0x168C, 0),
            (clear + 16, 0x168B, 0),
        ]

        def terminal_store(addr, value):
            if 0x168B <= addr <= 0x168F:
                assert not c.flag(7) and clock.vector is None
                assert (clock.instruction_pc, addr, value) == expected[len(clears)] and c.mem[
                    addr
                ] == value
                clears.append(clock.now())
                return
            return prev(addr, value)

        fg.planner.store = terminal_store

    # stopForForegroundFault and its caller on the pinned three-opening link.
    path = tuple(
        stop + offset
        for offset in (0, 0x26, 0x2A, 0x2E, 0x32, 0x36, 0x3A, 0x3C, 0x40, 0x44, 0x64)
    ) + (ret,)

    def boundary(fg, pc):
        c = fg.c
        now = fg.clock.now()
        assert now < 17500000, (now, pc, rx.reads[-1], len(trace))
        if not fault and now >= 17360000:
            assert validate() == 17282639
            assert not trace and not c.mem[0xAA2] and not c.symget("UsbSerial::lossFlags_")
            assert c.mem[0x168F] and c.mem[0x6CC]
            return done({"control": now})
        if pc in path and (pc != path[-1] or trace):
            assert fault and pc == path[len(trace)], (hex(pc), now, trace)
            trace.append([pc, now])
            if pc == path[0]:
                assert c.r[24] == 0 and c.mem[0xAA2] == 0 and c.return_stack[-1] == path[-1]
            if pc == path[2]:
                admit(fg)
            if pc == path[6]:
                assert len(clears) == 4 and len(masks) == len(pins) == 2
                stopped(c)
            if pc == path[-1]:
                assert c.flag(7) and len(trace) == len(path)
                stopped(c)
                assert [v for v, t in pins] == [hot, bed] * 2 and len(masks) == 4
                for base in (0x2BE, 0x358):
                    assert not c.get(base + 10, 4) and not c.get(base + 18, 4)
                    assert not c.mem[base + 45] and not c.mem[base + 54] & 6
                assert not c.mem[0x907] and not c.get(0x44C, 2)
                assert c.mem[0x28] & 32 and c.mem[0x31] & 16
                dor = validate()
                edges = [e for e in fg.planner.physical_edges if e["cycle"] >= dor]
                assert all(e["cycle"] < trace[0][1] for e in edges)
                assert len(edges) == 50
                for a, count in zip("XYZ", (23, 0, 2)):
                    assert [e["value"] for e in edges if e["axis"] == a] == [1, 0] * count
                assert len(pulses) == 2
                assert all(
                    dor < rise < fall < trace[0][1] and sign == 1 for rise, fall, sign in pulses
                )
                return done(
                    {
                        "dor": dor,
                        "terminal": trace[2][1],
                        "hotend": pins[0][1],
                        "bed": pins[1][1],
                        "discard": trace[6][1],
                        "returned": now,
                        "vectors": vectors,
                        "pulses": pulses,
                        "steps": [sum(e["value"] for e in edges if e["axis"] == a) for a in "XYZ"],
                    }
                )
        if 2 <= len(trace) <= 7:
            assert not c.flag(7) and fg.clock.vector is None
        if pc in (hot, bed):
            assert not c.flag(7) and not c.mem[0x25] & 16 and not c.mem[0x2E] & 4
            assert c.img.code[pc - 2][:3] == (
                2,
                "cbi",
                ("0x05", "4") if pc == hot else ("0x0e", "2"),
            )
            pins.append((pc, now))
        return original(fg, pc)

    Foreground.boundary = boundary


def choose(host, now, begin):
    assert pp.case == (154, None) and pp.child is None
    assert (now, begin) == (17280001, 17280002) and host.outstanding == 110
    assert host.credit == 127 and host.frame_period == 14080
    assert len(host.scheduled) == 154 and len(host.rx.frames) == 3388
    assert begin >= host.scheduled[-1]["wireStart"] + 14080
    ack = host.received[149]
    assert (ack["wireComplete"], ack["receivedAt"]) == (17264000, 17280000)
    for mode in ("control", "dor"):
        rd, wr = os.pipe()
        pid = os.fork()
        if not pid:
            os.close(rd)
            pp.child = None, begin, 0, wr

            def done(data, wr=wr):
                payload = json.dumps(data).encode()
                assert len(payload) < 4096 and os.write(wr, payload) == len(payload)
                os._exit(0)

            configure(host, begin, mode, done)
            return begin
        os.close(wr)
        _, code = os.waitpid(pid, 0)
        with os.fdopen(rd, "rb") as f:
            assert code == 0, (mode, code)
            result = json.load(f)
        verify(mode, result)
        print("SYNTHETIC STATUS", mode, json.dumps(result), flush=True)
    raise pp.Complete


def verify(mode, result):
    if mode == "control":
        assert result == {"control": 17361150}
        return
    assert mode == "dor"
    assert result == {
        "dor": 17282639,
        "terminal": 17353097,
        "hotend": 17353341,
        "bed": 17353453,
        "discard": 17353730,
        "returned": 17354799,
        "vectors": [[17, 17354024, 17354173]],
        "pulses": [[17308793, 17308824, 1], [17339252, 17339283, 1]],
        "steps": [23, 0, 2],
    }


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 6:
        raise SystemExit("Supply firmware, observer, archive, SHA-256, three-opening build root")
    assert IMAGES[sys.argv[4]] is CANDIDATE
    joint_auto.local_root = Path(sys.argv.pop()).resolve()
    sys.modules["joint_trip"] = sys.modules[__name__]
    with (
        patch.object(joint_extra, "replace_inputs", joint_auto.replace_inputs),
        patch.object(pp, "choose", choose),
    ):
        joint_z.run(19, 0, 14528, sweep="local-stop")
