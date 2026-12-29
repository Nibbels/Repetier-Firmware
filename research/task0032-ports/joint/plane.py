"""Linked X44 bounds for any TX in the planar operating class.
The old T1 may finish while another one is already pending.
"""

import solo_auto_run as base
import solo_e_reserve as reserve
import solo_tx_slots as slots
from joint import faults

HEATER = (0xe436,0xe438)
ADVANCE = (0xe7a8,0x2d216)


def prepare(g,start,ins,irq,*extra):
    # Check the two signed comparisons and all edges to 2dcd4. Only
    # use the extra result when the capacity condition holds at the test.
    reserve.linked(g,start,ins,irq,*extra)
    table = slots.bounds(g,start,ins,irq,unrestricted=True)
    tails = {}
    for branch,pcs in (
            ('unblocked',(0xec24,0xec26)),
            ('after_warmup',(0x31464,0x28454,0x2ca4e)),
            ('settled',(0xe7f4,0xe7f6,0xe802,0xe8f4,0xe8f6)),
            ('no_z_retry',ADVANCE)):
        for pc in pcs:
            assert pc not in tails
            tails[pc] = table[branch][pc][1]
    assert not any(tails[p] for p in (0x31464,0xec24,0xec26))
    assert not any(table['no_retry'][pc][1] for pc in ADVANCE)
    assert (tails[0x28454],tails[0x2ca4e])==({0:281},{1:286})
    assert (tails[ADVANCE[0]],tails[ADVANCE[1]])==({1:460,2:462},{0:285})
    return tails


def project(case,tails,*,capacity=False,heater=False):
    """Use only the applicable old-handler credit. No shared discounts."""
    table,ends = case[4].copy(),case[10].copy()
    assert {pc for pc,p in case[3]}<=set(tails)|{0x31478,0x3147c}
    for pc in ends.keys() & tails.keys():
        fresh = {} if capacity and pc in ADVANCE else tails[pc]
        assert all(t<=ends[pc][j] for j,t in fresh.items())
        ends[pc] = fresh
    pairs = {k:b for k,b in case[3].items() if ends[k[0]]}
    if heater:
        for p in HEATER:
            if p in table:
                assert p not in case[5]
                table[p] = tuple(map(min,table[p],base.heat.PROOF['heat'][0][p]))
    return (*case[:3],pairs,table,*case[5:10],ends,*case[11:])


def qualify(case,split,tails,clock,*,verify=True):
    assert case[2]==1
    answer,rows = {},{}
    checked = {}
    def compute(branch,key,split,*,verify=False):
        pc,p = key
        # The four projections differ only by dropping complete pairs
        # or changing this foreground price. Shared rows are exact.
        index = (key,tuple(branch[4][p]))
        if index not in checked:
            checked[index] = faults.independent(clock.rectangles,branch,key,split,verify=verify)
        return checked[index]
    for name,e,h in [('flat',False,False),('withCapacity',True,False),
                     ('quietGrant',False,True),('both',True,True)]:
        branch = project(case,tails,capacity=e,heater=h)
        masks,bounds = base.frontier.summarize(branch,split,verify=verify,
                      evaluate=compute)
        assert not faults.PAIRS & masks.keys()
        if e:
            original = rows['quietGrant' if h else 'flat']
            assert masks=={k:b for k,b in original.items() if k[0] not in ADVANCE}
        if h:
            original = rows['withCapacity' if e else 'flat']
            assert all(not b & ~original[k] for k,b in masks.items())
            assert all(b==masks[k] for k,b in original.items() if k[1] not in HEATER)
        if case[0]=='recent' and e and h:
            assert not masks and bounds['allSufficient']==((1,1),)
        rows[name] = masks
        answer[name] = dict(open=base.uart.counts(masks),byPair=bounds['byPair'],
                            sufficient=bounds['allSufficient'])
    return answer
