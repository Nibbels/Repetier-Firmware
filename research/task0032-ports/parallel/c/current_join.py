"""Cross the V1 sender, M105, actual guards and the physical X seam."""
from collections import Counter

from . import planner, planner_restart, windows_ack
from .current_ledger import FRAME


def cost(d,lo,hi):
    rows={}
    for vector,calls in d['rows'].items():
        rows[vector]=[r for r in calls if r[1]<hi and r[-1]>lo]
        assert all(len(r)>=3 for r in calls if r[1]<hi)
    spent=Counter()
    for a,b,v in planner.partition(rows,lo,hi):
        spent[v]+=b-a
    assert sum(spent.values())==hi-lo
    return dict(spent)


def send_window(d,rx,tx,marks):
    s=d['start']
    m,n=marks[43:45]
    assert (m[:3],n[:3])==([58,s,s+4480],[59,s+4480,s+16640])
    i=rx['loc'].index((58,1))
    e=i+102
    assert rx['loc'][e-1:e+1]==[(63,19),(64,1)]
    assert rx['ends'][i:e]==list(range(s+FRAME,s+65281,FRAME))
    assert d['packets'][49][1]==max(s+65280,n[6]+FRAME)
    j=tx['ends'].index(m[6])+1
    k=tx['ends'].index(n[6])+1
    assert tx['raw'][j-7:j]==windows_ack.ACK58 and tx['raw'][k-7:k]==windows_ack.ACK59
    status=tx['raw'][j:k-7]
    last=tx['ends'].index(marks[45][6])+1
    assert tx['raw'][last-7:last]==b'ok 60\r\n'
    after=tx['raw'][k:last-7]
    assert status+after in (windows_ack.TEMP,windows_ack.TEMP+windows_ack.BUSY)
    assert status in (b'',windows_ack.TEMP,windows_ack.TEMP+windows_ack.BUSY)
    gaps=[[a,b-a-FRAME] for a,b in zip(tx['ends'][j-1:k-1],tx['ends'][j:k]) if b>a+FRAME]
    assert n[6]==m[6]+(len(status)+7)*FRAME+sum(g for _,g in gaps)
    for mark,offset,floors in ((m,6,(5493,6380,6422,10902)),(n,25,(17810,18709,18751,23231))):
        _,_,end,admit,ack,_,lf,call,pop=mark
        ix=i+offset
        w=tx['writes'][tx['ends'].index(lf)-6]
        assert end<rx['udr'][ix]<rx['head'][ix]<rx['tail'][ix]<admit<ack<w<lf
        assert all(t-s>=f for t,f in zip((admit,ack,w,lf),floors,strict=True))
    if not status:
        assert m[3]<n[3]<n[4]<m[7]<m[8] and n[6]+FRAME<=s+65280
    else:
        assert m[8]<n[3]
    assert n[6]-s>=10902+(len(status)+7)*FRAME
    return dict(ack58=m,ack59=n,udr59=rx['udr'][i+25],head59=rx['head'][i+25],
                tail59=rx['tail'][i+25],status=status.decode(),statusBytes=len(status),
                ack60=marks[45],after59=after.decode(),prefetched=not status,
                txGaps=gaps,end63=rx['ends'][e-1],start64=d['packets'][49][1],
                rxIndex=i,statusIndex=j)


def plan(d,pubs,marks):
    g=[r for r in d['guards'] if r[1]==59]
    assert len(pubs[59]) in (1,5)
    warm=len(pubs[59])==5
    verdict=planner.decision(g,warmup=warm)
    first=g[0][0]
    second=g[2][0] if verdict in ('pair','second') else None
    pub=pubs[59][-1][0]
    assert marks[44][7]<first<g[-1][0]<pub<marks[44][8]
    # Uniquely match the two physical segments, including a possible warmup.
    retired=d['retired']
    assert [r[2:5] for r in retired[42:45]]==[[5054,194,561],[5054,194,715],[5134,194,717]]
    w,v,u=(r[0] for r in retired[42:45])
    last=retired[45+4*int(warm)]
    assert last[2:5]==[5213,194,717] and pub<last[0]
    timer=d['rows']['17']
    isr,=[r for r in timer if r[1]<w<r[-1]]
    i=isr[1]
    assert retired[42][1]==(3 if pub<i else 2)
    if verdict=='pair':
        assert first<second<i and g[2][3]==3
    elif verdict=='second':
        assert first<i<w<second and g[0][3]==3 and g[2][3]==2
    else:
        assert w<first and (g[0][3]<=2 if verdict=='first' else warm and g[0][3]>=3)
    # Foreground work to the observed decision. No extrapolation across branch changes.
    cut=second or first
    work=cost(d,*sorted((i,cut)))
    delta=work.get(0,0)*(1 if cut<i else -1)
    if verdict=='pair':
        assert delta>=19
    edges=[t for t,a,positive,high,*_ in d['pulses'] if high and a==0 and v<t<last[0]]
    assert len(edges)==159
    a,b=edges[79:81]
    assert a<u<b
    calls=[r for r in timer if r[1]<b and r[-1]>a]
    assert calls[0][1]<a<u<calls[0][-1] and calls[-1][1]<b<calls[-1][-1]
    arm=None
    if verdict=='pair':
        assert len(calls)==2 and retired[44][1]>0
    else:
        arm=planner_restart.activated(calls)
        assert pub<arm
    return dict(decision=verdict,warmups=int(warm)*4,first=first,second=second,
                guards=g,selected=i,retire55=w,retire56=v,retire57=u,depth57=retired[44][1],
                published=pub,retire59=last[0],foregroundDelta=delta,
                previousX=a,nextX=b,stepGap=b-a,calls=len(calls),restart=arm)
