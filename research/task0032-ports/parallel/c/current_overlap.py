"""Exact RX ends during TX and necessary wire phases for at most two ends."""
from bisect import bisect_right as count
from collections import Counter

from .current_capture import CUT
from .current_ledger import FRAME

WIDTH=4084
MAX_TX=84


def intervals(g):
    """Integer TX choices relative to R on this wire only. No ISR reachability claim."""
    n=g['remaining']['n']
    if not n:
        return []
    r=g['R']
    assert g['remaining']['gaps']==[]
    last=g['ends'][n-1][3]-r
    assert g['nextStart']+FRAME>r+last+WIDTH
    assert all(v[3]-r==g['remaining']['x']+j*FRAME for j,v in enumerate(g['ends'][:n]))
    result=[]
    for left in (2,1):
        if left>n:
            continue
        end=last-(left-1)*FRAME
        early=max(0,end-MAX_TX)
        hi=end-1
        if early<=hi:
            result.append([left,early,hi])
    # Independently enumerate choices. First end strictly after the cut.
    ends=[v[3]-r for v in g['ends'][:n]]
    possible=[]
    for s in range(last):
        j=count(ends,s)
        if ends[j]-s<=MAX_TX and count(ends,s+WIDTH)-j<=2:
            possible.append(s)
    assert possible==[s for _,a,b in result for s in range(a,b+1)]
    return result


def overlaps(d,rx,tx,at,regs):
    cuts=[]
    services=[v for v in tx['services'] if v[0]>=CUT]
    assert len(services)==sum(x['event']=='tx' for x in d['samples'])
    for s,pc,outer,back,write,byte,used in services:
        assert back is not None and s<write<back<=d['stop'] and back-s<=MAX_TX
        k=count(rx['ends'],s)
        assert not at(s)['fifo']
        if k==len(rx['ends']) or rx['ends'][k]>back:
            continue
        # Every hit has the full 4084-tick observation. Avoid optimistic truncation.
        assert s+WIDTH<=d['stop']
        n=count(rx['ends'],s+WIDTH)-k
        end=rx['ends'][k]
        due,irq,ret=rx['irq'][k]
        assert s<end==due<=back<irq and rx['udr'][k]==irq+33 and ret==irq+82
        cuts.append(dict(t=s,pc=hex(pc),duration=back-s,outer=outer,
                         frame=rx['loc'][k],delay=end-s,n=n,age=irq+33-end,
                         reti=ret-s,next=rx['ends'][k+1]-ret,
                         inReg=any(g['R']<=s<g['H'] for g in regs)))
    for g in regs:
        if g['lastLF']>=58:
            g['lastTwo']=intervals(g)
    return cuts


def totals(rows):
    assert len(rows)==16
    choices(rows)
    cuts=[c for r in rows for c in r['overlaps']]
    assert sum(r['checks']['tx'] for r in rows)==5012
    assert sum(r['txSites']['nested'] for r in rows)==982
    by_count=Counter((c['outer'],c['n']) for c in cuts)
    assert by_count=={(17,7):13,(26,4):1,(26,5):1,(26,7):29}
    assert [c['t'] for c in cuts if c['inReg']]==[156080413,156078217]
    assert all(c['next']>0 for c in cuts)
    assert max(r['maxUdr'][0] for r in rows)==778
    assert all(not r['checks'].get(k) for r in rows for k in ('pendingSuffix','boundary'))
    assert Counter(r['plan']['decision'] for r in rows)==dict(pair=2,second=3,first=6,warmup=5)
    assert sum(r['window']['prefetched'] for r in rows)==3
    assert sum(len(r['txSites']['matches']) for r in rows)==1
    assert [g['remaining']['n'] for r in rows for g in r['regulators']]==[0,0,0,83,4,11,17,20,9]
    assert max(c['age'] for c in cuts)==236 and min(c['next'] for c in cuts)==355
    assert min(cuts,key=lambda c:c['next'])['t']==144822237


def longest(d,rx):
    if d['start']!=144024319:
        return
    t=146246955
    k=rx['loc'].index((101,7))
    assert rx['ends'][k:k+3]==[t,t+640,t+1280]
    assert rx['udr'][k:k+2]==[t+778,t+861]
    assert rx['irq'][k:k+2]==[[t,t+745,t+827],[t+640,t+828,t+910]]
    assert not any(t-300<r[-1] and r[1]<t+910 for r in d['rows']['26'])
    assert [r for r in d['rows']['23'] if r[1]==t+178]==[[t+149,t+178,t+258]]
    assert [r for r in d['rows']['22'] if r[1]==t+259]==[[t+213,t+259,t+342,t+744]]


def choices(rows):
    """Use D's conditional two-B minimum only on the matching measured path."""
    elapsed=[]
    for row in rows[:6]:
        w,p,b=row['window'],row['plan'],row['budget']
        wall=p['selected']-p['first']
        assert w['ack59'][7]<p['selected'] and b['lfBefore']
        if p['second'] is None:
            assert wall<0 and w['prefetched']
            continue
        own=b['stages']['decision']
        assert own[0]==8989 and not (set(own)&{25,26})
        assert p['guards'][2][5]==6009 and len(b['uartAtFirst']['rx'])==190
        assert b['uartAtFirst']==b['uartAtDecision']
        assert p['depth57']>0
        # D f2d973a, conditional on the eligible foreground and COMPB assumptions.
        slack=wall-(own[0]+19+2*232)
        elapsed.append(slack)
        if p['decision']=='pair':
            assert slack>=0
        else:
            assert p['decision']=='second' and slack<0
    assert elapsed==[42896,3867,-92,-5816,-2964]
