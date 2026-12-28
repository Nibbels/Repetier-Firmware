"""X44 #2995, one packet boundary before N238 with no older ACK outstanding.

run REF2992 2992.zip BOOT OBJDUMP APP 2995.zip new.json
check 2995.zip FOUR_RUN_FOLDER new.json
"""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch


def sender():
    from solo_endpoint_pause import Pause, Stream

    class WaitFor237(Pause):
        def queue(self, earliest):
            if len(self.sent) != 223:
                return Stream.queue(self, earliest)
            # N238 would normally use the ACK for N233. Suppress this
            # one refill until all five pending replies have ended.
            assert 219 <= len(self.acked) <= 223
            if len(self.acked) == 219:
                assert self.pause_origin is None
                self.pause_origin = max(self.ready_next, earliest)
            if len(self.acked) == 223:
                assert self.acked[-1] == (237, earliest - 640)
                for _ in range(5):
                    Stream.queue(self, earliest)

    return WaitFor237


def run(*args):
    from solo_endpoint_pause import solo_route, PINS, validate
    *boot, root, archive, target = args
    assert not target.exists()
    validate(root, archive)
    start = solo_route.start
    with patch.object(start, 'synthetic', partial(start.synthetic, with_bed_pid=True)):
        solo_route.simulate(*boot, root, 'mesh', target, PINS, 0x3B2EC, partial(sender(), ms=None))


def wire_windows(traces):
    # Reuse the independently reconstructed ACK and older byte history.
    # Require packet contiguity for the *next* byte, not only its prefix.
    import solo_tx_sender as sender
    candidates = {}
    for d in traces:
        ends = [t for t, *_ in d['reads']]
        finish = {s: e for _, s, e in d['rows']['26']}
        for t, (i, pc, kind, info) in sender.windows(d):
            if kind != 'window':
                continue
            j, pos = sender.wire.POSITIONS[i-68]
            _, count, _ = info[0]
            lo, hi = finish[t]-count+1, finish[t]
            assert t < lo <= hi and pos < 21
            # At the packet boundary an optional wait is possible.
            # Inside an unbroken packet the previous byte fixes this one.
            if pos:
                due = ends[i-1]+640
                assert due == ends[i] and lo <= due <= hi
                strict = (due, due)
            else:
                strict = (lo, hi)
            assert ends[i+1] == ends[i]+640
            data = (j+15, pos, pc, lo, hi, *strict)
            assert candidates.setdefault(t, data) == data
    assert len(candidates) == 14
    assert sum(hi-lo+1 for _, _, _, lo, hi, a, b in candidates.values()) == 1008
    assert sum(b-a+1 for _, _, _, lo, hi, a, b in candidates.values()) == 864
    inside = [(n, pos, a-t, b-t) for t, (n, pos, pc, lo, hi, a, b)
              in sorted(candidates.items()) if pos]
    assert inside == [(240, 9, 2, 2), (240, 10, 2, 2)]
    print('contiguous packet interiors', inside)
    return [(lo, hi) for n, pos, _, lo, hi, a, b in sorted(candidates.values())
            if (n, pos) == (238, 0)]


