"""Follow the #2992 DOR witness through the terminal transport stop.

The two adjacent no-loss controls keep the regular planner and power
observers. The abort ledger applies only after the actual fault latch.
Nothing here resets the board, replays a command or grants a restart.
"""

import json
import os

import packet_phase as pp


def adapt(tools, edit):
    # The existing startup and stream checker excludes foreground TIMSK0
    # stores. Admit only the masked resetClock instruction on the fault path.
    old = "            assert addr in allowed, ('foreground changed another MMIO owner',hex(addr))"
    edit(
        tools / "task0032/peripheral_fixture.py",
        old,
        """            if addr==0x6e and pc==0x1ec6e:
                assert self.terminal_witness and not self.c.flag(7) and self.current is None
                assert value==5==(self.c.mem[addr]&0xfd)
                assert self.c.img.code[pc][:3]==(4,'sts',('0x006E','r18'))
                allowed.add(addr)
"""
        + old,
    )
    # Inhibit cancels the software lead, not the physical steps already sent.
    # The pending and physical ledgers still have to balance exactly.
    old = "    exec(compile(trial,stream.__file__,'exec'),vars(stream),owner)"
    edit(
        tools / "task0032-feed-margin.py",
        old,
        """    key = "        assert issued==nominal_e+extra_e+lead"
    assert trial.count(key)==1
    trial=trial.replace(key, '''        if getattr(per, "terminal_witness", False):
            assert c.mem[0xaa2]==3 and c.symget("UsbSerial::lossFlags_")==8
            assert issued == physical_e == 425 and nominal_e == 410
            assert pending == extra_e == lead == 0 and per.closed_lead == 15
            assert issued == nominal_e + extra_e + lead + per.closed_lead
        else:
            assert issued==nominal_e+extra_e+lead''')
"""
        + old,
    )


def stopped(c):
    assert c.mem[0xAA2] == 3 and c.symget("UsbSerial::lossFlags_") == 8
    assert not c.mem[0x25] & 16 and not c.mem[0x2E] & 4
    assert c.mem[0x24] & 16 and c.mem[0x2D] & 4
    assert not c.get(0x7EC, 2) and not c.mem[0x4FE] and not c.mem[0x71]
    assert not c.get(0x88C, 2) & 0x5858
    assert not c.mem[0x6CC] and not c.mem[0x713]
    assert c.mem[0xA45] & 0x12 == 0x12 and c.mem[0x6E] == 5
    assert not c.get(0xA35, 4) and not c.mem[0xA43]
    assert not c.get(0x168B, 2) and not c.mem[0x168F] and c.mem[0x168D] == c.mem[0x168E]
    assert not any(c.mem[0x852:0x857]) and not c.get(0x4FF, 4)
    assert not c.get(0xA6A, 2) and not c.get(0xA9B, 2)


