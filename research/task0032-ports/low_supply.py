"""Finite RF2000 replays with a late refill. Only the external host changes."""

from bisect import bisect_right
from edge_floor import EXTRA
import json
import shutil
import rx_observer

# Zero-based critical packet, extra poll, earliest successor on the wire.
PORTS = {"X19": (214, 23722926, 23808001), "X44": (222, 24509473, 24608001)}
# Clocks added *after* booking the command against the 127-byte window.
DEPTH = {"four": 4, "three": 3, "two": 2, "one": 1, "zero": 0}
CASES = {
    **{k: {p: (v[0], 0) for p, v in rows.items()} for k, rows in rx_observer.TARGET.items()},
    "four": {"X19": (3265328, 0), "X44": (3349568, 0)},
    "three": {"X19": (3374277, 0), "X44": (3465561, 0)},
    "two": {"X19": (3480965, 0), "X44": (3577884, 0)},
    "one": {"X19": (3614802, 0), "X44": (3711717, 0)},
    "zero": {"X19": (3895312, 1), "X44": (3992478, 1)},
    "relaxed": {"X19": (4400000, 1), "X44": (4400000, 1)},
    "edge": {"X19": (3851811, 0), "X44": (3948977, 0)},
    "late": {"X19": (3852311, 1), "X44": (3949477, 1)},
}


def install(loader, tools, edit, name, port):
    packet, poll, start = PORTS[port]
    probe = {"window": "zero", "guard": "two", "uart": "relaxed"}
    stall, drains = CASES[probe.get(name, name)][port]
    j = packet + 1
    gaps = {j: stall, j+1: 64000, j+2: 128000, j+7: 320000, j+14: 240000}
    # Vary credit returns after the critical packet and its successor
    # have both been scheduled. Keep the 1 ms polling grid and insert an
    # extra poll after 250, 500 or 750 us on successive milliseconds.
    after = start + stall
    host = tools / "task0032/mesh_host_credit.py"
    burst = tools / "task0032-xef-burst.py"
    base = f"min((byte['complete']//16000+1)*16000, {poll}) if byte['complete'] < {poll} else (byte['complete']//16000+1)*16000"
    edit(host, base, "self.poll(byte['complete'])")
    edit(host, "    def _fill(self, now):", f"""    @staticmethod
    def poll(t):
        ms, phase = divmod(t, 16000)
        extra = (1 + ms % 3) * 4000
        if t >= {after} and phase < extra:
            return t + extra - phase
        return min((ms+1)*16000, {poll}) if t < {poll} else (ms+1)*16000

    def _fill(self, now):""")
    edit(host, "                at = choose(self, now, at)",
         f"                at = choose(self, now, at)\n            at += {gaps!r}.get(line-1, 0)")
    edit(burst, f"+(316 if j=={packet} else 0)", f"+(316 if j=={packet} else 0)+{gaps!r}.get(j,0)")
    before = f"a['receivedAt']==min((a['wireComplete']//16000+1)*16000,{poll} if a['wireComplete']<{poll} else 2**64)"
    edit(burst, before, f"a['receivedAt']==receipt(a['wireComplete'], {poll}, {after})")
    edit(burst, "def verify(row):", "from low_supply import receipt\n\ndef verify(row):")
    feed = tools / "task0032-feed-margin.py"
    edit(feed, "            from ack_phase import report", f"""            from low_supply import analyze
            analyze(row, {name!r}, {port!r}, {gaps!r})
            from ack_phase import report""")
    if name in rx_observer.TARGET:
        rx_observer.install(tools, edit, name, port)
    if name == "relaxed" or (name == "uart" and port == "X19"):
        # Reuse the planner witness for a reservation away from writeIndex.
        # The four retired slots become ordinary storage on the next wrap.
        warm = tools / "task0032-planner/warmup_observer.py"
        edit(warm, "if self.reservation is not None and slot in self.warm_slots:",
             "if self.reservation is not None and slot in self.warm_slots[len(self.retired):]:")
        if name == "uart":
            edit(feed, "        with protect(), patch.object(stream,'trial',sample):",
                 f"""        from warmup_observer import observe_warmups
        from uart_sweep import observe
        with protect(), observe_warmups(resume_at={packet+16}), observe({port!r}), patch.object(stream,'trial',sample):""")
            return
        edit(feed, "        with protect(), patch.object(stream,'trial',sample):",
             f"""        from warmup_observer import observe_warmups
        with protect(), observe_warmups(resume_at={packet+16}), patch.object(stream,'trial',sample):""")
    if name == "uart":
        edit(feed, "        with protect(), patch.object(stream,'trial',sample):",
             f"""        from uart_sweep import observe
        with protect(), observe({port!r}), patch.object(stream,'trial',sample):""")
        return
    if name in probe:
        edit(feed, "        with protect(), patch.object(stream,'trial',sample):",
             f"""        from supply_window import observe
        with observe({port!r}, {name!r}), protect(), patch.object(stream,'trial',sample):""")
        return
    if drains:
        # Keep the ordinary no-starvation gate intact. The dedicated
        # depletion controls must reach exactly the named generation.
        env = loader["replay"].__globals__
        for part in ("joint", "debt"):
            filename = f"task0032-single-{part}.py"
            shutil.copyfile(env["D"] / filename, tools / filename)
        env["D"] = tools
        edit(tools / "task0032-single-joint.py", "assert len(drained) == 1",
             f"""assert len(drained) == 2
        assert [x['generation'] for x in planner['retirements'] if x['cycle'] in drained] == [{packet+15}, 270]""")
        flow = tools / "task0032-junction-flow.py"
        edit(flow, "not wire['earlyEmpty']", "wire['earlyEmpty'] == 1")
        edit(flow, "not m['empty_before_tail']", "m['empty_before_tail'] == 1")


