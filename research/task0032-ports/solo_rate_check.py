"""Reconcile the X44 planner ceiling, queue publications and physical edges."""
from bisect import bisect_right
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from solo_rate_run import EXTRA, group
from solo_primary_check import cfg, inspect, read, inspect_long, intervals, audit
from solo_joint_cpu import PINS, scan, dense
from solo_ramp_check import Clock, total
from solo_group_stop_check import deadline

# Per-image SHA-256 over ordered binary digests of the completed routes.
RECORDS={
    '1a':'1759f9a510a608f98922390e4214e6cadf3b9b2da5481f4138d55b1dc4d78959',
    'cruise':'6309049def53c9da8564694419def0dcfc06f6c4b24d57dedfd2748fa8e5db4e',
    'triple':'0d9b5535534166ac84a33c957a5921a651f2362659bfa1c44e5178fae55dcfc1',
    'early':'26aa98994e2e11cc92179bca2bf64863e341bdb9bcac6c86465551474a2e6559',
    'pair':'f3701dea2cab45674e51ab69d9621212cff54dd34a06cea604e620321364223b',
    'pairlead':'78beeb8fdb9abaf3ffaf462717ae128d64d9ad6a2755eb107ecc1954364c80ba',
}


def bind(name,folders):
    files=[f for folder in folders for f in sorted(folder.glob('*.json'))]
    assert len(files)==(4 if name=='1a' else 6)
    assert sha256(b''.join(sha256(f.read_bytes()).digest() for f in files)).hexdigest()==RECORDS[name]


SITES={
    '1a':(0x1707a,0x28484),'cruise':(0x1707a,0x28484),'triple':(0x297e0,0x23bdc),
    'early':(0x27a6a,0x24d28),'pair':(0x299c2,0x23dbe),'pairlead':(0x2b318,0x285d6)
}


def sites(objdump,folder,name):
    with patch.dict(group.HEX,{key:v[0] for key,v in EXTRA.items()}):
        assert group.identify(folder)==name
    with patch.dict(cfg.TEXT,{1:EXTRA[name][1:] if name!='1a' else (247316,'a69f29cb84c19eaafae2ffcfef81fc9288afd8e14cf1d705b13ce4eb76c8079a')}):
        ins=cfg.read(objdump,folder,1)
    targets={}
    for pc,(size,op,ops) in ins.items():
        if op=='sts' and ops.startswith('0x168F, '):
            assert size==4 and '<PrintLine::queue+0xa2c>' in ops
            register=ops.split(';')[0].strip().split(', ')[1]
            if register!='r1':
                assert register in ('r24','r25') and register not in targets
                targets[register]=pc+size
    pair=targets['r25'],targets['r24']
    assert pair==SITES[name]
    return dict(publish=pair[0],retire=pair[1])


def position(n):
    return (7619*(n-14)+125)//250


def ceiling(n,q,rate,count):
    # Independent exact rational calculation for this X-only job at 98 mm/s.
    # N15 starts at X9.4 and moves back to X0.2.
    size=abs(position(n)-(1432 if n==15 else position(n-1)))
    assert size in (30,31,1402)
    raw=Fraction(16000000*size*50,7619*98)
    if q<10 and raw<250000:
        raw=250000-(250000-raw)*(q-2)/(q+1)
    paced=16000000//int(raw/size)
    if not rate or not count or size>64:
        return paced,'low' if q<10 and size<=64 else 'feed'
    limit=max(rate,size*8)
    if q<14:
        limit-=limit//8
    elif q>=32:
        limit+=limit//8
    return (limit,'reserve' if q<14 else 'boost' if q>=32 else 'estimate') if limit<paced else (paced,'low' if q<10 else 'feed')


