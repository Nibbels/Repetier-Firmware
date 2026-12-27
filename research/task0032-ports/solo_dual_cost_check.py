"""Charge foreground instructions once, including work between successive G1 commands."""
from bisect import bisect_left
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
import edge_floor
from solo_dual_join_check import observe, trials, TRACES
from solo_joint_cpu import partition
from solo_queue_reserve import clocks, queue
from solo_rate_check import cfg

TEXT=(247316,'a69f29cb84c19eaafae2ffcfef81fc9288afd8e14cf1d705b13ce4eb76c8079a')
ROUTINES={0x9df2:'periodic',0x70d2:'thermal',0x7442:'Z',0x9034:'strain',
          0x3338e:'features',0xf182:'emergency',0x1037c:'serial',0xf4ac:'frame',
          0x26c88:'destination',0x17606:'extruder',0x20144:'geometry',0x20e7c:'checked'}
DISPATCH=0x341e8
PREP=0x20e7c


def profile(d,p,ins):
    fg=p['foreground']
    split=p['split']
    rows=p['rows']
    assert p['index']==d['index'] and split==147950015
    pubs=[t for t,q,b,_ in d['queue'] if b>q][:2]
    cuts=[t for t,q,b,_ in d['queue'] if b<q][1:3]
    assert fg[0][0]<d['start']<pubs[-1]<fg[-1][0]
    # The common snapshot is inside an ISR. Once it returns, every
    # instruction up to the second publication must have an owner.
    first=fg[0][0]
    assert clocks(rows,split,first)[0]==0
    pieces=iter(partition(rows,first,pubs[1]))
    a,b,v=next(pieces)
    assert a==first and v==0
    totals=[0]
    calls=[]
    stack=[]
    pre=[]
    commands=[]
    for (t,pc),(after,dst) in zip(fg,fg[1:]):
        if t>=pubs[1]:
            break
        if t>=b:
            a,b,v=next(pieces)
            while v:
                a,b,v=next(pieces)
            assert t==a
        assert t==a and t<after
        size,op,arg=ins[pc]
        cost=(1 if op in ('clt','set','wdr') else 2 if op in ('muls','mulsu')
              else edge_floor.clocks(ins,pc,dst))
        a+=cost
        assert a<=b and (a==after or a==b)
        totals.append(totals[-1]+cost)
        if pc==PREP:
            pre.append(t)
        if pc==DISPATCH:
            commands.append(t)
        # Annotate real calls only. RCALL .+0 allocates stack bytes.
        if op in ('call','rcall') and dst!=pc+size:
            assert cfg.target(arg)==dst
            stack.append((t,pc+size,dst,totals[-2]))
        if op=='ret' and stack:
            at,ret,target,begin=stack.pop()
            assert dst==ret
            if target in ROUTINES:
                calls.append((at,after,ROUTINES[target],totals[-1]-begin))
    assert a==b==pubs[1] and next(pieces,None) is None
    assert commands==d['commands'][:2] and len(pre)==2
    assert totals[-1]==clocks(rows,first,pubs[1])[0]
    def own(x,y):
        if x==y:
            return 0
        return clocks(rows,x,y)[0] if x<y else -clocks(rows,y,x)[0]
    def check_pc(t,pc):
        k=bisect_left(fg,[t])
        assert fg[k]==[t,pc]
        return totals[k]
    result=[]
    for j,outcome in enumerate(observe(d)[0]):
        cut=cuts[j]
        cmd=commands[j]
        pub=pubs[j]
        reads=d['reads'][21+22*j]
        start=max(reads[0],pubs[0]) if j else reads[0]
        gates=d['second' if j else 'probes']
        first_guard=gates[0][0]
        choice=first_guard if outcome=='first' else gates[2][0]
        assert start<cmd<pre[j]<first_guard<=choice<pub
        assert (first_guard<cut)==(outcome!='first')
        assert (choice<cut)==(outcome=='join')
        # If both decisions precede the end of capture, retirement can
        # be later. Report only the observed lower bound on positive slack.
        clipped=cut>pubs[1]
        if clipped:
            assert outcome=='join'
            cut=pubs[1]
        else:
            irq,=[r[1] for r in rows['17'] if r[1]<cut<r[-1]]
            assert own(irq,cut)==0
        for t,_,pc,*_ in gates:
            check_pc(t,pc)
        assert check_pc(pub,0x1707a)-check_pc(cmd,DISPATCH)==own(cmd,pub)
        selected=Counter()
        for u,w,name,value in calls:
            if start<=u<w<=pub:
                selected[name]+=value
        assert selected['checked']>0
        stat=dict(index=d['index'],n=j+238,result=outcome,clipped=clipped,dispatch=own(cmd,cut),
                  fromWire=own(start,cut),wait=own(start,cmd),toPrepare=own(cmd,pre[j]),
                  toFirst=own(cmd,first_guard),pair=own(first_guard,choice),
                  spare=own(choice,cut),tail=own(choice,pub),calls=dict(selected))
        assert stat['dispatch']-stat['toFirst']-stat['pair']==stat['spare']
        assert stat['fromWire']-stat['wait']==stat['dispatch']
        result.append(stat)
    return result