def receipt(t, poll, after):
    end = (t//16000 + 1)*16000
    extra = end - (12000, 8000, 4000)[t//16000 % 3]
    return min(d for d in (end, poll, extra if t >= after else 0) if d > t)


def measure(row, name, port, gaps, *, charged_depth=32):
    """Match physical queue transitions, decoded ACKs and first X edges."""
    p = row["actualPlanner"]
    h = row["hostCredit"]
    issued = h["commands"]
    received = h["acknowledgements"]
    events = p["countEvents"]
    times = [r["cycle"] for r in events]
    assert times == sorted(set(times)) and len(issued) == len(received) == 256
    packet, poll, start = PORTS[port]
    j, generation = packet + 1, packet + 16
    stall, drains = CASES[name][port]

    def count(t):
        i = bisect_right(times, t) - 1
        assert i >= 0
        return events[i]["count"]

    extra = set()
    for i, (cmd, reply) in enumerate(zip(issued, received, strict=True)):
        if i:
            ready = max(issued[i-1]["wireStart"] + 14080, cmd["queued"] + 1)
            assert cmd["wireStart"] == ready + gaps.get(i, 0) + (316 if i == packet else 0)
        t, ack = reply["wireComplete"], reply["receivedAt"]
        assert ack == receipt(t, poll, start + stall)
        if i >= j and ack % 16000:
            extra.add(ack)
    assert len(extra) > 1 and gaps[j] == stall
    wire = issued[j]["wireStart"]
    assert count(start) == charged_depth and wire == start + stall
    done = issued[j]["lastFrameComplete"]
    ack = row["actualCommands"]["ackTimeline"][j]
    assert ack["line"] == generation and done < ack["publicationCycle"]
    pub, = [v for v in p["publications"] if v["generation"] == generation]
    prepare, = [v for v in p["completedCalls"] if v["line"] == generation
                and "requestedEStepsHex" in v]
    look, = [v["lookahead"] for v in p["completedCalls"] if v["line"] == generation
             and "lookahead" in v]
    selection = look["selection"]
    assert ack["publicationCycle"] < prepare["start"] < selection["cycle"] < pub["cycle"]
    assert prepare["countAtEntry"] == count(prepare["start"])
    assert selection["value"] == count(selection["cycle"])
    assert pub["countBefore"] == count(pub["cycle"]-1)
    assert pub["countAfter"] == count(pub["cycle"]) == pub["countBefore"] + 1
    assert [r["generation"] for r in p["retirements"] if r["generation"] > 0] == list(range(15, 271))
    assert [r["generation"] for r in p["activations"] if r["generation"] > 0] == list(range(15, 271))
    acts = {r["generation"]: r for r in p["activations"]}
    end = {r["generation"]: r["cycle"] for r in p["retirements"]}
    zeros = [r["cycle"] for r in events if not r["count"]]
    expected = ([end[generation-1]] if drains else []) + [end[270]]
    assert zeros == expected and events[-1]["cycle"] == zeros[-1] and acts[270]["endRate"] == 0
    before, after = acts[generation-1], acts[generation]
    rises = [v for v in p["physicalXYZEdges"] if v["axis"] == "X" and v["value"]]
    assert len(rises) == len(row["armedPrimaryPeriods"]) == 9606
    assert all(v["generation"] == a["generation"] and v["cycle"] >= u["cycle"] + a["period"]
               for u, v, a in zip(rises, rises[1:], row["armedPrimaryPeriods"][1:]))
    inner = [v["cycle"] - u["cycle"] - a["period"]
             for u, v, a in zip(rises, rises[1:], row["armedPrimaryPeriods"][1:])
             if u["generation"] == v["generation"] >= 15]
    assert len(inner) == 8918 and min(inner) >= EXTRA
    stops = [i for i in range(16, 270) if not acts[i]["endRate"]]
    if name not in ("three", "four", *rx_observer.TARGET):
        assert stops[0] == generation-1
    last = max(v["cycle"] for v in rises if v["generation"] == generation-1)
    first = min(v["cycle"] for v in rises if v["generation"] == generation)
    retired = end[generation-1]
    assert last < retired <= after["cycle"] < first and pub["cycle"] < after["cycle"]
    # The adjacent crossings are independently quantized. A shared
    # zero endpoint is exact, a moving join has two distinct fields.
    assert 0 <= before["endRate"] <= before["maximumRate"]
    assert 0 <= after["startRate"] <= after["maximumRate"]
    assert bool(before["endRate"]) == bool(after["startRate"])
    if name not in ("three", "four", *rx_observer.TARGET):
        assert before["endRate"] == after["startRate"] == 0
    assert (not before["endRate"]) == (generation-1 in stops)
    warm = [v for v in events if v["kind"].startswith("warmup-")]
    recycled = []
    if name == "relaxed":
        assert len(warm) == 8
        pubs = [v["cycle"] for v in warm if v["kind"] == "warmup-publish"]
        retires = [v["cycle"] for v in warm if v["kind"] == "warmup-retire"]
        assert len(pubs) == len(retires) == 4 and retired < wire < pubs[0]
        assert pubs[-1] < pub["cycle"] and retires[-1] < after["cycle"]
        for i, t in enumerate(retires):
            slot = (pub["slot"] - 4 + i) % 40
            assert pubs[i] < t and count(t-1) >= 4-i
            recycled += [v["generation"] for v in p["publications"]
                         if v["slot"] == slot and v["cycle"] > t and "repeatOf" not in v]
        assert recycled == (list(range(267,271)) if port == "X19" else [])
    else:
        assert not warm
    if drains:
        assert retired < pub["cycle"] and count(retired) == 0
        if name == "late":
            assert ack["publicationCycle"] < retired
        else:
            assert retired < wire
    else:
        assert pub["cycle"] < retired
    if name in DEPTH:
        target = DEPTH[name]
        assert count(wire) == target and count(wire-2) == target+1
        assert events[times.index(wire-1)]["kind"] == "retire"
    if name == "edge":
        assert ack["publicationCycle"] < pub["cycle"] < retired
    stages = [wire, done, ack["publicationCycle"], prepare["start"], selection["cycle"], pub["cycle"]-1]
    e = row["extrusion"]
    assert e["finalLead"] == e["finalPending"] == 0 and e["signedPhysicalSteps"] == e["nominalSteps"] == 896
    return dict(name=name, port=port, line=generation, clocks=stages[:-1]+[pub["cycle"]],
                depths=[count(t) for t in stages], first=first, last=last, retired=retired,
                empty=(warm[0]["cycle"] if warm else pub["cycle"])-retired if drains else 0,
                maxRate=pub["maximumRate"], polls=len(extra), warm=warm, reused=recycled,
                wireAck=ack["wireComplete"], hostAck=received[j]["receivedAt"],
                innerMin=min(inner), stops=stops, gaps=list(gaps.values()),
                final=expected[-1], releaseProof=False)


def analyze(row, name, port, gaps):
    info = measure(row, name, port, gaps)
    if name in ("three", "four", *rx_observer.TARGET):
        acts = {r["generation"]: r for r in row["actualPlanner"]["activations"]}
        before, after = acts[info["line"]-1], acts[info["line"]]
        info["join"] = [before["endRate"], after["startRate"]]
        info["steps"] = [before["delta"][0], after["delta"][0]]
    print("REFILL", json.dumps(info), flush=True)
