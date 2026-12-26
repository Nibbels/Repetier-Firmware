"""Directed 98 mm/s RX arrivals. Only change the host's on-wire pause."""

from bisect import bisect_left
import json

# Pause after credit has been consumed, with no intermediate queue drain.
# Tuple of added clocks, expected PWM ordinal, foreground clocks, UDR age.
TARGET = {
    "adc": {"X19": (2405746, 6400, 10, 889), "X44": (1998972, 6496, 52, 884)},
    "mask": {"X19": (267615, 5878, 367, 664), "X44": (1044487, 6263, 210, 507)},
}
FIRST = {"X19": (23723863, 5792), "X44": (24510410, 5984)}
# Linked RF2000-X44 event sites in the pinned irq-cpu.json. Heater
# boundary uses the old phase, key scanning the incremented phase.
EVENT_SITES = {0x1252E: 1, 0x1250E: 2, 0x126F6: 4, 0x1273E: 8}


def event_mask(n, seed):
    phase = (seed + 2 * (n - 1)) % 256
    return (
        int(phase == 0)
        | (2 if n % 125 in (0, 62) else 0)
        | (4 if n % 32 == 0 else 0)
        | (8 if (phase + 2) & 4 else 0)
    )


def install(tools, edit, name, port):
    at, first = FIRST[port]
    dest = tools / "task0032/nested_e_linked.py"
    # Tag the two actual vector instances in the private instrument copy.
    # Collect PCs after interrupt selection, before the instruction executes.
    hook = "            self.instruction_pc=pc"
    edit(
        dest,
        hook,
        hook
        + """
            service = self.peripherals.current if self.peripherals is not None else None
            if service is not None and 'pcs' in service:
                service['pcs'].append(pc)""",
    )
    per = tools / "task0032/peripheral_fixture.py"
    hook = "        if self.power is not None and vector==22:self.power.begin_pwm(self.current)"
    edit(
        per,
        hook,
        hook
        + f"""
        if vector == 22 and len(self.services[22]) + 1 in ({first}, {TARGET[name][port][1]}):
            self.current['pcs'] = []
            self.current['phase'] = self.c.symget('__vector_22::pwm_count_heater')
            assert not (self.t3.flags & 1) and self.t3.counter_at(now) < 65529""",
    )
    # Check the old final CLI, the next entry and the first actual selection.
    # This file is a temporary copy of the pinned observer.
    hook = "                    self.rx_slot(self.now(),pc,17)"
    edit(
        dest,
        hook,
        hook
        + f"""
                    if self.now() == {at-1}:
                        assert pc == 0x12df2
                        assert c.symget('Printer::zMotion',4,12)==c.symget('Printer::zMotion',4,16)
                        assert not (self.peripherals.t3.flags & 1)
                        top = sum(c.r[12+i] << (8*i) for i in range(4))
                        assert 0 < top < 65280 and self.peripherals.t3.counter_at(self.now())<65529
                        print('RX_CLI',self.now(),hex(pc),top,flush=True)
                    if {at} <= self.now() < {at+1280}:
                        assert pc == 0x28520 and not (self.peripherals.t3.flags & 1)
                        print('RX_SELECT',self.now(),hex(pc),flush=True)""",
    )
    hook = "        self.vector=vector;self.entry=entry;self.t1_elapsed=t1_elapsed"
    edit(
        dest,
        hook,
        hook
        + f"""
        if vector==17 and {at} <= entry < {at+1280}:
            assert self.c.symget('stepperWait',4)==0
            print('RX_T1',entry,flush=True)""",
    )
    feed = tools / "task0032-feed-margin.py"
    hook = "            from ack_phase import report"
    edit(
        feed,
        hook,
        f"""            from rx_observer import check
            check(row, slots, joint, {name!r}, {port!r})
"""
        + hook,
    )


