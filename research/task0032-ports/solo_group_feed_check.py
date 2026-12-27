"""Reconcile the 1b four-pause experiment independently of #2995 clocks."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from statistics import mean, pstdev
from pathlib import Path
import sys
import solo_endpoint_print_check as printed
from solo_group_long_check import Clock, timeline, inspect as inspect_long


def inspect(d,ms,ref,*,publish=0x1707a,retire=0x28484):
    assert d['mode']=='binary' and d['ms']==ms and d['adc13']==107 and not d['adcLost']
    assert d['external']==sha256(printed.base.external_mesh(False)).hexdigest()
    assert d['bank']=='4b7fb463be1148982a62de1717ec361c008ea4fb8aff7f8fe9a7791d08506499'
    assert 'T:190.0 /210' in d['tx'] and 'TargetExtr0:0\r\n' in d['tx']
    raw=d['before']
    assert d['packets'][223][1]==raw+ms*16000 and ref['packets'][223][1]==raw
    assert d['packets'][:223]==ref['packets'][:223]
    assert d['acknowledgements'][:219]==ref['acknowledgements'][:219]
    assert all(d[k]==ref[k] for k in ('sender','external','bank','switches'))
    for k in ('reads','pulses','extruder','controls','x4','grants','depths'):
        assert [x for x in d[k] if x[0]<raw]==[x for x in ref[k] if x[0]<raw]
    rx=printed.wire(d,True,pause=ms*16000)
    assert len(d['reads'])==5734 and rx<1280
    ovf=printed.base.clocks(d)
    nested,hits=printed.nested_tx(d)
    times,xyz=printed.base.path(d,print_count=266)
    et,net,width=printed.motor(d)
    cmd=d['commands']
    assert width==31 and times[-1]<cmd[264] and et[-1]<cmd[264]
    assert d['grants'] and cmd[1]<d['x4'][0][0]<d['x4'][-1][0]
    assert len(cmd)==266 and cmd[263]<times[-1] and cmd[263]<et[-1]
    assert d['checkpoints'][6][2:]==[1432,0,256,0,0]
    assert d['rows']['21'][-1][-1]<cmd[264]
    assert 'Error:' not in d['tx'] and d['tx'].count('X:51.20 Y:0.00 Z:0.20 E:3.20\r\n')==1
    assert d['x4'][0][1] and not d['x4'][-1][1] and not d['leaseMask'][-1][1]
    assert [v for _,v in d['x44']]==[True]
    for i,(t,row) in enumerate(zip(cmd,d['checkpoints'],strict=True),1):
        j=bisect_right(et,t)
        assert row==[i,t,*xyz[bisect_right(times,t)],net[j],j]
    assert d['checkpoints'][264][2:]==[7802,0,254,896,len(et)]
    assert d['states'][-1]['z']==[254,256,0,-2,-2] and d['states'][-1]['cmp']
    x=[(t,s) for t,a,s,r,p,n in d['pulses'] if t>cmd[7] and a==0 and r]
    assert [s for t,s in x]==[False]*1402+[True]*7772
    pos=[t for t,s in x]
    # Match the two linked queue writes to physical progress. A repeated
    # move shares the previous entry. Warmup publications do not move X.
    stamps=d['depths']
    depth=last=0
    pubs={n:[] for n in range(15,271)}
    pop=[]
    for t,old,new,pc in stamps:
        assert t>last and old==depth and 0<=new<=40 and abs(new-old)==1
        if new>old:
            assert pc==publish
            pubs[bisect_right(cmd,t)+7].append(t)
        else:
            assert pc==retire
            pop.append((t,new))
        last,depth=t,new
    assert not depth and max(r[2] for r in stamps)==d['sampledDepth']==40
    plan=[]
    warm=[]
    repeated=[]
    for n,at in pubs.items():
        assert len(at) in (0,1,5)
        if not at:
            assert plan and plan[-1][0]==n-1 and n-1 not in repeated
            plan[-1]=(n,plan[-1][1])
            repeated.append(n)
        else:
            if len(at)==5:
                warm.append(n)
                plan.extend((None,t) for t in at[:-1])
            plan.append((n,at[-1]))
    end={}
    empty=[]
    rises=0
    for (n,at),(t,left) in zip(plan,pop,strict=True):
        assert at<t
        if n is not None:
            rises=1402+int(152.38*(n-14)/5+.5)-30
            end[n]=t
        assert bisect_right(pos,t)==rises
        if not left:
            assert n is not None
            empty.append(n)
    assert empty[-1]==270 and warm==[15]+[n+1 for n in empty[:-1]]
    j=bisect_right(pos,end[237])
    assert j==1402+6796-30 and pos[j-1]<end[237]<pos[j]
    assert d['packets'][223][2]<pubs[238][-1]<pos[j]
    low=min([next(new for t,old,new,pc in reversed(stamps) if t<=raw)]+
            [new for t,old,new,pc in stamps if raw<t<pubs[238][-1]])
    cut=pos[1433:-31]
    assert len(cut)==7710
    ticks=timeline(d,cut[0],cut[-1])
    # Varying step counts: use the actual first X edge of N and N+8.
    starts=[1402+int(152.38*(n-15)/5+.5)-30 for n in range(17,270)]
    assert starts[0]==1433 and pos[starts[-1]]<=cut[-1]
    speeds=[(b-a)*16e6/152.38/(pos[b]-pos[a]) for a,b in zip(starts,starts[8:])]
    assert len(speeds)==245
    return dict(full=pos[-1]-pos[0],dispatch=cmd[264]-cmd[7],
                early=cut[0]-pos[0],late=pos[-1]-cut[-1],
                cv=round(100*pstdev(speeds)/mean(speeds),4),
                maxGap=max(b-a for a,b in zip(cut,cut[1:])),pause=ms,rx=rx,overflow=ovf,nested=len(nested),overlaps=len(hits),
                gap=pos[j]-pos[j-1],idle=max(0,pubs[238][0]-end[237]),low=low,
                reverse=Counter(s for t,s,r,n in d['extruder'] if r)[-1],
                empty=empty[:-1],repeated=repeated,settled=cmd[264]-max(times[-1],et[-1]),
                **ticks)


def decisions(d,long=False):
    """Charge just the condition and subtraction up to the shared ADD."""
    clock=Clock(d['rows'])
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    assert len(x)==(12191 if long else 9174)
    start,end=(x[1000],x[-1001]) if long else (x[1433],x[-32])
    edges={clock.irq(t):t for t in x}
    assert len(edges)==len(x)
    paid=[]
    counts=Counter()
    charges=Counter()
    hits=Counter()
    delays=[]
    path=[]
    last=-1
    for t,pc,period in d['decisions']:
        assert t>last
        last=t
        path.append(pc)
        if pc==0x2dc5e:
            begin=t
            delay=period
        assert period==delay and delay>0
        if pc!=0x2dc8a:
            continue
        assert path[:-1]==[0x2dc5e,0x2dc62,0x2dc66,0x2dc7e,0x2dc94][:len(path)-1]
        assert len(path) in (2,3,4,6)
        if len(path)>=4:
            assert (1024<=delay<=1280)==(len(path)==6)
        charge=clock.own(begin,t)
        assert charge=={2:3,3:5,4:17,6:31}[len(path)],(path,charge)
        path=[]
        if x[0]<=begin<x[-1]:
            edge=edges[clock.irq(begin)]
            assert edge<begin<t<=x[-1] and clock.irq(t)==clock.irq(begin)
            window='early' if edge<start else 'middle' if edge<end else 'late'
            counts[window]+=1
            charges[window]+=charge
            if charge==31:
                hits[window]+=1
                paid.append((bisect_right(x,edge),delay))
            if window=='middle':
                delays.append(delay)
    assert not path and delays
    assert paid
    if not long:
        assert paid==[(n,1072) for n in range(490,913)]
    else:
        assert hits['middle']==10190
        assert all(p==1072 for _,p in paid)
    return dict(first=paid[0][0],last=paid[-1][0],checks=counts,cost=charges,adjustments=hits,period=[min(delays),max(delays)])


def price(d,trial):
    core=inspect_long(d)['core']
    clock=Clock(d['rows'])
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r][1000:-1000]
    assert len(x)==10191
    tails=[]
    entries=[]
    between=[]
    for a,b in zip(x,x[1:]):
        i=clock.irq(a)
        assert clock.irq(b)==i+1
        tails.append(clock.own(a,clock.calls[i][-1]))
        entries.append(clock.own(clock.begin[i+1],b))
        between.append(clock.begin[i+1]-clock.calls[i][-1])
    own=list(map(sum,zip(tails,entries)))
    assert sum(own)==core['own'] and min(between)>=0
    assert (min(tails),min(entries),min(own),sum(own))==(
        (674,590,1264,12984340) if trial else (639,590,1229,12627262))
    return dict(tail=sum(tails),entry=sum(entries),own=min(own),minGap=min(between),
                frequent=Counter(own).most_common(3),over=sum(own)-1072*10190)


def negatives(d,reference):
    # The broken fields are checked by the measurement itself, before
    # comparing totals. Use an independent zero-pause history.
    def motion():
        inspect(d,500,reference)
    def branch():
        decisions(d)
    cut=d['before']
    take=lambda k: next(r for r in d[k] if r[0]>cut)
    probe=next(i for i,row in enumerate(d['decisions']) if row[1]==0x2dc94)
    cases=[
        (take('reads'),1,1280,motion),
        (d['packets'][223],1,1,motion),
        (d['acknowledgements'][223],0,1,motion),
        (take('depths'),3,2,motion),
        (take('depths'),2,3,motion),
        (take('extruder'),1,2,motion),
        (d['checkpoints'][264],5,1,motion),
        (d['commands'],264,1,motion),
        (d['decisions'][probe],1,2,branch),
        (d['decisions'][probe],2,1,branch),
        (d['decisions'][probe+1],0,1,branch)]
    for row,column,delta,check in cases:
        previous=row[column]
        row[column]+=delta
        try:
            check()
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged trace',column,previous,delta))
        finally:
            row[column]=previous
    print('CONTROLS',len(cases))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7 or sys.argv[1] not in ('base','trial'):
        raise SystemExit('Supply base|trial, matching 80 mm, then traces 0,200,275,500')
    trial=sys.argv[1]=='trial'
    sustained=json.loads(Path(sys.argv[2]).read_bytes())
    print('LONG',price(sustained,trial),decisions(sustained,True) if trial else '',flush=True)
    ref=json.loads(Path(sys.argv[3]).read_bytes())
    for ms,name in zip((0,200,275,500),sys.argv[3:],strict=True):
        d=json.loads(Path(name).read_bytes())
        out=inspect(d,ms,ref)
        if trial:
            out.update(decisions(d))
        assert out['empty']==([237] if ms==500 else [])
        assert out['repeated']==([57,141,223,265] if trial else [57,223,265])
        totals=((26682154,9),(27468829,9),(28250696,21),(31543877,17)) if trial else (
            (26566895,7),(27324774,7),(28094749,20),(31342910,15))
        assert (out['time'],out['reverse'])==totals[(0,200,275,500).index(ms)]
        assert out['full']==out['early']+out['time']+out['late']
        print(json.dumps(out),flush=True)
    if trial:
        negatives(d,ref)
