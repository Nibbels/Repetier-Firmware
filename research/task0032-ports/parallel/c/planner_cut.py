"""X44 V1, regular five-command credits. Wire deadlines before protection.

Call as parallel.c.planner_cut. Assumes the timer, TX progress and host model
from windows. No inference of parser speed, USB reaction or interrupt budget.
"""
import json

from . import windows as w


def demand(moves):
    """Absolute E positions i/64 at 280 steps/mm and unit extrusion flow."""
    delta = {}
    i = 0
    for (n, (axis, _)), (physical, _, target) in zip(moves.items(), w.frames.host.MOVES, strict=True):
        assert axis == physical
        if n < 18 or axis == 'Z':
            assert target is None
            continue
        i += 1
        assert target == i
        delta[n] = (35*i+4)//8 - (35*(i-1)+4)//8
    assert i == 192 and sum(delta.values()) == 840
    return delta


def anchors(moves):
    """Place every possible repeat. Removing any one can only help."""
    delta = demand(moves)
    slots, repeats, before = [], [], {}
    old = None
    for n in moves:
        deposit = n in delta and old in delta
        if deposit:
            # Three slots BEFORE publication. The release putting old
            # second is the last command of the third slot from the end.
            # If it is Z, use the XY before that slot, earning no Z time.
            k = -3
            if moves[slots[k][-1]][0] == 'Z':
                k -= 1
            ceiling = slots[k][-1]
            assert n-5 <= ceiling and moves[ceiling][0] in w.GAP
            before[n] = [a for a in range(n-5, ceiling+1) if a in moves and moves[a][0] in w.GAP]
        if deposit and moves[old] == moves[n] and delta[old] == delta[n]:
            assert slots[-1] == [old]
            slots[-1].append(n)
            repeats.append(n)
        else:
            slots.append([n])
        old = n
    assert len(before) == 176 and repeats == [35, 62, 88, 115, 141, 168, 194, 221]
    return repeats, before


def margins(data, moves, before, depth):
    """Relative to the penultimate rise; Timer1 selection follows strictly."""
    rows = {}
    for a, (axis, edges) in moves.items():
        if axis in w.GAP:
            rows[a] = w.bound(data, a, edges-1, w.GAP[axis], 5, depth)
    return {n: max(((rows[a][n], a) for a in choices if n in rows[a]), default=None)
            for n, choices in before.items()}


def check():
    data = w.profile()
    moves = w.geometry(data)
    repeats, before = anchors(moves)
    assert max(w.credit_edges(data, 5).values()) == 95
    result = {}
    for d in (24, 32, 40, 48, 49, 50, 57, 58, 63):
        row = margins(data, moves, before, d)
        covered = [(v[0], v[1], n) for n,v in row.items() if v and v[0] > 0]
        result[d] = dict(covered=len(covered), smallest=min(covered),
                         afterM105={n: row[n] for n in (59, 60, 112, 113, 161, 212)})
    assert result[49]['smallest'] == (468, 55, 60) and result[49]['covered'] == 176
    assert result[50]['afterM105'][60] == (-1017, 55) and result[50]['covered'] == 175
    assert result[63]['covered'] == 152
    return dict(repeats=repeats, levels=result, conditional=True, releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Use assertions')
    print(json.dumps(check(), sort_keys=True))
