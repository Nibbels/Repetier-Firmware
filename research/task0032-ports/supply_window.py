"""Branch at the last slot or the protected pair. Only unstarted external packets move in time."""

from collections import deque
from contextlib import contextmanager
import json
import os
import traceback
from unittest.mock import patch

from low_supply import PORTS, CASES, receipt
import packet_phase

# Ahead of the no-refill retirement in CPU clocks.
GRID = tuple(range(0, 96001, 500))
child = None


def schedule(host, now, port, name):
    global child
    packet, poll, start = PORTS[port]
    j = packet + 1
    guard = name == "guard"
    boundary = start + CASES["two" if guard else "zero"][port][0] - 1
    if child is not None or now < boundary - (120000 if guard else 100000):
        return
    grid = GRID
    if guard:
        third = start + CASES["three"][port][0]
        grid = (-1, *grid, boundary-third)
    rx = host.rx
    assert now < boundary - max(grid) and rx.last_cycle <= now
    assert len(host.scheduled) == j + 5 and len(host.received) == j
    assert not host.pending and host.outstanding == 110 and host.credit == 127
    assert len(rx.reads) == j*22 and len(rx.frames) == (j+5)*22
    assert not rx.fifo and not rx.shift and not rx.pending_read
    assert rx.next_event == boundary + 1 == host.scheduled[j]["wireStart"]
    assert len(rx.events) == 2*110 and all(i >= 22*j for _, _, i in rx.events)
    print("SPLIT", port, now, boundary, flush=True)
    records = []
    for ahead in grid:
        rd, wr = os.pipe()
        pid = os.fork()
        if not pid:
            os.close(rd)
            child = host, j, ahead, wr, guard
            offset = 1 + ahead
            for c in host.scheduled[j:]:
                c["wireStart"] -= offset
                c["lastFrameComplete"] -= offset
                assert c["queued"] < now < c["wireStart"]
            host.next_start -= offset
            for f in rx.frames[j*22:]:
                f["start"] -= offset
                f["complete"] -= offset
            rx.events = deque((t-offset, k, i) for t, k, i in rx.events)
            assert rx.next_event == boundary - ahead
            host.poll = lambda t: receipt(t, poll, boundary-ahead)
            return
        os.close(wr)
        _, code = os.waitpid(pid, 0)
        with os.fdopen(rd, "rb") as f:
            assert code == 0, (port, ahead, code)
            result = json.load(f)
        assert result[0] == ahead
        records.append(result)
        print("SLICE", *result, flush=True)
    if guard:
        assert len(records) == 195
        print("GUARD", port, len(records), "releaseProof=False", flush=True)
        raise packet_phase.Complete
    filled = [a for a, ack, t, depth, empty, slack in records if depth]
    empty = [a for a, ack, t, depth, empty, slack in records if not depth]
    assert min(empty) == 0 and max(filled) == max(GRID)
    print("WINDOW", port, len(records), min(filled), max(empty), "releaseProof=False", flush=True)
    raise packet_phase.Complete


def finish(planner):
    host, j, ahead, output, guard = child
    c = host.scheduled[j]
    pub = planner.publications[-1]
    line = j + 15
    assert pub["generation"] == line == planner.logical_commits[-1]["line"]
    ack, = [v["cycle"] for v in planner.fg.commands.published if v["line"] == line]
    assert c["lastFrameComplete"] < ack < pub["cycle"]
    rx = host.rx
    assert not rx.dropped and not rx.max_shift_hold
    reads = rx.reads[j*22:(j+1)*22]
    assert len(reads) == 22
    for i, r in enumerate(reads, 22*j):
        assert r["id"] == i and r["value"] == rx.frames[i]["value"] and not r["status"]
        assert r["complete"] == c["wireStart"] + (i-j*22)*640 + 616
    slack = min(r["complete"]+1280-r["readComplete"] for r in reads)
    assert slack > 0
    empty = [e["cycle"] for e in planner.count_events if e["count"] == 0]
    depth = pub["countBefore"]
    if guard:
        assert not empty and depth in (2, 3)
        info, = [v["lookahead"] for v in planner.calls if v["line"] == line and "lookahead" in v]
        first, second = info["selection"], info["commit"]
        assert ack < first["cycle"] < pub["cycle"]
        assert first["value"] in (2, 3)
        assert bool(second) == (first["value"] == 3)
        if second:
            assert first["cycle"] < second["cycle"] < pub["cycle"]
            assert first["value"] >= second["value"] >= depth
        assert bool(pub["startRate"]) == info["outcome"]["admitted"]
        row = [ahead, ack, pub["cycle"], depth, pub["startRate"], slack,
               first["cycle"], first["value"], second["cycle"] if second else 0,
               second["value"] if second else 0]
    else:
        assert (depth, len(empty)) in ((1, 0), (0, 1))
        if empty:
            r = planner.retirements[-1]
            assert r["cycle"] == empty[0] < pub["cycle"] and r["generation"] == line - 1
        row = [ahead, ack, pub["cycle"], depth, sum(empty), slack]
    payload = json.dumps(row).encode()
    assert len(payload) < 512 and os.write(output, payload) == len(payload)
    os._exit(0)


@contextmanager
def observe(port, name):
    from g1_queue_witness import ManifestPlannerForeground as Planner
    from mesh_host_credit import CreditHost
    original = CreditHost.observe
    returned = Planner.returned

    def wire(host, now, tx):
        original(host, now, tx)
        schedule(host, now, port, name)

    def commit(planner, row):
        returned(planner, row)
        if child is not None and len(planner.logical_commits) == child[1]+1:
            finish(planner)

    with patch.object(Planner, "returned", commit), patch.object(CreditHost, "observe", wire):
        try:
            yield
            raise AssertionError("missing window")
        except BaseException:
            if child is None:
                raise
            traceback.print_exc()
            os._exit(1)
