"""Profile the maintained V1 bridge without altering its inputs, CPU or gates.

Same four positional arguments. To compare a different canonical artifact
set both TARGET_SHA and ZIP_SHA. Keep the unmodified V1 trace as a control.
Costs are observed disjoint foreground and interrupt cycles, not deadlines.
"""
from bisect import bisect_right
from collections import Counter, defaultdict
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch

import g1_stream_linked as stream
from g1_helper_profile import direct_target


class Passive(stream.Foreground):
    """Observe direct unregistered helpers below the deepest named G1 scope."""
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        self.sites={pc for pc,v in self.c.img.code.items() if v[1] in ('call','rcall')}
        self.calls_seen=[]
        self.child=None

    def boundary(self,pc):
        # A suspended instruction doesn't count. Never change AVR state.
        super().boundary(pc)
        c=self.c
        if self.child is not None:
            row=self.child
            if 'entry' not in row:
                assert pc==row['target'] and c.sp+3==row['sp']
                assert tuple(c.return_stack)==row['frames']+(row['ret'],)
                row['entry']=self.clock.now()
            if pc!=row['ret'] or len(c.return_stack)!=len(row['frames']):
                return
            assert tuple(c.return_stack)==row['frames'] and c.sp==row['sp']
            row['end']=self.clock.now()
            self.child=None
        if pc not in self.sites or not self.active:
            return
        top=self.active[-1]
        if len(c.return_stack)!=top['depth']+1:
            return
        if 'planner' not in top and top.get('command',{}).get('kind')!='execute':
            return
        target=direct_target(c.img,pc)
        if target is None or target in self.calls:
            return
        tag=c.img.labels.get(target,hex(target)).replace('(anonymous namespace)::','').split('(')[0].split('.lto_priv')[0] or hex(target)
        self.child=dict(parent=top['start'],tag=tag,target=target,ret=pc+c.img.code[pc][0],
                        sp=c.sp,frames=tuple(c.return_stack),start=self.clock.now(),site=pc)
        self.calls_seen.append(self.child)

    def report(self):
        result=super().report()
        assert self.child is None
        result['directHelpers']=self.calls_seen
        return result


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    spec=importlib.util.spec_from_file_location('server_xef',Path(__file__).with_name('task0032-v1-bridge.py'))
    bridge=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=bridge
    spec.loader.exec_module(bridge)
    if 'TARGET_SHA' in os.environ or 'ZIP_SHA' in os.environ:
        bridge.SHA=os.environ['TARGET_SHA']
        bridge.ARCHIVE=os.environ['ZIP_SHA']
        assert re.fullmatch('[a-f0-9]{40}',bridge.SHA) and re.fullmatch('[a-f0-9]{64}',bridge.ARCHIVE)
    source,zipname,board,mode=sys.argv[1:]
    trial=stream.trial
    def measured(*args,**kw):
        if (board,mode)==('RF2000v2','short') and bridge.SHA=='c5f5557511e0f4df8b2e9f44a3cc1340b9c95ef5':
            baseline=stream.make_manifest
            def exact_one(initial,case):
                manifest,specs=baseline(initial,case)
                f32=stream.f32
                assert len(specs)==48 and initial['stepsPerMm'][3]==256
                x=initial['moveTargetFloats'][0]
                assert x==f32(1438/f32(152.38))
                for i,spec in enumerate(specs):
                    assert spec['line']==166+i and spec['requestedESteps']==1
                    end=(152+i)/16
                    raw=f32(f32(end-x)*f32(152.38))
                    dist=spec['primarySteps']
                    assert dist in (9,10) and spec['leadGain']==(145 if dist==9 else 131)
                    assert .01*raw<abs(dist-raw)<1 and abs(dist-raw)<=.125*raw
                    spec['leadGain']=int(f32(f32(1/raw)*f32(20*f32(65.536))))
                    assert spec['leadGain']==(136 if i==0 else 137)
                    x=end
                return manifest,specs
            with patch.object(stream,'make_manifest',exact_one):
                row=trial(*args,**kw)
        else:
            row=trial(*args,**kw)
        print('PROFILE',json.dumps(profile(row,mode,bridge.SHA),sort_keys=True),flush=True)
        return row
    with patch.multiple(stream,Foreground=Passive,trial=measured):
        bridge.run(Path(source),Path(zipname),board)


