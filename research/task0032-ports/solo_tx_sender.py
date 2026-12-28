"""X44 #2995, all nested TX starts with the same prior wire history.

Called by solo_tx_matched. Compare the recorded five-packet policy with
instant host response and a sixth packet. Not a resimulation of a changed
stream. Keep the two ASCII sends and the initial binary start fixed.
"""
from bisect import bisect_left
from collections import Counter
import json

import solo_tx_credit as wire


def windows(d):
    # Rebuild the end of the last stop bit of each ACK, independently
    # of the transmit timestamps used by the sender during simulation.
    ack = wire.credits(d)
    assert len(ack) == 259 and ack == sorted(ack)
    ends = [t for t, *_ in d["reads"]]
    cost = {s: e-s for _, s, e in d["rows"]["26"]}
    assert len(ends) == 5734 and len(d["rows"]["25"]) == len(ends)
    binary = d["packets"][0][1]
    assert binary == d["states"][4]["at"]+10000
    for t, pc, *_ in d["nested"]:
        i = bisect_left(ends, t)
        assert not i or d["rows"]["25"][i-1][-1] < t
        assert i == len(ends) or t < ends[i]
        assert cost[t] in (61, 74)
        if i < 68:
            # The fixed preamble has exactly one such overlap.
            assert (ends[i] <= t+84) == (i == 56 and ends[i]-t == 53)
            yield t, (i, pc, "ascii", None)
            continue
        if i == len(ends):
            yield t, (i, pc, "finished", None)
            continue
        packet, pos = wire.POSITIONS[i-68]
        spacing = ends[i-1]+640
        first = max(t+1, spacing)

        def entry(cap, reaction):
            # An ACK not yet completed cannot make the byte arrive
            # during the next 84 ticks even with immediate response.
            if packet < cap:
                grant = binary+(i-67)*640
            else:
                grant = ack[packet-cap]+reaction+(pos+1)*640
            earliest = max(first, grant)-t
            return earliest, max(0, cost[t]+1-earliest), max(0, 85-earliest)

        normal = entry(5, 640)
        instant = entry(5, 0)
        extra = entry(6, 640)
        assert normal[1:] == instant[1:]
        if i == 68:
            assert t+84 < binary
            kind = "before"
        elif first > t+84:
            kind = "spacing"
        elif not instant[2]:
            waiting = packet-bisect_left(ack, t)
            if waiting == 5:
                kind = "end" if i >= 5700 else "full"
            else:
                # The N240 ACK already ended. Only nine clocks have
                # elapsed, so N245 cannot arrive inside this TX.
                assert (t, i, packet, pos, waiting, t-ack[packet-5]) == (
                    147034281, 5128, 230, 0, 4, 9)
                assert instant == (631, 0, 0)
                kind = "recent"
            assert extra[1] > 0
        else:
            assert instant[1] > 0 and 68 < i < 5700
            kind = "window"
        yield t, (i, pc, kind, (instant, extra))


def services(d):
    """Observe only a finite lookahead. Histories that agree now can
    diverge later, in particular across the voluntary transmission pause.
    """
    a = d["rows"]["21"]
    choices = [s for _, s, _ in a]
    assert choices == sorted(choices)
    for t, pc, o, b, due in d["nested"]:
        j = bisect_left(choices, t)
        age = t-choices[j-1] if j else None
        delay = choices[j]-t if j < len(a) else None
        if due is not None:
            # At TX there is no older waiting A. An already enabled
            # target eventually wins without a change of this due time.
            assert j and j < len(a) and t < due == a[j][0] <= choices[j]
            assert 0 < due-t <= 16384 and (o-due) % 64 == 0
            assert age+delay >= 2470
            if age <= 1345:
                assert delay >= 1125
        observed = delay if delay is not None and delay < 2531 else None
        yield t, (age, None if due is None else due-t, observed)