def check(row, slots, joint, name, port):
    from low_supply import PORTS

    packet, _, start = PORTS[port]
    stall, target, fg, age = TARGET[name][port]
    first, adc = FIRST[port]
    per = row["actualPeripherals"]
    seed = per["initialState"]["initialHeaterPwmPhase"]
    assert seed == 204
    pwms = per["actualPwmServices"]
    calls, split = joint["timeline"](row["actualForeground"], row["elapsedCycles"])
    reads = row["actualRx"]["byteReads"]
    cmd = row["hostCredit"]["commands"]
    assert per["adcSamplesConsumed"] == len(pwms)
    assert per["adcBatchesPublished"] == len(pwms) // 32
    assert cmd[packet + 1]["wireStart"] == start + stall
    for i, ready, n in ((packet, first, adc), (packet + 1, start + stall + 616, target)):
        prefix = reads[22 * i : 22 * (i + 1)]
        assert [x["complete"] for x in prefix] == [ready + k * 640 for k in range(22)]
        assert reads[22 * i - 1]["readComplete"] < ready
        done = prefix[0]["readComplete"]
        pos = bisect_left(slots, ready)
        assert slots[pos - 1] == ready - 1 and slots[pos] + 33 == done
        pwm = pwms[n - 1]
        assert pwm["phase"] == (seed + 2 * (n - 1)) % 256
        expected = event_mask(n, seed)
        events = [pc for pc in pwm["pcs"] if pc in EVENT_SITES]
        assert sorted(events) == sorted(pc for pc, bit in EVENT_SITES.items() if expected & bit)
        assert expected == (12 if i == packet or name == "adc" else 0)
        assert ready < pwm["start"] < pwm["end"] <= done - 33
        cost = split(ready, done)
        assert cost[22] == pwm["end"] - pwm["start"] and cost[25] == 33
        (mask_end,) = [
            b for a, b in row["actualForeground"]["observedIclearIntervals"] if a == ready
        ]
        owner = 17 if i == packet or (name == "adc" and port == "X19") else 0
        assert split(ready, mask_end) == {owner: mask_end - ready}
        assert mask_end - ready == (212 if owner else fg - 2)
        ages = [x["readComplete"] - x["complete"] for x in prefix]
        assert max(ages) < 1280 and all(not x["status"] for x in prefix)
        if i == packet:
            assert not n % 32 and n % 125 not in (0, 62)
            assert cost == {0: 2 if port == "X19" else 4, 17: 550, 22: 554, 23: 80, 25: 33}
            nested = port == "X19"
            (later,) = [(a, b) for a, b in calls[17] if ready <= a <= done]
            assert later[1] > prefix[2]["readComplete"]
            assert (later[0] < pwm["start"]) == nested
            # One service in foreground, the other at the first new T1 gate.
            a, b = later
            assert split(mask_end, a) == ({0: 2, 23: 80} if nested else {0: 4, 22: 554})
            assert split(a, done - 33) == ({17: 338, 22: 554} if nested else {17: 338, 23: 80})
            assert any(
                q["axis"] == "X" and q["value"] and done < q["cycle"] < b
                for q in row["actualPlanner"]["physicalXYZEdges"]
            )
            # The heated fixture starts at 204. Its ADC publication
            # coincides with fastAction, so plain mask 4 is inapplicable.
            assert split(ready + 640, pwm["end"]) == {22: 373 if nested else 128}
        else:
            assert cost[0] == fg and done - ready == age
            assert (n % 32 == 0) == (name == "adc")
        print(
            "RX_WINDOW",
            json.dumps(
                dict(
                    port=port,
                    case=name,
                    packet=i,
                    ready=ready,
                    pwm=n,
                    seed=seed,
                    phase=pwm["phase"],
                    events=expected,
                    sites=events,
                    pcs=pwm["pcs"],
                    clockBefore=pwm["clockBefore"],
                    cost=cost,
                    masked=mask_end - ready,
                    ages=ages,
                    elapsed=ready + 640 - pwm["start"] if i == packet else None,
                    releaseProof=False,
                )
            ),
            flush=True,
        )
