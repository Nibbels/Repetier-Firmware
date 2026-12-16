"""Reproduce the two c8a4762 n=16 prefix gaps on the linked CPU.

Use the original late_frontier.run prefix and store-order resolution.
Stop explicitly before any adaptive tail. A negative FIFO2 slack is not
by itself a DOR assertion. The follow-up bytes need a separate replay.
"""
from pathlib import Path
import json
import sys
from unittest.mock import patch

import late_frontier as lf
from nested_e_linked import NestedE

SHA='c8a4762856430d9c0c0c4257225ac11cefad6b9e'
ZIP='d87d2bd5032fff0d4c7720a4100b777c8d6f858ad94fc39a839ba5bb3ce0d5f1'
EXPECTED={
    'RF2000': (5898082,5899403,0x282f6,0x267b0,(5,1,1),561),
    'RF2000-X44': (5898026,5899354,0x311c2,0x668a,(2,2,2),569),
}


class PrefixComplete(Exception):
    pass


def main(source,archive,board):
    complete,selection,cli,slot,foreground,pwm=EXPECTED[board]
    boundary,first_read,orders=NestedE.boundary,lf.first_read,lf.replay_store_orders
    trace={}

    def observe(clock,pc):
        t=clock.entry+clock.c.cy
        if complete-4<=t<=selection:
            c=clock.c
            assert c.mem[0xc1]&0x80 and not c.mem[0x6e]&2
            # At the returned PC two callbacks share a time: completion
            # inside run() and the next foreground boundary. Keep the latter.
            trace[t]=(pc,clock.vector,bool(c.flag(7)),clock.previous,c.img)
        return boundary(clock,pc)

    def cause(row,slots):
        ref=first_read(row,slots)
        assert ref['complete']==complete and ref['selection']==selection
        assert ref['read']==selection+33 and ref['slack']==complete+1280-selection-33<0
        assert row['actualPlanner']['generations'][-1]['retirementCycle']<complete-616
        assert slots.longest==(selection-complete+1,(complete-1,cli,17),(selection,slot,0))
        v=[s for s in row['irqSpans'] if s['start']<selection and s['end']>complete]
        assert [s['vector'] for s in v]==[17,22,23] and not any(s['nested'] for s in v)
        assert [s['end']-s['start'] for s in v]==[901,pwm,80]
        assert v[0]['end']==complete+673
        per=row['actualPeripherals']
        timeline=[]
        for i,s in enumerate(v):
            start=max(complete,s['start'])
            end=s['end']
            irq=dict(vector=s['vector'],start=s['start'],end=end,insideWait=end-start)
            if i:
                key='actualPwmServices' if i==1 else 'actualOverflowServices'
                service,=[x for x in per[key] if x['start']==start]
                assert service['due']==(5898304 if i==1 else 5898240)
                assert service['acknowledge']==start+5 and service['end']==end
                irq.update(due=service['due'],ack=service['acknowledge'])
            if i:
                # The foreground boundary offers this vector before its
                # interrupted instruction executes. Hardware entry takes 5.
                assert trace[start][1:4]==(None,True,False)
                assert trace[start+5][:3]==(4*s['vector'],s['vector'],False)
                start+=5
            assert all(vec==s['vector'] and not enabled
                       for t,(_,vec,enabled,_,_) in trace.items() if start<=t<end)
            pc,vec,enabled,prev,img=trace[end]
            assert vec is None and enabled and prev
            until=v[i+1]['start'] if i<2 else selection
            assert until-end==foreground[i] and not any(end<t<until for t in trace)
            timeline.append(irq)
            timeline.append(dict(resumed=hex(pc),op=img.code[pc][1],start=end,end=until,cycles=until-end))
        assert trace[selection][:4]==(slot,None,True,False)
        assert trace[complete-1][:4]==(cli,17,True,False)
        assert [img.code[trace[t][0]][1] for t in range(complete-4,complete)]==['sei','nop','nop','cli']
        calls=[]
        for t,(pc,vec,_,_,_) in sorted(trace.items()):
            if vec!=17 or img.code[pc][1]!='call':
                continue
            dst=int(img.code[pc][2][0],0)
            end=min(u for u,x in trace.items() if u>t and x[0]==pc+4)
            assert trace[t+5][0]==dst and img.code[trace[end-5][0]][1]=='ret'
            calls.append(dict(site=hex(pc),dest=hex(dst),name=img.labels[dst],start=t,end=end,cycles=end-t))
        assert calls[0]['name']=='StepExecutor::stepSlowedZCompensation()'
        assert calls[0]['start']==complete and calls[0]['cycles']==372
        assert sum(x.get('insideWait',x.get('cycles')) for x in timeline)==selection-complete
        rows.append(dict(board=board,sha=SHA,complete=complete,priorCli=hex(cli),selection=selection,
                         slot=hex(slot),read=ref['read'],slack=ref['slack'],timeline=timeline,
                         callsWithinTimer1=calls,scope='prefix only; CALL costs include descendants',
                         releaseProof=False))
        return ref

    rows=[]
    def prefix_only(replay):
        refs=orders(replay)
        assert len(refs)==len(rows)>0
        raise PrefixComplete

    with patch.multiple(lf,SHA=SHA,DIGEST=ZIP,EXPECTED={},first_read=cause,replay_store_orders=prefix_only), \
         patch.object(NestedE,'boundary',observe):
        try:
            lf.run(Path(source),Path(archive),board,16)
        except PrefixComplete:
            for row in rows:
                print('CAUSE',json.dumps(row,sort_keys=True),flush=True)
            return
    raise AssertionError('no prefix measured')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(*sys.argv[1:])