def observe(host, begin, delay, done):
    from foreground_fixture import Foreground
    from nested_e_linked import NestedE

    original = Foreground.boundary
    native = NestedE.run
    fault = 283 <= delay <= 318
    trace = []
    masks = []
    clears = []
    vectors = []
    pulses = []
    pins = []
    rx = host.rx
    first = begin + delay + 616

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

    def validate_rx():
        rows = rx.reads[3388:]
        assert rx.peripheral_first
        assert [r["id"] - 3388 for r in rows] == [i for i in range(22) if not fault or i != 2]
        assert rx.dropped == ([(first + 1304, 3390)] if fault else [])
        for r in rows:
            i = r["id"]
            assert r["value"] == rx.frames[i]["value"] and r["complete"] == first + 640 * (i - 3388)
            assert r["status"] == (8 if fault and i == 3391 else 0)
        if fault:
            assert rows[2]["readComplete"] == 17282953

    def travel(fg):
        # The hardware drops byte 2 before the firmware can see DOR on byte 3.
        # Count actual step pulses from loss through the return, not planner deltas.
        lost = rx.dropped[0][0]
        edges = [e for e in fg.planner.physical_edges if e["cycle"] >= lost]
        assert len(edges) == 48, edges
        for axis, count in zip("XYZ", (23, 0, 1)):
            assert [e["value"] for e in edges if e["axis"] == axis] == [1, 0] * count, edges
        assert edges[0]["axis"] == "X" and edges[1]["axis"] == "X"
        assert edges[0]["cycle"] == 17282620 and edges[1]["cycle"] < 17282953 < edges[2]["cycle"]
        assert edges[-1]["cycle"] < trace[0][1]
        assert len(pulses) == 2
        assert all(lost < rise < fall < trace[0][1] and sign == 1 for rise, fall, sign in pulses)
        return [sum(e["value"] for e in edges if e["axis"] == axis) for axis in "XYZ"] + [
            len(pulses)
        ]

    def admit(fg):
        c = fg.c
        clock = fg.clock
        per = fg.peripherals
        power = per.power
        validate_rx()
        assert c.img.addr("Printer::printJob") + 5 == 0xAA2
        assert c.mem[0xAA2] == 3 and c.symget("UsbSerial::lossFlags_") == 8 and fault
        assert c.mem[0x25] & 16 and not c.mem[0x2E] & 4
        assert c.mem[0x28] & 32 and c.mem[0x31] & 16
        assert power.duty == 0x7EC and c.get(power.duty, 2) == 255 and c.mem[0x71] == 2
        assert c.get(0x2C8, 4) == 1128792064 and not c.get(0x362, 4)
        assert fg.planner.count == c.mem[0x168F] == 32 and c.mem[0x6CC]
        assert c.mem[0x6E] == 5 and not c.get(0xA35, 2) and c.get(0xA37, 2) == 15
        per.closed_lead = c.get(0xA37, 2)
        per.terminal_witness = True

        def revoke(value, now, pc):
            assert clock.vector is None and not c.flag(7) and per.foreground_active
            assert pc == 0x28768 and value == 0 and c.mem[0x71] == (0 if masks else 2)
            masks.append(now)
            c.mem[0x71] = value
            power.check_live()

        power.mask_write = revoke

        # The normal planner checks one-at-a-time retirement by Timer1.
        # This is discardQueuedMoves, with the original memory stores already
        # executed. Verify each expected address, value and issuing instruction.
        prev = fg.planner.store
        expected = [
            (0x2E0B6, 0x168F, 0),
            (0x2E0BE, 0x168D, c.mem[0x168E]),
            (0x2E0C2, 0x168C, 0),
            (0x2E0C6, 0x168B, 0),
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

    path = (
        0x2E4BA,
        0x2E4E0,
        0x2E4E4,
        0x2E4E8,
        0x2E4EC,
        0x2E4F0,
        0x2E4F4,
        0x2E4F6,
        0x2E4FA,
        0x2E4FE,
        0x2E51E,
        0x21C4C,
    )

    def boundary(fg, pc):
        c = fg.c
        now = fg.clock.now()
        assert now < 17370000
        if not fault and now >= 17360000:
            validate_rx()
            assert not trace and not c.mem[0xAA2] and not c.symget("UsbSerial::lossFlags_")
            assert c.mem[0x168F] and c.mem[0x6CC]
            return done(dict(control=now))
        # The healthy path branches straight to 0x21c4c without a call.
        if pc in path and (pc != 0x21C4C or trace):
            assert fault and pc == path[len(trace)], (hex(pc), now, c.mem[0xAA2], rx.dropped)
            trace.append([pc, now])
            if pc == 0x2E4BA:
                assert c.r[24] == 0 and c.mem[0xAA2] == 0 and c.return_stack[-1] == 0x21C4C
            if pc == 0x2E4E4:
                admit(fg)
            if pc == 0x2E4F4:
                assert len(clears) == 4 and len(masks) == len(pins) == 2
                stopped(c)
            if pc == 0x21C4C:
                assert c.flag(7) and len(trace) == len(path)
                stopped(c)
                assert [v for v, t in pins] == [0x28794, 0x28798] * 2 and len(masks) == 4
                for base in (0x2BE, 0x358):
                    assert not c.get(base + 10, 4) and not c.get(base + 18, 4)
                    assert not c.mem[base + 45] and not c.mem[base + 54] & 6
                assert not c.mem[0x907] and not c.get(0x44C, 2)
                assert c.mem[0x28] & 32 and c.mem[0x31] & 16
                return done(
                    dict(
                        lost=rx.dropped[0][0],
                        dor=rx.reads[3390]["readComplete"],
                        terminal=trace[2][1],
                        hotend=pins[0][1],
                        bed=pins[1][1],
                        discard=trace[6][1],
                        returned=now,
                        vectors=vectors,
                        steps=travel(fg),
                    )
                )
        if 2 <= len(trace) <= 7:
            assert not c.flag(7) and fg.clock.vector is None
        if pc in (0x28794, 0x28798):
            assert not c.flag(7) and not c.mem[0x25] & 16 and not c.mem[0x2E] & 4
            assert c.img.code[pc - 2][:3] == (
                2,
                "cbi",
                ("0x05", "4") if pc == 0x28794 else ("0x0e", "2"),
            )
            pins.append((pc, now))
        return original(fg, pc)

    Foreground.boundary = boundary


def choose(host, now, begin):
    assert pp.case == (154, None) and pp.child is None
    assert now == 17280000 and begin == 17280001 and len(host.rx.frames) == 3388
    assert len(host.scheduled) == 154 and host.credit == 127 and host.frame_period == 14080
    assert host.outstanding == 110 and begin >= host.scheduled[-1]["wireStart"] + 14080
    assert (
        host.received[149]["wireComplete"] == 17264832 and host.received[149]["receivedAt"] == now
    )
    results = {}
    for delay in range(282, 320):
        rd, wr = os.pipe()
        pid = os.fork()
        if not pid:
            os.close(rd)
            # protect() must catch errors but not stop at the last UDR read.
            pp.child = None, begin, delay, wr

            def done(row):
                raw = json.dumps(row).encode()
                assert len(raw) < 4096 and os.write(wr, raw) == len(raw)
                os._exit(0)

            observe(host, begin, delay, done)
            return begin + delay
        os.close(wr)
        _, code = os.waitpid(pid, 0)
        with os.fdopen(rd, "rb") as f:
            assert code == 0, (delay, code)
            results[delay] = json.load(f)
        print("TERMINAL", delay, json.dumps(results[delay]), flush=True)
    check(results)
    raise pp.Complete


def install():
    pp.choose = choose


def check(results):
    assert set(results) == set(range(282, 320))
    assert results[282] == results[319] == dict(control=17361098)
    for delay in range(283, 319):
        r = results[delay]
        t = 17352595 if delay < 290 else 17352986
        idle = 17353962 if delay < 290 else 17353948
        assert r == dict(
            steps=[23, 0, 1, 2],
            lost=17282204 + delay - 283,
            dor=17282953,
            terminal=t,
            hotend=t + 244,
            bed=t + 356,
            discard=t + 633,
            returned=t + 1702,
            vectors=[[17, idle, idle + 149]],
        )
    for event in ("terminal", "hotend", "bed", "discard", "returned"):
        maximum = max((r[event] - r["lost"], d) for d, r in results.items() if "lost" in r)
        print("Loss to", event, maximum, "releaseProof=False")