def profile(row,mode,sha):
    base=row['observedCostPartition']
    fg=row['actualForeground']
    commands=row['actualCommands']['executions']
    calls=row['actualPlanner']['completedCalls']
    slices=fg['foregroundSlices']
    assert all(a<=b for a,b in slices) and all(x[1]<=y[0] for x,y in zip(slices,slices[1:]))
    ends=[]
    totals=[0]
    for a,b in slices:
        totals.append(totals[-1]+b-a)
        ends.append(b)
    assert totals[-1]==fg['ownCycles']

    def cpu(t):
        k=bisect_right(ends,t)
        return totals[k]+(max(0,t-slices[k][0]) if k<len(ends) else 0)

    def partition(end):
        start=base['firstWireStart']
        def own(x):
            return max(0,cpu(min(x['end'],end))-cpu(max(x['start'],start)))
        def span(x):
            return max(0,min(x['end'],end)-max(x['start'],start))

        # Clip each actual child independently, including a partial
        # command at ACK time. Named parents exclude named children.
        nodes=[(v['start'],-v['end'],'executeGCode',v['decoded']['line'],v) for v in commands]
        for v in calls:
            assert v['callerRestored'] and cpu(v['end'])-cpu(v['start'])==v['ownBodyCycles']
            nodes.append((v['start'],-v['end'],v['kind'][:-1].split('::')[-1],v['line'],v))
        assert len({v[0] for v in nodes})==len(nodes)
        stack=[]
        buckets={}
        counts=Counter()
        for a,b,tag,line,v in sorted(nodes):
            while stack and stack[-1]['end']<=a:
                stack.pop()
            cost=own(v)
            if stack:
                assert stack[-1]['end']>=-b and stack[-1]['line']==line
                buckets[stack[-1]['start']][1]-=cost
            else:
                assert tag=='executeGCode'
            stack.append(dict(start=a,end=-b,line=line))
            buckets[a]=[tag,cost,-b]
            if cost:
                counts[tag]+=1
        g1=Counter()
        for tag,cost,_ in buckets.values():
            assert cost>=0
            g1[tag]+=cost
        assert sum(g1.values())==sum(map(own,commands))

        # Helper work is a subset of its named parent, inclusive of the
        # direct CALL, RET and any unregistered descendants. Never add it
        # to the parent. Interrupt time is removed from every level.
        helpers=defaultdict(Counter)
        hit=defaultdict(Counter)
        last=0
        for v in fg['directHelpers']:
            tag,_,limit=buckets[v['parent']]
            assert last<=v['start']<v['entry']<v['end']<=limit
            last=v['end']
            val=own(v)
            if val:
                helpers[tag][v['tag']]+=val
                hit[tag][v['tag']]+=1
        assert all(sum(h.values())<=g1[tag] for tag,h in helpers.items())

        # Timer1 owns the outermost span. Remove every nested invocation
        # from its cost, including carry and partial invocations.
        irq,entries,nested=Counter(),Counter(),Counter()
        outer=None
        last=0
        for v in sorted(row['irqSpans'],key=lambda x:x['start']):
            a,b,k=v['start'],v['end'],v['vector']
            val=span(v)
            if v['nested']:
                assert outer and outer['vector']==17 and k!=17
                assert last<=a<b<=outer['end']
                last=b
                irq[17]-=val
                nested[k]+=int(val!=0)
            else:
                assert not outer or outer['end']<=a
                outer=v
                last=a
            irq[k]+=val
            entries[k]+=int(val!=0)
        foreground=cpu(end)-cpu(start)
        assert min(irq.values())>=0 and sum(irq.values())+foreground==end-start
        return dict(elapsed=end-start,otherForeground=foreground-sum(g1.values()),
                    g1=g1,callCount=counts,irq=irq,intersectingVectors=entries,nested=nested,
                    helperWithinG1=helpers,helperCount=hit)

    ack=partition(base['lastAckReceived'])
    dispatch=partition(row['lastCommandExecutionCycle'])
    costs=base['exclusiveObservedCycles']
    assert ack['elapsed']==sum(costs.values())
    assert sum(ack['g1'].values())==costs['g1Execution'] and sum(ack['irq'].values())==costs['irq']
    assert sum(dispatch['g1'].values())==sum(v['ownCycles'] for v in row['commandExecutionCosts'])
    assert dispatch['callCount']['executeGCode']==dispatch['callCount']['prepareCheckedMove']==48
    for key in ('helperWithinG1','helperCount'):
        del dispatch[key]
    return dict(board=row['board'],mode=mode,target=sha,wire=row['inputFrameSha256'],
                txOrder=(row['actualTx'].get('emptyCompletionStore') or {}).get('order'),
                throughAck=ack,throughDispatch=dispatch,allThroughAck=costs,releaseProof=False)


if __name__=='__main__':
    main()
