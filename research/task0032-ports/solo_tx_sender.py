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


def check(folder, credits):
    seen = {}
    for ms in (0, 200, 275, 500):
        d = json.loads((folder/f"stop{ms}.json").read_bytes())
        for t, row in windows(d):
            assert seen.setdefault(t, row) == row
        # The final retirement and M400 restart proof is a separate
        # hypothetical overlap. No trace has a TX inside this last T1.
        retire = d["depths"][-1][0]
        (begin, end), = [(s, e) for _, s, e in d["rows"]["17"] if s < retire < e]
        assert retire-begin == 1201 and d["rows"]["25"][-1][-1] < begin
        assert all(t < begin or t >= end for t, *_ in d["nested"])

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
