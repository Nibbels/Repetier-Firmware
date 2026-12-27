"""Cross-check finite first-arrival and nested TX replays against #2995."""
from bisect import bisect_left, bisect_right
from collections import Counter
from functools import partial
import json
from pathlib import Path
import sys

import solo_endpoint_pause_check as pauses
from solo_timer_entries import entries, bypass
from solo_tx_queue import edges, extend, phase, SIX


def tables(result,g,root,ins,irq,gate,prior,passed):
    current=edges.prefixes(g,ins,irq,prior,gate,refine=partial(extend,{}))
    assert len(current)==4038 and current.keys()==prior.keys()
    for pc,t in current.items():
        result[pc]=None if pc in passed else phase.dynamic(t,phase.LATCHED,phase=True)[0]
    assert {pc for pc,m in result.items() if m==0}==set(SIX)
    assert sum(m==phase.FULL for m in result.values())==91


def read(path):
    return json.loads(path.read_bytes())


def grant(d,i):
    packet,pos=divmod(i-68,22)
    if not 0<=packet<256:
        return None
    if packet<5:
        return d['packets'][0][1]+640*(i-67)
    return d['acknowledgements'][packet-5][1]+(2+pos)*640


def opportunities(d,s):
    # Reconstruct the union of possible completion dates for the *next*
    # octet between consecutive real RX selections. No instruction loop here.
    t0,end=s['origin'],s['last']
    reads=d['reads']
    assert len(reads)==len(s['rx'])==s['status']==5734
    tx=[t for _,t,_ in d['rows']['26'] if t0<t<=end]
    assert tx==[t for n,prev,t in s['picks']]
    assert s['stores']>0
    idle=credited=waiting=0
    floor=t0+1
    for i,((due,r,_),(a,t,exit_at),(j,prev,selected)) in enumerate(
            zip(reads,d['rows']['25'],s['rx'],strict=True)):
        assert i==j and due==a and t==selected and t+33==r and t+82==exit_at
        assert t0<=prev<t<=end and due<=t and r-due<1280
        if due<=prev:
            assert i>0 and prev==s['rx'][i-1][-1] and due<floor
        idle+=max(0,t-floor+1)
        waiting+=due<floor
        g=grant(d,i)
        if g is not None:
            assert g<=due
            credited+=max(0,t-max(g,floor)+1)
        floor=max(due+640,r+1)
    idle+=max(0,end-floor+1)
    totals=[]
    for name,size,key in [('raw',end-t0,'all'),('eligible',idle,'idle'),('credit',credited,'v2')]:
        h=s[name]
        assert len(h)==4096 and all(type(n) is int and n>=0 for n in h)
        assert sum(h)==sum(s['raw']) and sum(i*n for i,n in enumerate(h))==size
        longest=max(i for i,n in enumerate(h) if n)
        best=max(v for k,v in s['maxima'].items() if k.endswith('-'+key))
        assert longest==best[0] and longest+32<1280
        totals.append((size,longest+32))
    assert len(s['wide'])==sum(s['raw'][1200:])
    print('OPPORTUNITIES',d['ms'],t0,end,waiting,totals,s['maxima']['print-v2'])
    return totals


def cuts(d,seen,masks):
    ends=[due for due,_,_ in d['reads']]
    tx={t:e for _,t,e in d['rows']['26']}
    for t,pc,o,c,a in d['nested']:
        i=bisect_left(ends,t)
        first=max(t+1,ends[i-1]+640 if i else 0)
        g=grant(d,i)
        start=max(first,g) if g is not None else tx[t]+1
        mask=masks[pc]
        if t<d['rows']['22'][0][0]:
            group='init'
        else:
            assert c-t==1+(o-t+63)%4096
            group=('base' if mask is None else 'full' if mask==phase.FULL else
                   'six' if not mask else 'in' if mask>>(o-t-1)&1 else 'out')
        row=(pc,i,first,tx[t],start,group,o,c,a)
        assert seen.setdefault(t,row)==row