def baseline(d,p,reference):
    raw=reference.read_bytes()
    assert sha256(raw).hexdigest()==TRACES[4400000]
    full=json.loads(raw)
    _,pubs,end,drained=queue(full)
    split=p['split']
    assert not drained
    assert [n for n in end if end[n]>split and pubs[n] and pubs[n][0]<split]==list(range(234,238))
    assert d['queue']==[r for r in full['depths'] if split<r[0]<d['slots'][-1]]
    assert p['rows']=={k:[r for r in items if r[1]<pubs[239][0] and r[-1]>split]
                       for k,items in full['rows'].items()}


def load(objdump,root):
    with patch.dict(cfg.TEXT,{1:TEXT}):
        return cfg.read(objdump,root,1)


def report(stats):
    for n in (238,239):
        subset=[r for r in stats if r['n']==n]
        print('CONTROL',subset[0])
        for outcome in ('join','second','first'):
            part=[r for r in subset if r['result']==outcome]
            if not part:
                continue
            fields=('dispatch','fromWire','wait','toPrepare','toFirst','pair','spare','tail')
            print(n,outcome,len(part),{k:(min(z[k] for z in part),max(z[k] for z in part)) for k in fields})
        other=[r for r in subset if r['pair']]
        if other:
            costs=[r['pair'] for r in other]
            print(n,'pair costs',Counter(costs),'first unreachable at wire',sum(r['fromWire']<r['toFirst'] for r in subset),
                  'before min pair',sum(r['fromWire']<r['toFirst']+min(costs) for r in subset))
        print('periodic',Counter((r['result'],r['calls'].get('thermal',0)>0) for r in subset))


def main(objdump,root,stop,dual,prev,folder):
    ins=load(objdump,root)
    assert sha256((folder/'control.json').read_bytes()).hexdigest()==TRACES[8000000]
    stats=[]
    h=sha256()
    with (folder/'grid.jsonl').open('rb') as f:
        for d,line in zip(trials(dual,prev),f,strict=True):
            p=json.loads(line)
            h.update(line)
            if not d['index']:
                baseline(d,p,stop)
            stats.extend(profile(d,p,ins))
    assert h.hexdigest()=='86c0157b04a603159c11f0e6c0cbe26fe62aefb97004dc339637a5d3e44a9a57'
    assert len(stats)==302
    assert [r['spare'] for r in stats[:2]]==[-6430,-6489]
    assert [r['wait'] for r in stats[:2]]==[6117,29536]
    assert stats[0]['fromWire']==19990 and stats[1]['fromWire']==43318
    assert stats[1]['calls']['periodic']==23302
    assert stats[1]['calls']['thermal']==12008 and stats[1]['calls']['Z']==4069
    for j,cost in enumerate((4668,4426)):
        cases=stats[j::2]
        assert sum(r['result']=='second' for r in cases)==29
        assert {r['pair'] for r in cases if r['result']!='first'}=={cost}
        assert all((r['spare']>0)==(r['result']=='join') for r in cases)
        assert not any(r['clipped'] and r['result']!='join' for r in cases)
        print(j+238,'lower bounds',sum(r['clipped'] for r in cases),
              'late dispatch',sum(r['dispatch']<0 for r in cases),
              'periodic temperature',sum('thermal' in r['calls'] for r in cases))
    report(stats)
    print('302 decisions, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:
        raise SystemExit('Supply OBJDUMP reference-build stop275.json dual join costs')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