def sweep(traces, expected):
    from solo_endpoint_pause_check import print_check
    from solo_tx_credit import credits
    last = traces[-1]
    ack = credits(last)
    base = max(last['packets'][222][2], ack[218]+640)+640
    limit = base + 500*16000
    assert base == 143621979 and last['reads'][4974][0] == limit
    # Until the first different input arrives, every TX selection and
    # all ACKs already on the wire agree with the 500 ms trace.
    nested, _ = print_check.nested_tx(last)
    spans = [(max(s+1, base), min(e, limit)) for s, e in nested if s < limit and e >= base]
    assert spans == sorted(expected) and len(spans) == 12
    assert all(r < l for (_, r), (l, _) in zip(spans, spans[1:]))
    for d in traces:
        first = d['reads'][4974][0]
        assert first == base + d['ms']*16000
        assert d['reads'][:4974] == last['reads'][:4974]
        assert [x for x in d['nested'] if x[0] < first] == [x for x in last['nested'] if x[0] < first]
        assert [x for x in d['acknowledgements'] if x[1] < first] == [
            x for x in last['acknowledgements'] if x[1] < first]
    gaps = {x-base for a, b in spans for x in range(a, b+1)}
    assert len(gaps) == 862 and (min(gaps), max(gaps)) == (103154, 416756)
    # Independent grid counts by integer division on closed intervals.
    for step, count in ((1, 862), (16, 55), (160, 3), (1600, 0), (16000, 0)):
        assert sum((b-base)//step - (a-base-1)//step for a, b in spans) == count
        assert sum(t % step == 0 for t in gaps) == count
    assert min(min(t % 1600, (-t) % 1600) for t in gaps) == 57
    assert 26*16000+57 in gaps and 26*16000+56 not in gaps
    # Additional ACK condition only before N238. No new credit is issued.
    for n, total in zip(range(233, 238), (862, 714, 566, 357, 0), strict=True):
        first = max(base, ack[n-15]+1280)
        widths = [b-max(first, a)+1 for a, b in spans if b >= first]
        assert sum(widths) == total == sum(t >= first-base for t in gaps)
        print('ACK', n, 'extra clocks', first-base, 'TX windows', len(widths), 'ticks', total)
    assert first-base == 418615 and first-spans[-1][1] == 1859
    assert all(e <= ack[222] or s >= limit for _, s, e in last['rows']['26'])
    return first


def check(archive, folder, extra):
    import solo_endpoint_pause_check as pauses
    import solo_tx_credit as credit
    from solo_endpoint_audit import CI_SHA
    assert sha256(archive.read_bytes()).hexdigest() == CI_SHA
    credit.transport(archive)
    traces = [json.loads((folder/f'stop{ms}.json').read_bytes()) for ms in (0, 200, 275, 500)]
    for ms, d, zero in zip((0, 200, 275, 500), traces, (6, 11, 11, 12), strict=True):
        pauses.inspect(d, ms, traces[0])
        idle = [q[1]-p[2] for p, q in zip(d['packets'], d['packets'][1:])]
        assert len(idle) == 258 and idle.count(0) == zero and min(t for t in idle if t) == 24834
    first = sweep(traces, wire_windows(traces))
    audit(json.loads(extra.read_bytes()), traces, first)


def audit(d, traces, first):
    import solo_endpoint_print_check as print_check
    from solo_tx_credit import credits
    ref = traces[0]
    assert d['ms'] is None and d['before'] == ref['before']
    assert d['reads'][:4974] == traces[-1]['reads'][:4974]
    assert d['packets'][:223] == ref['packets'][:223]
    assert d['acknowledgements'][:223] == traces[-1]['acknowledgements'][:223]
    assert [x for x in d['nested'] if x[0] < first] == [x for x in traces[-1]['nested'] if x[0] < first]
    completed = credits(d)[222]
    assert d['packets'][223][1]+640 == d['reads'][4974][0] == first == completed+1280
    assert (d['adc13'], d['adcLost'], d['mode']) == (107, 0, 'binary')
    age = print_check.wire(d, True, pause=first-640-d['before'])
    nested, hits = print_check.nested_tx(d)
    assert d['commands'][264] > d['reads'][-1][1]
    assert 'Error:' not in d['tx'] and d['tx'].count('X:51.20 Y:0.00 Z:0.20 E:3.20\r\n') == 1
    print_check.base.clocks(d)
    times, positions = print_check.base.path(d, print_count=266)
    et, steps, width = print_check.motor(d)
    assert positions[-1] == [7802, 0, 254] and steps[-1] == 896 and width == 31
    assert d['checkpoints'][264][2:] == [7802, 0, 254, 896, len(et)]
    assert max(times[-1], et[-1]) < d['commands'][264]
    slots = d['depths']
    depth = 0
    empty = []
    for t, old, new, pc in slots:
        assert old == depth and 0 <= new <= 40 and abs(new-old) == 1
        depth = new
        if not new:
            empty.append(t)
    assert depth == 0
    queue = next(v for t, old, v, pc in reversed(slots) if t < first)
    assert queue == 40 and len(d['commands']) == 266
    # Reconsider the credit rule at every actual nested TX selection
    # of the changed run. Compute the old permission first, then apply
    # the extra gate using only whether N237's ACK has already ended.
    from solo_tx_sender import windows
    maybe = [(t, i) for t, (i, pc, kind, info) in windows(d) if kind == 'window']
    assert len(maybe) == 12 and all(i == 4974 and t < completed for t, i in maybe)
    assert (len(nested), [h[0] for h in hits]) == (867, [56])
    g1_age = max(t-f for f, t, _ in d['reads'][68:5700])
    assert (age, g1_age, len(empty), len(et)//2, d['reads'][4974][1]-first) == (948, 918, 1, 910, 34)
    # No draining before N238 is admitted. Distinguish M114 from the
    # final physical X and E edges.
    # ACK precedes queue publication. The first addition after the
    # trigger is still N237. Identify N238 through the command history.
    pubs = [(sum(c <= t for c in d['commands'])+7, t)
            for t, old, v, pc in slots if t > first and v > old]
    assert pubs[:2] == [(237, 144124465), (238, 144218942)]
    published = pubs[1][1]
    assert published > d['packets'][223][2]
    assert min(v for t, _, v, _ in slots if d['before'] <= t <= published) == 39

    def marks(trace):
        x = [t for t, axis, sign, rise, pc, n in trace['pulses']
             if t > trace['commands'][7] and axis == 0 and rise]
        assert len(x) == 9174 and x[8168]-x[8167] == 4170
        return x[-1], trace['extruder'][-1][0], trace['commands'][264]

    delta = tuple(t-u for t, u in zip(marks(d), marks(ref), strict=True))
    assert delta == (-5, 1, 2864)
    print('ACK237 run', 'nested', len(nested), 'hits', [h[0] for h in hits],
          'max RX', age, 'G1 max RX', g1_age, 'queue', queue, 'empty', len(empty),
          'E pulses', len(et)//2, 'first UDR age', d['reads'][4974][1]-first,
          'delta X/E/M114', delta, 'releaseProof=False')



if __name__ == '__main__':
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit(__doc__)
    args = [Path(x).resolve() for x in sys.argv[2:]]
    if sys.argv[1] == 'run' and len(args) == 7:
        run(*args)
    elif sys.argv[1] == 'check' and len(args) == 3:
        check(*args)
    else:
        raise SystemExit(__doc__)