def compare(seen, credits):
    # The sample includes restarts. An initially clear enable bit
    # cannot prove a late first A in arbitrary moving code.
    groups = Counter((due is not None, delay is not None,
                      delay is not None and delay < 1125) for age, due, delay in seen.values())
    assert groups == {(False, False, False): 999, (False, True, False): 13, (False, True, True): 33,
                      (True, False, False): 1, (True, True, False): 55, (True, True, True): 27}
    enabled = [(age, due, delay) for age, due, delay in seen.values() if due is not None]
    assert len(enabled) == 83 and sum(age <= 1345 for age, _, _ in enabled) == 55
    assert min(delay for _, _, delay in enabled if delay is not None) == 62
    assert min(delay for _, due, delay in seen.values() if due is None and delay is not None) == 337
    assert all(seen[t][1] == row[4] for t, row in credits.items())
    actual = {t: seen[t][1:] for t in credits if seen[t][2] is not None}
    assert actual == {143820661: (75, 75), 143821188: (2108, 2109)}
    assert all(seen[t][1] is None for t in credits if t not in actual)
    print("TX_SENDER_A", len(seen), len(enabled), actual, "releaseProof=False", flush=True)


def controls(d):
    """Damage one field at a time in the 200 ms trace. The ACK and
    timer timestamps must be checked against independent observations.
    """
    assert d["ms"] == 200
    ack = d["acknowledgements"][0]
    state = d["states"][4]
    rx = d["rows"]["25"][4973]
    assert rx[-1] < 143725132
    rejected = wire.audit.reject(lambda: list(windows(d)),
                                 (ack, 1, ack[1]+1), (state, "at", state["at"]+1),
                                 (rx, -1, 143725132))
    visit, = [v for v in d["nested"] if v[0] == 143820661]
    compare, = [r for r in d["rows"]["21"] if r[0] == 143820661+75]
    rejected += wire.audit.reject(lambda: list(services(d)),
                                  (visit, 2, visit[2]+1), (visit, 4, visit[4]+1),
                                  (compare, 0, compare[0]+1))
    assert rejected == 6
    print("TX_SENDER_REJECTED", rejected, flush=True)


def check(folder, credits):
    seen, timing = {}, {}
    for ms in (0, 200, 275, 500):
        d = json.loads((folder/f"stop{ms}.json").read_bytes())
        if ms == 200:
            controls(d)
        for t, row in windows(d):
            assert seen.setdefault(t, row) == row
        for t, row in services(d):
            assert timing.setdefault(t, row) == row
        # The final retirement and M400 restart proof is a separate
        # hypothetical overlap. No trace has a TX inside this last T1.
        retire = d["depths"][-1][0]
        (begin, end), = [(s, e) for _, s, e in d["rows"]["17"] if s < retire < e]
        assert retire-begin == 1201 and d["rows"]["25"][-1][-1] < begin
        assert all(t < begin or t >= end for t, *_ in d["nested"])

    assert timing.keys() == seen.keys()
    compare(timing, credits)
    counts = Counter(k for i, pc, k, row in seen.values())
    assert len(seen) == 1128 and counts == {
        "ascii": 16, "before": 21, "spacing": 9, "full": 975, "recent": 1, "end": 29,
        "window": 14, "finished": 63}
    agree = {t: (pc, i, r[0][1]) for t, (i, pc, k, r) in seen.items() if k == "window"}
    assert agree == {t: (v[0], v[-2], v[-1]) for t, v in credits.items()}
    active = [r for i, pc, k, r in seen.values() if r]
    assert min(a[0]-84 for a, _ in active if not a[2]) == 199
    for n, totals in enumerate(((14, 1008, 1174), (1019, 73467, 85594))):
        assert (sum(r[n][1] > 0 for r in active), sum(r[n][1] for r in active),
                sum(r[n][2] for r in active)) == totals
    print("TX_SENDER", counts, "releaseProof=False", flush=True)