def audit(windows,seen):
    assert [r[0] for r in windows]==sorted(seen) and len(seen)==1128
    groups=Counter()
    shifts=Counter()
    passed=Counter()
    tails=Counter()
    ages=Counter()
    packet_ages=Counter()
    lengths=Counter()
    peak=[]
    for t,pc,i,first,end,chains,packets in windows:
        p,j,f,e,initial,group,*_=seen[t]
        assert (pc,i,first,end)==(p,j,f,e)
        assert len(chains)==max(0,end-first+1) and len(packets)==max(0,end-initial+1)
        groups[group]+=1
        shifts[group]+=len(chains)
        if packets:
            passed[group]+=len(packets)
            tails[i]+=len(packets)
        for offset,chain in enumerate(chains,first):
            assert 0<len(chain)<8
            lengths[len(chain)]+=1
            for k,(age,done) in enumerate(chain):
                assert 33<=age<1280 and done==age+49
                assert (done<640)==(k==len(chain)-1)
                ages[age]+=1
                peak=max(peak,[age,t,offset,k,pc,i])
        for offset,packet in enumerate(packets,initial):
            assert len(packet)==22-(i-68)%22
            head=chains[offset-first]
            assert packet[:len(head)]==head
            for age,done in packet:
                assert 33<=age<1280 and done==age+49
                packet_ages[age]+=1
    print('GROUPS',groups,shifts,passed,tails)
    print('PROBES',lengths,sum(ages.values()),peak,sum(packet_ages.values()),max(packet_ages))
    assert sum(shifts.values())==80450 and tails=={4974:862,5027:73,5028:73}
    assert passed=={'base':651,'full':148,'in':209} and sum(packet_ages.values())==20789


    assert groups==dict(base=631,full=110,init=2,six=36,out=65,**{'in':284})
    assert lengths=={1:80033,2:417} and max(ages)==681 and max(packet_ages)==608
    assert sum(bool(row[-1]) for row in windows)==14


def queue_overlap(d):
    # If completion is no later than the previous read, at most two
    # bytes have arrived. Moving the second one later within that range
    # cannot change vector selection or the error-free previous UDR value.
    extra=0
    worst=0
    for i,((a,u,_),(b,v,_)) in enumerate(zip(d['reads'],d['reads'][1:]),1):
        if u<a+640:
            continue
        assert b==a+640 and b<=u<v and v-b<640
        if 68<=i<5700:
            assert grant(d,i)<=b
            extra+=u-b+1
            worst=max(worst,v-b)
    assert worst==362 and extra=={0:1126,200:1075,275:1015,500:1015}[d['ms']]
    return extra


def follow(d,s,rows):
    # The longest ordinary RX path costs 82 clocks. If t-d<558
    # the handler has already returned before d+640.
    h=s['credit']
    actual=Counter()
    lengths=Counter()
    ages=Counter()
    total=0
    across=0
    last=0
    for prev,t,i,first,chains in rows:
        a,u,_=d['reads'][i-1]
        assert last<=prev<t and 68<=i<5700
        assert first==max(prev+1,a+640,u+1,grant(d,i))
        assert u<t<=d['rows']['25'][i][1]
        last=t
        actual[t-first+1]+=1
        assert len(chains)==t-557-first>0
        for x,chain in enumerate(chains,first):
            assert 2<=len(chain)<8 and chain[0]==[t+33-x,t+82-x]
            lengths[len(chain)]+=1
            across+=int((i-68)%22+len(chain)>22)
            for k,(age,done) in enumerate(chain):
                assert 33<=age<1280 and done==age+49
                assert (done<640)==(k==len(chain)-1)
                if k:
                    ages[age]+=1
        total+=len(chains)
    assert across==0
    assert actual=={i:h[i] for i in range(559,len(h)) if h[i]}
    assert total==sum((i-558)*h[i] for i in range(559,len(h)))
    print('FOLLOWED',d['ms'],len(rows),total,lengths,sum(ages.values()),max(ages),across)