def estimator(pre,updates):
    # All measured windows use the seven-interval branch. N15 (long)
    # resets count, N16 seeds the clock, then each 7th move crosses
    # the 192-step cutoff. Reject any other policy or sampling branch.
    assert sorted(updates)==list(range(16,271,7))
    assert updates[16][-1]==0
    base=pre[2][-1]
    result=0
    for _,n,index,q,actual,old,count,start in pre[2:]:
        assert old==result and count==1+(n-17)%7 and start==base
        if n not in updates:
            continue
        _,_,depth,observed=updates[n]
        end=pre[n-14][-1]
        delta=position(n)-position(n-7)
        assert delta in (213,214) and 4<=end-base<=1000 and 1<depth<=39
        sample=min(31250,delta*1000//(end-base))
        if not result:
            assert depth<14
            result=sample
        elif sample>result:
            result+=(sample-result)//8
        elif depth<32:
            result-=(result-sample)//4
        assert result==observed,(n,sample,depth,result,observed)
        base=end


def reconcile(d,summary):
    log=d['rateTrace']
    pre,pub,changes=log['pre'],log['pub'],log['writes']
    assert [r[1] for r in pre]==list(range(15,271))
    assert [(r[0],r[3]) for r in pub]==[(t,q) for t,q,b,p in d['depths'] if b>q]
    assert all(b[2]==(a[2]+1)%40 for a,b in zip(pub,pub[1:]))
    times=[x[0] for x in d['depths']]
    def depth(t):
        j=bisect_right(times,t)
        return d['depths'][j-1][2] if j else 0
    updates={r[1]:r for r in changes}
    assert len(updates)==len(changes)
    estimator(pre,updates)
    selected={}
    rate=0
    for t,n,index,q,actual,old,count,start in pre:
        assert d['commands'][n-8]<t<d['commands'][n-7] and actual==depth(t)
        assert rate==old and 0<=count<=8 and 0<=actual<=q<40
        rows=[r for r in pub if r[1]==n]
        assert len(rows)==(5 if n in [15]+[j+1 for j in summary['empty']] else
                           0 if n in summary['repeated'] else 1)
        assert all(t<r[0]<d['commands'][n-7] for r in rows)
        if len(rows)==5:
            assert q==4 and actual==0
        else:
            assert q<=depth(d['commands'][n-8])
        if n in updates:
            when,_,occupancy,rate=updates[n]
            assert t<when<(rows[-1][0] if rows else d['commands'][n-7])
            assert depth(when)==occupancy
        value,cause=ceiling(n,q,old,count)
        if rows:
            at,_,idx,before,v,next_rate,next_count,next_start=rows[-1]
            assert (idx,v,next_rate)==(index,value,rate),(n,idx,index,v,value,next_rate,rate)
            if n<270:
                assert pre[n-14][5:]==[next_rate,next_count,next_start]
        else:
            assert selected[n-1][0]==value
        selected[n]=[value,q,actual,old,rate,cause]
    assert all(15<=n<=270 for n in updates)
    return selected


def test(d,summary):
    out=reconcile(d,summary)
    for key,number,field in [('pre',238,3),('pre',37,2),('pre',44,5),('pub',238,4),
                              ('pub',237,5),('writes',44,3),('pre',45,7)]:
        row=next(r for r in reversed(d['rateTrace'][key]) if r[1]==number)
        row[field]^=8
        try:
            reconcile(d,summary)
        except AssertionError:
            pass
        else:
            raise AssertionError((key,number,field))
        finally:
            row[field]^=8
    return out


def long_route(d):
    # The original long-route checker expects the final renewal to precede
    # the last X edge. Verify any later writes separately, across the end
    # of motion and up to each subsequent renewal. Keep every earlier write.
    assert 'failed' not in d
    last=max(t for t,a,s,r,p,n in d['pulses'] if a==0 and r)
    scope=d.copy()
    after=[]
    for field,timer in [('renewals','timer5'),('grants','timer3')]:
        rows=d[field]
        assert all(a[0]<b[0] for a,b in zip(rows,rows[1:]))
        scope[field]=[r for r in rows if r[0]<=last]
        for j in range(len(scope[field]),len(rows)):
            at=rows[j][0]
            assert at>d['commands'][10] and field=='renewals'
            assert next(v for t,v in reversed(d['leaseMask']) if t<at)==0
            slack=deadline(d[timer],rows[j-1])-5*256-at
            assert slack>0 and deadline(d[timer],rows[j])>at+5*256
            after.append([at,slack])
    report=inspect_long(scope)
    report['postMotion']=after
    return report


def paired(d,report):
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r][1000:-1000]
    assert len(x)==10191
    c=Clock(d['rows'])
    inside=[]
    outside=[]
    series=[]
    for a,b in zip(x,x[1:]):
        i,j=c.irq(a),c.irq(b)
        assert i<=j<=i+1 and b-a>=1072
        if i==j:
            cost=c.own(a,b)
            inside.append(cost)
        else:
            cost=c.own(a,c.calls[i][-1])+c.own(c.begin[j],b)
            outside.append(cost)
        series.append(cost)
    own=sum(series)
    assert inside and outside and own==report['core']['own']
    return dict(inner=total(inside),outer=total(outside),pairMin=min(a+b for a,b in zip(series,series[1:])),
                over=own-1072*10190)


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (5,7) or sys.argv[1] not in SITES:
        raise SystemExit('Supply name OBJDUMP build-dir suite-or-feed-dir [ramp-dir long-dir]')
    name=sys.argv[1]
    objdump,folder,feed,*other=(Path(x).resolve() for x in sys.argv[2:])
    linked=sites(objdump,folder,name)
    bind(name,[feed]+other)
    assert not other or name in ('cruise','triple')
    ref=read(feed,'wet' if name=='1a' or other else 'feed')
    for ms in ((0,200,275,500) if name=='1a' else (0,275)):
        d=read(feed,'pause'+str(ms)) if ms else ref
        if name=='1a':
            original={k:v for k,v in d.items() if k!='rateTrace'}
            raw=json.dumps(original,separators=(',',':'))+'\n'
            assert sha256(raw.encode()).hexdigest()==PINS[ms*16000]
        assert all(not (s['lines'] or s['queued'] or s['terminal'] or s['loss'] or s['e']) for s in d['states'])
        summary=inspect(d,ms,ref,**linked)
        print('FEED',json.dumps(summary),flush=True)
        print('RATE',json.dumps(test(d,summary)),flush=True)
        window=scan(d)
        dense(d,window)
        print('WINDOW',json.dumps(window),flush=True)
    if name!='1a':
        ramp,long=other or (feed,feed)
        g=2 if name.startswith('pair') else 1
        for case in ('dry','wet','split'):
            d=read(ramp,case if other or case!='wet' else 'ramp')
            assert 'tie' not in d and 'failed' not in d
            print('RAMP',json.dumps(audit(d,case,g)),flush=True)
        d=read(long)
        report=long_route(d)
        assert report['group']==g and report['minStep']>=1072
        if g==1:
            report.update(intervals(d,report))
        else:
            report.update(paired(d,report))
        print('LONG',json.dumps(report))
