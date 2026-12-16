"""Audit both idle openings in the unmodified linked late-frontier replay.

Add an independent fixed follow-up at the previous c8a4762 failure on
the two affected boards. Preserve adaptive phase selection and assertions.
"""
from bisect import bisect_left
from collections import Counter
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

import late_frontier as lf

OLD={'RF2000':5898082,'RF2000-X44':5898026}


def run(source,archive,board,n):
    base_trial=lf.stream.trial
    orders=lf.replay_store_orders
    def trial(mod,img,irq,*args,**kw):
        gates=irq['17']['pendingAdvanceGate']
        pre=int(gates['idleCorrectionAdmissionGate'],16)
        post=int(gates['idleCorrectionReturnGate'],16)
        for pc,k in ((pre,2),(post,5)):
            assert [img.code[pc+2*i][1] for i in range(k+2)]==['sei']+['nop']*k+['cli']
        # A complete, independently witnessed pair per idle branch.
        visits=[]
        class Idle(lf.stream.NestedE):
            stage=0
            points={pre:0,post:1,post+14:2}
            def boundary(self,pc):
                k=self.points.get(pc)
                if k is not None:
                    c=self.c
                    assert self.vector==17 and self.resume is None and not c.flag(7)
                    assert not c.mem[0x6f]&2 and c.get(0x88,2)==61000
                    assert self.active is self.peripheral_active is self.rx_active is self.tx_active is None
                    assert not self.partial and not self.base_stores and self.sample is self.arm is None
                    assert k==self.stage
                    self.stage=(k+1)%3
                    assert not any(pin in ('X','Y') for pin,_,_ in c.edges)
                    z=[value for pin,value,_ in c.edges if pin=='Z']
                    assert z in ([],[1,0])
                    if k==0:
                        assert not z
                        visits.append(dict(entry=self.entry,pre=self.now()))
                    else:
                        v=visits[-1]
                        assert v['entry']==self.entry
                        if k==1:
                            v.update(post=self.now(),pulse=bool(z))
                        else:
                            assert v['pulse']==bool(z)
                            v.update(end=self.now())
                return super().boundary(pc)
        with patch.object(lf.stream,'NestedE',Idle):
            row=base_trial(mod,img,irq,*args,**kw)
        assert len(visits)==row['idleChecks']>0
        spans=sorted((r['start'],r['end'],r['vector']) for r in row['irqSpans'] if r['nested'])
        starts=[a for a,_,_ in spans]
        hist=Counter()
        for v in visits:
            assert v['entry']<v['pre']<v['post']<v['end']
            a,b=v['post'],v['end']
            cost=0
            opportunities=[]
            for j in range(bisect_left(starts,a),bisect_left(starts,b)):
                start,end,vector=spans[j]
                assert a<start<end<b
                pos=start-a-cost
                assert 2<=pos<=6 and (not opportunities or pos>opportunities[-1][0])
                opportunities.append((pos,vector))
                cost+=end-start
            assert b-a-cost==7
            v.update(selections=opportunities)
            hist[','.join(str(vec) for _,vec in opportunities) or 'empty']+=1
        after=row['actualRx']['byteReads'][n*18:]
        at=after[0]['complete'] if after else OLD.get(board)
        nearby=min(visits,key=lambda v:abs(v['post']-at)) if at else None
        print('IDLE_RETURN',json.dumps(dict(board=board,n=n,pre=hex(pre),post=hex(post),
            pairs=len(visits),pulses=sum(v['pulse'] for v in visits),orders=hist,nearby=nearby,
            extra=after[0] if after else None,releaseProof=False),sort_keys=True),flush=True)
        return row

    def add_fixed(replay):
        refs=orders(replay)
        if 'firstEligible' in refs[0] and n==16 and board in OLD:
            at=OLD[board]
            assert all(ref['firstEligible']<=at<=ref['lastEligible'] for ref in refs)
            fixed=orders(lambda tx:replay(tx,at))
            for r in fixed:
                assert r['prefixHash'] in {ref['prefixHash'] for ref in refs}
                assert r['complete']==at and r['queuedAt'] in {ref['creditAt'] for ref in refs}
                assert r['fifoSlack']>0 and r['pending']==0 and r['bytes']==306
                print('FIXED',board,at,'read',r['read'],'firstSlack',at+1280-r['read'],flush=True)
        return refs

    lf.self_test()
    with patch.multiple(lf,SHA=os.environ['TARGET_SHA'],DIGEST=os.environ['ZIP_SHA'],
                        EXPECTED={},replay_store_orders=add_fixed),patch.object(lf.stream,'trial',trial):
        lf.run(Path(source),Path(archive),board,n)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,zipname,board,count=sys.argv[1:]
    run(source,zipname,board,int(count))
