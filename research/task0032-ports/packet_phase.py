"""Branch the real credited host before the selected packet enters the wire.

A sweep shares only the prefix. Each child runs the AVR, interrupts, FIFO
and host anew through the last UDR read of the affected packet. A full
replay can independently extend any one delay to the final queue drain.
"""

import json
import os
import traceback
from contextlib import contextmanager

case = None
child = None


class Complete(Exception):
    """End of a finite phase sweep in the parent, never a full trial."""


def install(tools, edit, packet, delay, stall=0):
    global case
    assert case is None and 5 <= packet < 256 and (delay is None or 0 <= delay < 640)
    assert not stall or (packet < 255 and delay is not None and stall > 0)
    case = packet, delay
    host = tools / "task0032/mesh_host_credit.py"
    select = f"""            at=max(self.next_start,now+1)
            if line == {packet + 1}:
                from packet_phase import choose
                at = choose(self, now, at)"""
    # Recheck the earliest legal start in the independent host observer.
    offset = f"{delay or 0} if j=={packet} else "
    if stall:
        select += f"""
            if line == {packet + 2}:
                at += {stall}"""
        offset += f"{stall} if j=={packet + 1} else "
    edit(host, "            at=max(self.next_start,now+1)", select)
    edit(tools / "task0032-xef-burst.py", "assert first==max(ready,c['queued']+1)",
         f"assert first==max(ready,c['queued']+1)+({offset}0)")
    if stall:
        edit(tools / "task0032-feed-margin.py", "            from ack_phase import report",
             f"""            from packet_phase import recovery
            recovery(row, {packet}, {stall})
            from ack_phase import report""")
    edit(tools / "task0032-feed-margin.py", "        with patch.object(stream,'trial',sample):",
         """        from packet_phase import protect
        with protect(), patch.object(stream,'trial',sample):""")


@contextmanager
def protect():
    """Never let an unsuccessful fork unwind the parent's temporary files."""
    from usart_rx import UsartRx
    from unittest.mock import patch
    original = UsartRx.finish_read

    def finish(rx):
        original(rx)
        if child is not None and child[0] is rx and len(rx.reads) == 22 * (case[0] + 1):
            emit(rx)

    with patch.object(UsartRx, "finish_read", finish):
        try:
            yield
            assert child is None, "missing UDR reads"
        except BaseException:
            if child is None:
                raise
            traceback.print_exc()
            os._exit(1)


def emit(rx):
    _, begin, delay, output = child
    index = case[0] * 22
    assert rx.peripheral_first and not rx.dropped and not rx.max_shift_hold
    rows = rx.reads[index:]
    assert len(rows) == 22
    for i, r in enumerate(rows):
        assert r['id'] == index + i and r['status'] == 0
        assert r['complete'] == begin + delay + 616 + 640 * i
        assert r['value'] == rx.frames[index + i]['value']
    # Preserve the two previous FIFO deadlines across the packet boundary.
    assert all(rx.frames[i + 2]['complete'] > rx.reads[i]['readComplete']
               for i in (index - 2, index - 1))
    result = [r['readComplete'] for r in rows]
    buf = json.dumps(result).encode()
    assert len(buf) < 512 and os.write(output, buf) == len(buf)
    os._exit(0)


def choose(host, now, begin):
    global child
    packet, requested = case
    assert child is None and len(host.scheduled) == packet
    assert host.credit == 127 and host.frame_period == 22 * 640
    assert len(host.rx.frames) == packet * 22 and 22 <= host.outstanding <= 110
    ack = host.received[packet - 5]
    assert ack['wireComplete'] < ack['receivedAt'] <= now < begin
    assert begin >= host.scheduled[-1]['wireStart'] + 22 * 640
    print('PACKET', packet, 'wireACK', ack['wireComplete'], 'queued', now,
          'first', begin, 'delay', requested, flush=True)
    if requested is not None:
        return begin + requested
    worst = []
    histories = set()
    for delay in range(640):
        rd, wr = os.pipe()
        pid = os.fork()
        if not pid:
            os.close(rd)
            child = host.rx, begin, delay, wr
            return begin + delay
        os.close(wr)
        _, code = os.waitpid(pid, 0)
        with os.fdopen(rd, 'rb') as f:
            assert code == 0, (packet, delay, code)
            reads = tuple(json.load(f))
        assert len(reads) == 22 and all(a < b for a,b in zip(reads, reads[1:]))
        histories.add(reads)
        slacks = [begin + delay + 616 + 640*i + 1280 - t for i,t in enumerate(reads)]
        assert min(slacks) > 0 and max(slacks) <= 1280-33, (delay,slacks)
        worst.append((min(slacks), delay, packet*22+slacks.index(min(slacks))))
        print('READS', delay, *reads)
        if delay % 64 == 63:
            print('THROUGH', delay, min(worst), flush=True)
    print('SWEEP', packet, len(worst), len(histories), 'baseline', worst[0],
          'worst', min(worst), 'releaseProof=False', flush=True)
    raise Complete


def confirm(reads):
    """Emit the same 22 timestamps from a complete, unbranched execution."""
    if case is None:
        return
    packet, delay = case
    assert delay is not None
    target = reads[22 * packet:22 * (packet + 1)]
    assert len(target) == 22
    print("CONFIRM", delay, target[0][0], *(r for _, r in target), flush=True)


def recovery(row, packet, stall):
    """Charge the next packet as usual, then block its wire start."""
    commands = row["hostCredit"]["commands"]
    next_cmd = commands[packet + 1]
    first = commands[packet]["wireStart"] + 22 * 640
    start = max(first, next_cmd["queued"] + 1)
    assert next_cmd["wireStart"] == start + stall
    end = row["actualCommands"]["ackTimeline"][packet + 1]["publicationCycle"]
    assert end > next_cmd["lastFrameComplete"]
    events = row["actualPlanner"]["countEvents"]
    assert events == sorted(events, key=lambda x: x["cycle"])
    before = [e["count"] for e in events if e["cycle"] <= start][-1]
    during = [before] + [e["count"] for e in events if start < e["cycle"] <= end]
    assert min(during) > 0
    print("RESUME", packet+1, start, start+stall, end, before, min(during), during[-1], flush=True)
