"""Carry linked heater costs through the joint A/T1 frontier.

All predecessor proofs still run on a cold checkpoint. Verify the small
projection they pass between their analyses in that same run.
"""
from contextlib import contextmanager
from functools import partial
from unittest.mock import patch

import solo_auto_frontier as frontier
import solo_tx_combined as cohort

heat, off = cohort.heat, cohort.off
PROOF = {
    'heat': ({
        0xe432: (2, 3, 395, 397, 399, 401, 403),
        0xe434: (1, 2, 394, 396, 398, 400, 402),
        0xe436: (1, 393, 395, 397, 399, 401, 403),
        0xe438: (392, 394, 396, 398, 400, 402, 404),
        0x1f40e: (2, 3, 209, 210, 211, 212, 217),
        0x1f412: (1, 207, 208, 209, 210, 215, 217),
        0x1f414: (206, 207, 208, 209, 214, 216, 218),
    }, (584, 695, 653, 653)),
    'off': ({
        0x11684: (2, 3, 20, 22, 23, 64, 65),
        0x11688: (1, 18, 20, 21, 62, 63, 64),
        0x1168a: (17, 19, 20, 61, 62, 63, 64),
        0x246cc: (2, 3, 19, 24, 26, 28, 31),
        0x246ce: (1, 17, 22, 24, 26, 29, 31),
        0x246d0: (16, 21, 23, 25, 28, 30, 32),
        0x2780e: (1, 2, 109, 111, 116, 118, 119),
        0x27810: (1, 108, 110, 115, 117, 118, 123),
        0x27812: (107, 109, 114, 116, 117, 122, 124),
        0x33070: (1, 10, 12, 13, 15, 17, 19),
        0x33072: (9, 11, 12, 14, 16, 18, 20),
    }, (656, 742, 725, 725)),
}


@contextmanager
def observe():
    seen = set()
    def capture(tag, fn, proof, *args, **kwargs):
        table, prices = proof
        needed = set(off.THERMAL) if tag=='off' else set(table)
        assert PROOF[tag] == ({p:tuple(table[p]) for p in needed},tuple(prices))
        seen.add((tag,*args[:3]))
        return fn(proof,*args,**kwargs)
    with patch.object(heat,'qualify',partial(capture,'heat',heat.qualify)), \
         patch.object(off,'qualify',partial(capture,'off',off.qualify)):
        yield seen


def variants(case,key):
    (caps,plain),(no_cut,reduced) = PROOF['heat'], PROOF['off']
    _,tx,first,pairs,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending = case
    pc,p = key
    def variant(tab,charge):
        cap = tuple(map(min,zip(table[p],tab[p],strict=True)))
        return (*case[:4],{p:cap},*case[5:9],charge,*case[10:])
    if p in caps:
        assert p not in adjusted and p not in off.THERMAL and p not in off.PLAIN
        # The foreground and COMPB share at most one more Timer3 overflow
        # if COMPB synchronizes. Keep both possibilities.
        yield variant(table,plain),None
        yield variant(caps,prices),None
        return
    level = (off.THERMAL | off.PLAIN).get(p,2)
    if level>=2:
        # Keep the ordinary profile for the second pre-CLI selection.
        yield case,None
        return
    assert p not in adjusted and gap==13 and max(pending)==227
    assert max(costs[pc])<=2 and max(costs[pc].values())<=626
    assert max(table[p][:level],default=0)<=3
    assert tx+626+3+227+233+3*82+87<=1506<1532
    assert not cohort.chain.COMMON & cohort.chain.phase.visible(2,1531)
    if p in off.THERMAL:
        # Either the cut is skipped, or no regular T1 can enter once
        # both heater requests have been revoked under the mask.
        yield variant(no_cut,prices),None
        yield variant(table,reduced),level
    else:
        yield variant(table,reduced),None


def rectangles(case,key,split,*,verify=False):
    result = {}
    for branch,limit in variants(case,key):
        bad = frontier.rectangles(branch,key,split,verify=verify,limit=limit)
        for corner,bits in bad.items():
            result[corner] = result.get(corner,0) | bits
    return result
