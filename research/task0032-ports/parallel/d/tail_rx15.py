"""One last byte at a minimum of 15 Timer0 ticks. See tail_rx15.md."""
import json
from pathlib import Path
import sys
from parallel.d import floor15, tail_rx as rx, tail_shared


def foreground(raw, paid, service):
    # No release is covered by raw. On a path with one or more releases,
    # even a single unused part of the 262-cycle bonus can be deducted.
    refund = rx.previous.w.A-service
    if refund < 0:
        raise ValueError('release price')
    return [max(x, y-refund) for x,y in zip(raw, paid, strict=True)]


def bounds(proof, costs, awake, heavy, ordinary):
    raw, switched, fg, fragment, prefix, suffix = proof
    first, later, after = floor15.gaps(costs)
    service, ovf, uart = awake
    h = 3*rx.GRID
    free = 2+(h-1-first)//later
    assert (h,free,after) == (12288,11,977)
    assert ovf <= ordinary and ordinary+2 < after <= heavy+2
    rivals = [heavy, ordinary, ordinary, ovf]
    base = 6+rx.LOWER+sum(rivals)
    common = base+free*service
    # At most one passage can consume a single rival. All others need
    # two. A pre-existing hold needs three and thus allows just one pass.
    j = rx.returns(raw, rivals)
    assert (j,free+3+len(rivals)+j+2) == (3,rx.LIMIT)
    one = max(suffix)+rx.GATE+max(prefix)
    hold = base+one+max(raw)+2*j*rx.EARLY+rx.FINAL
    light = common+max(max(fragment), one+max(max(fg)+rx.FINAL,
                                             max(switched)+j*rx.EARLY))

    # Two passages. If a third rival is available to one, the other
    # already consumed the only possible publishing B. The old returning
    # Timer1 has at most one remaining ordinary rival.
    if 6+ordinary+fragment[7] >= 3*after:
        raise ValueError('fourth old autonomous A')
    if (6+heavy+ordinary+prefix[7] >= 4*after
            or 6+2*ordinary+ovf+prefix[7] >= 3*after):
        raise ValueError('eighth fresh opening')
    j = rx.returns(raw, [ordinary])
    assert j == 2
    fixed = common+2*rx.GATE
    kt, kf, ks = 4+free+2+4, free+6+4-2, free+3+4-2+j
    # Six old, at most seven open instructions per new prefix.
    regular, reg_at, _ = tail_shared.split(proof, 2, 6, 7, kt, kf,
                                         foreground(raw, fg, service))
    switch, sw_at, _ = tail_shared.split(proof, 2, 6, 7, kt-2, ks, switched)
    # No further A can enter after a mechanical return becomes possible.
    # Bound the time before A11, without its cost or subsequent returns.
    earliest = first+(free-2)*later
    before = fixed+switch-service
    if before >= earliest:
        raise ValueError('last A before hold')
    ends = dict(hold=hold, upToOne=light, regular=fixed+regular+rx.FINAL,
                switch=before+j*rx.EARLY)
    selection = max(ends.values())
    if selection >= h:
        raise ValueError('selection horizon open')
    return dict(first=first, later=later, after=after, free=free, base=base, common=common,
                old=6, fresh=7, regularAt=reg_at, switchAt=sw_at, earliest=earliest,
                before=before, branches=ends, selection=selection, horizon=h, reti=selection+uart)


def run(report, paired):
    data = rx.solo6.load(report)
    pair = rx.solo6.read(paired, rx.x_required.PAIRS['3006'])
    assert data['sha'] == pair['sha'] and data['ticks15'] == [3946,3935,15063]
    assert (data['heavy'],data['ordinary']) == (992,632)
    result = bounds(data['proof'], *rx.prices(pair), data['heavy'], data['ordinary'])
    return dict(sha=data['sha'], conditional=True, runHistory=False, releaseProof=False,
                single15=result)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('solo6.json 3006.json')
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])), sort_keys=True))
