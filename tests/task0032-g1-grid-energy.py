#!/usr/bin/env python3
"""Synthetic independent grid-consumer controls; not linked firmware evidence."""
from bisect import bisect_right
from copy import deepcopy
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools/task0032'))
import g1_heterogeneous as heterogeneous
from g1_energy_witness import _checked_slot_contract
import printline_layout as pl


def reject(action):
    try:
        action()
    except (AssertionError, ValueError):
        return
    raise AssertionError('grid consumer accepted a malformed contract or transaction')


def synthetic(oracle):
    """One fixed all-published chain, exactly two eligible suffix writes."""
    publications={g:dict(cycle=100*g,slot=g+2) for g in (1,2,3)}
    states={g:dict(activationCycle=1000+g) for g in (1,2,3)}
    calls=[];raw=[];records=[];tails=[];masks=[]
    name='MoveQueue::extendLookahead() [synthetic]'
    store_pcs={0x100+i*2:'0000' for i in range(9)}  # no linked-code claim
    layout=dict(function=name,storePcs=store_pcs)
    stamps=[0,100,200,300]
    count_at=lambda t: 2+bisect_right(stamps,t)
    for line in (1,2,3):
        start=100*line+10;end=start+40
        fields=dict(kind='MoveQueue::extendLookahead(',line=line,countAtEntry=3+line,
                    gridBefore=max(0,line-2),gridCount=int(line>1))
        calls.append(dict(start=start,end=end,callerRestored=True,**fields))
        raw.append(dict(start=start,end=end,planner=deepcopy(fields)))
        if line==1:
            continue
        g=line-1;slot=g+2
        before=dict(slot=slot,address=hex(0x1000+slot*pl.SLOT_SIZE),joinFlags=135,
                    immutableHex=(b'\0\x1f'+bytes.fromhex(oracle['profiles'][g-1]['immutableGeometryHex'])+b'\0\0\0').hex())
        tails.append(dict(generation=g,end=100*line-10,after=deepcopy(before)))
        b=bytes.fromhex(before['immutableHex'])
        # Independently fixed literal braking credit of the successor.
        gain={2:58513920,3:117027840}[line]
        new=struct.pack('<II',2808976,gain)
        after=dict(before,joinFlags=199,immutableHex=(b[:38]+new+b[46:]).hex())
        values={40+i:(b[38+i],v) for i,v in enumerate(new)};values[0]=(135,199)
        offsets=(44,45,46,47,40,41,42,43,0)
        stores=[dict(cycle=start+3+i*2,pc=0x100+2*i,address=int(before['address'],16)+off,
                     offset=off,old=values[off][0],value=values[off][1],interruptsEnabled=False)
                for i,off in enumerate(offsets)]
        masks.append((start+2,end-1))
        records.append(dict(line=line,generation=g,slot=slot,callStart=start,maskStart=start+2,
                            before=before,after=after,stores=stores,readIndex=0,writeIndex=line+3,
                            count=line+3,suffix=[[slot,[g,None]],[slot+1,[line,None]]]))
    row=dict(actualPlanner=dict(completedCalls=calls,gridTransactions=records,oldTailTransactions=tails,
                               foregroundStoreCounts=dict(grid=18)),
             actualForeground=dict(completedCalls={name:raw},observedIclearIntervals=masks,
                                   foregroundSlices=[(0,1000)]),irqSpans=[])
    return row,layout,states,publications,count_at


def main():
    for board in heterogeneous.BOARDS:
        oracle=heterogeneous.declared_oracle(board,grid=True)
        contract=oracle['gridContract'];slots=contract['slots']
        _checked_slot_contract(contract)
        assert contract['gridExitEnergies']=={1:2808976,2:2808976}
        assert contract['gridJoins']==((1,2),(2,3))
        assert slots[2][0]['entryRate']==slots[3][0]['entryRate']==1676
        assert slots[2][0]['period']==9547 and slots[3][0]['period']==9188
        assert slots[3][-1]['clock']['ticks']==0
        assert [len(slots[g]) for g in (1,2,3)]==[64,128,256]
        # At 1676 steps/s the second segment can join at full speed.
        # Exactly its last seven arms reuse the preceding cruise period
        # inside the former stopping horizon. The legacy 1675 exit cannot.
        extra=[(g,s['ordinal']) for g,group in slots.items() for s in group
               if not s['periodStoreExpected'] and s['remainingBefore']<=s['clock']['steps']]
        assert extra==[(2,k) for k in range(122,129)]
        assert all(s['clock']['ticks']==s['exitEnergy']==1676**2 for s in slots[2][-7:])
        assert sum(s['periodStoreExpected'] for group in slots.values() for s in group)==70-7
        legacy=oracle['contracts'][(True,True)]
        _checked_slot_contract(legacy)
        assert legacy['slots'][2][0]['entryRate']==1675
        assert sum(s['periodStoreExpected'] for group in legacy['slots'].values() for s in group)==71
        bad=deepcopy(contract);bad['gridExitEnergies'][2]=1675**2
        reject(lambda:_checked_slot_contract(bad))
        bad=deepcopy(contract);del bad['gridJoins']
        reject(lambda:_checked_slot_contract(bad))
    oracle=heterogeneous.declared_oracle('RF1000',grid=True)
    row,layout,states,pubs,count_at=synthetic(oracle)
    def check(row):
        return heterogeneous.verify_grid_publications(row,oracle,layout,states,pubs,count_at)
    assert set(check(row))=={1,2}
    controls=[]
    def mutation(name,change):
        bad=deepcopy(row);change(bad,bad['actualPlanner']['gridTransactions'][0]);reject(lambda:check(bad));controls.append(name)
    mutation('wrong energy byte',lambda r,t:t['stores'][4].__setitem__('value',t['stores'][4]['value']^1))
    mutation('wrong old byte',lambda r,t:t['stores'][0].__setitem__('old',t['stores'][0]['old']^1))
    mutation('missing byte',lambda r,t:t['stores'].pop())
    mutation('wrong store PC',lambda r,t:t['stores'][0].__setitem__('pc',0))
    mutation('wrong address',lambda r,t:t['stores'][0].__setitem__('address',0))
    mutation('unmasked byte',lambda r,t:t['stores'][0].__setitem__('interruptsEnabled',True))
    mutation('wrong epoch',lambda r,t:t.__setitem__('maskStart',t['maskStart']-1))
    mutation('mask gap',lambda r,t:r['actualForeground'].__setitem__('observedIclearIntervals',[(112,115),(212,215),(218,250),(312,350)]))
    mutation('stale generation',lambda r,t:t['suffix'][0][1].__setitem__(0,99))
    mutation('protected count',lambda r,t:t.__setitem__('count',3))
    mutation('wrong ring index',lambda r,t:t.__setitem__('writeIndex',0))
    mutation('missing transaction',lambda r,t:r['actualPlanner']['gridTransactions'].pop())
    mutation('false host marker',lambda r,t:t['before'].__setitem__('joinFlags',7))
    print('Four grid/legacy numeric contracts; two valid suffix transactions; 8 bad contracts and',len(controls),'bad transactions rejected')


if __name__=='__main__':
    main()