def peak(d,s,shifted,ages):
    label=d['ms']
    size,prev,t,_,_,_,i=s['maxima']['print-v2']
    assert i==4974 and label in (200,275)
    assert size==t-prev==len(ages)
    assert [row[0] for row in ages]==list(range(t-prev+32,32,-1))
    assert all(len(row)==22 and all(33<=v<1280 for v in row) for row in ages)
    q=shifted
    assert q['ms'] is None and q['before']==d['before']
    delta=q['pauseTicks']
    assert delta==prev+1-640-d['before']
    assert q['packets'][223][1]==prev+1-640
    assert q['reads'][:i]==d['reads'][:i]
    assert q['packets'][:223]==d['packets'][:223]
    assert q['acknowledgements'][:223]==d['acknowledgements'][:223]
    for key in ('pulses','controls','extruder','grants','depths','nested'):
        assert [x for x in q[key] if x[0]<=prev]==[x for x in d[key] if x[0]<=prev]
    assert ages[0]==[u-a for a,u,_ in q['reads'][i:i+22]]
    assert all(q[k]==d[k] for k in ('sender','external','bank','switches','mode','adc13','x44'))
    assert q['adc13']==107 and not q['adcLost'] and q['mode']=='binary'
    c=pauses.print_check
    age=c.wire(q,True,pause=delta)
    ovf=c.base.clocks(q)
    times,positions=c.base.path(q,print_count=266)
    et,steps,width=c.motor(q)
    c.nested_tx(q)
    assert 'Error:' not in q['tx'] and q['tx'].count('X:51.20 Y:0.00 Z:0.20 E:3.20\r\n')==1
    assert q['x4'][0][1] and not q['x4'][-1][1] and q['leaseMask'][-1][1]==0
    assert q['commands'][1]<q['x4'][0][0]<q['x4'][-1][0]
    assert len(q['checkpoints'])==266 and positions[-1]==[7802,0,254] and steps[-1]==896 and width==31
    for j,u in enumerate(q['commands']):
        count=bisect_right(et,u)
        assert q['checkpoints'][j]==[j+1,u,*positions[bisect_right(times,u)],steps[count],count]
    assert q['checkpoints'][264][2:]==[7802,0,254,896,len(et)]
    assert q['states'][-1]['z']==[254,256,0,-2,-2] and q['states'][-1]['cmp']
    after=q['commands'][264]
    assert max(times[-1],et[-1])<after
    z=max(a for a,axis,_,rise,*_ in q['pulses'] if axis==2 and rise)
    assert not any(x["terminal"] for x in q["states"])
    service=entries(q['rows'],306)
    print('PEAK',label,delta,max(map(max,ages)),age,ovf,after-z,after-et[-2],len(et)//2,service)


def reject(call,*changes):
    for obj,key,value in changes:
        old=obj[key]
        assert old!=value
        obj[key]=value
        try:
            call()
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted damaged trace',key))
        finally:
            obj[key]=old
    return len(changes)


def count(d,expected,groups):
    # The T1/foreground history up to the first changed selection depends
    # only on the completed prefix. A host pause not yet seen by the AVR
    # cannot change that history. N238 has the same prefix in all four runs.
    ms=d['ms']
    intervals=[]
    for i,(_,t,_) in enumerate(d['rows']['25'][68:5700],68):
        lo=max(d['reads'][i-1][0]+640,grant(d,i))
        assert lo<=d['reads'][i][0]<=t
        if ms and i<=4974:
            assert d['reads'][i-1]==groups[0][i-68][2]
        intervals.append((lo,t,d['reads'][i-1]))
    assert sum(t-lo+1 for lo,t,_ in intervals)==expected
    groups[ms]=intervals
    if ms:
        assert groups[0][:4974-68]==intervals[:4974-68]
    assert intervals[4974-68][0]==143621979
    if ms==500:
        assert intervals[4974-68][1]==143621979+8000000
        assert all(g[4974-68][1]<=intervals[4974-68][1] for g in groups.values())
        assert len({g[4975-68][2][0] for g in groups.values()})==4
        union=sum(t-lo+1 for lo,t,_ in intervals[:4975-68])
        union+=sum(t-lo+1 for g in groups.values() for lo,t,_ in g[4975-68:])
        assert union==8336116
        print('UNIQUE_PREFIX_COMPLETIONS',union)


def combine(samples):
    distinct={}
    at238={}
    for ms,s in samples.items():
        for prev,t,i,first,chains in s:
            # At the N238 selection, a delayed sender can change the
            # packet schedule but not the AVR state up to this cut.
            for x,chain in enumerate(chains,first):
                key=(ms if i>4974 else 0,i,x)
                assert distinct.setdefault(key,chain)==chain
                if i==4974:
                    assert 143621979<=x<=151621979
                    at238[x]=chain
    for name,cases in [('ALL',distinct),('N238',at238)]:
        lengths=Counter(map(len,cases.values()))
        print('UNIQUE',name,len(cases),lengths,max(c[0][0] for c in cases.values()),
              max(age for c in cases.values() for age,_ in c[1:]))
        assert max(c[0][0] for c in cases.values())==1054
        assert lengths=={2:22628 if name=='ALL' else 20419}
        assert max(age for c in cases.values() for age,_ in c[1:])==498
        assert max(c[1][1] for c in cases.values())==547
        assert sum(c[0][1]-639 for c in cases.values())==(1908766 if name=='ALL' else 1746410)
    assert at238[147311998][0][0]==1054


def main(source,slots,nested,tail,peaks,masks):
    baseline=read(source/'binary.json')
    pauses.print_check.check(baseline,'binary')
    seen={}
    groups={}
    samples={}
    negatives=0
    for ms in (0,200,275,500):
        d=read(source/f'stop{ms}.json')
        pauses.inspect(d,ms,baseline)
        s=read(slots/f'opportunities{ms}.json')
        totals=opportunities(d,s)
        eligible,maximum=totals[2]
        total=eligible+queue_overlap(d)
        print('WITH_PENDING',ms,total,maximum)
        count(d,total,groups)
        cuts(d,seen,masks)
        chains=read(tail/f'follow{ms}.json')
        follow(d,s,chains)
        samples[ms]=chains
        if ms==500:
            negatives+=reject(lambda:opportunities(d,s),
                (s,'status',0),(s['rx'][51],2,0),(s['credit'],951,1000000))
            negatives+=reject(lambda:follow(d,s,chains),
                (chains[0],3,0),(chains[0][-1][0][-1],0,1280))
        if ms in (200,275):
            shifted=read(peaks/f'peak{ms}.json')
            ages=read(peaks/f'ages{ms}.json')
            peak(d,s,shifted,ages)
            negatives+=reject(lambda:peak(d,s,shifted,ages),
                (ages[1],0,1280),(shifted,'pauseTicks',0),
                (shifted['checkpoints'][264],5,895))
    combine(samples)
    windows=read(nested)
    audit(windows,seen)
    case=next(x for x in windows if x[-1])
    negatives+=reject(lambda:audit(windows,seen),
        (case,1,0),(case,3,0),(case[5][0][0],0,1280),(case[6][0][-1],1,0))
    assert negatives==15
    print('RX_AUDIT_OK',negatives,'negative controls, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit('Supply FW2995 ZIP2995 traces-dir opportunities-dir nested.json follow-dir peaks-dir')
    root,archive,*args=(Path(n).resolve() for n in sys.argv[1:])
    assert bypass(archive)==306
    masks={}
    phase.run(root,archive,follow=partial(tables,masks))
    main(*args,masks)
