"""X44. Check N55 selection, both decisions on N59, X pins and E service."""
from hashlib import sha256
from unittest.mock import patch
import json

from parallel.c import current_check as chk
from parallel.c import planner,planner_restart,current_cli as cli
from parallel.c.current_join import cost
from reloc_fan_seam import FIRST,FAN,CUT

def plan(d,pubs,marks):
    # The early control sometimes publishes N60 as well. Count all
    # actual successors instead of assuming exactly one slot at I.
    guards=[r for r in d['guards'] if r[1]==59]
    assert len(pubs[59]) in (1,5)
    warm=len(pubs[59])==5
    verdict=planner.decision(guards,warmup=warm)
    a=guards[0][0]
    b=guards[2][0] if verdict in ('pair','second') else None
    pub=pubs[59][-1][0]
    assert marks[44][7]<a<guards[-1][0]<pub<marks[44][8]
    r=d['retired']
    assert [row[2:5] for row in r[42:45]]==[[5054,194,561],[5054,194,715],[5134,194,717]]
    u,v,w=(row[0] for row in r[42:45])
    last=r[45+4*int(warm)]
    assert last[2:5]==[5213,194,717] and pub<last[0]
    timer=d['rows']['17']
    isr,=[row for row in timer if row[1]<u<row[-1]]
    i=isr[1]
    successors=[(t,n) for n,slots in pubs.items() if n>=59 for t,q in slots if t<i]
    assert r[42][1]==2+len(successors)
    assert not any(i<=t<=u for n,slots in pubs.items() for t,q in slots)
    if verdict=='pair':
        assert a<b<i and guards[2][3]==3
    elif verdict=='second':
        assert a<i<u<b and guards[0][3]==3 and guards[2][3]==2
    else:
        assert u<a and (guards[0][3]<=2 if verdict=='first' else warm and guards[0][3]>=3)
    delta=cost(d,*sorted((i,b or a))).get(0,0)*(1 if (b or a)<i else -1)
    if verdict=='pair':assert delta>=19
    edges=[t for t,axis,positive,high,*_ in d['pulses'] if high and axis==0 and v<t<last[0]]
    assert len(edges)==159
    x,y=edges[79:81]
    assert x<w<y
    calls=[row for row in timer if row[1]<y and row[-1]>x]
    assert calls[0][1]<x<w<calls[0][-1] and calls[-1][1]<y<calls[-1][-1]
    arm=None
    if verdict=='pair':
        assert len(calls)==2 and r[44][1]>0
    else:
        arm=planner_restart.activated(calls)
        assert pub<arm
    return dict(decision=verdict,warmups=int(warm)*4,first=a,second=b,guards=guards,
                flag=isr[0],selected=i,retire55=u,retire56=v,retire57=w,depth57=r[44][1],
                published=pub,retire59=last[0],foregroundDelta=delta,
                previousX=x,nextX=y,stepGap=y-x,calls=len(calls),restart=arm)

def delivery(d,t):
    # Index the first real E booking and all physical E edges on each side.
    r,=[s for s in d['samples'] if s['event']=='motion' and s['t']==t]
    e=chk.state.decoded(r)
    following=[(u,k) for u,k,hi,n in d['extruder'] if hi and u>t]
    bookings=[u for u,*_ in d['book'] if u>t]
    first=bookings[0]
    before=[(u,k) for u,k in following if u<first]
    return dict(t=t,p=e['pending'],h=e['lead'],net=r['net'],dir=e['direction'],
                z=e['correction'],pulse=following[0],until=first,prior=before)

def check(d,placed):
    s=d['start']
    assert d['done'] and d['releaseProof'] is False and d['hold']==124399451
    assert s+340000<=d['stop']<=s+3400000
    assert sha256(json.dumps(d['states'],sort_keys=True).encode()).hexdigest()==(
        '40a55c6d057b6aef5d3dce7db758ab421925d00ffae1de3d584d91d00dd62e02')
    prefix=d['tx'][:d['states'][4]['tx']].encode('latin1')
    assert sha256(prefix).hexdigest()=='c61e9e2b68062ec85bbe28975fd82a961435e6460eee978e5864c2290a706323'
    assert d['tx'][len(prefix):].startswith('ok 15\r\nFanspeed:128\r\nok 16\r\n')
    assert 'Resend' not in d['tx']
    frames=chk.log.transport.profile()
    assert frames[15]==FIRST
    frames[15]=FAN
    data=chk.log.bind(d,placed)
    with patch.object(chk.log.transport,'profile',lambda:frames):
        depth,pubs,tx,rx,at,marks=chk.log.ledger(data)
    checks=chk.state.match(d,placed,chk.linked.reloc_bound.cc.bookings,depth,tx,at)
    win=chk.send_window(data,rx,tx,marks)
    p=plan(data,pubs,marks)
    assert p['retire59']<=d['stop']<=max(p['retire59'],s+340000)+5
    b=chk.segment(data,at,p,win)
    # The last armed Y period comes from the late control, not the
    # no-fan trajectory. The preceding M114 is outside this calculation.
    with patch.multiple(cli.cut,FLAG=144159078,PREVIOUS=144113001):
        assert win['statusBytes']==84
        exclusion=cli.cut.measured(data,rx,tx,win,p)
        assert cli.bounds(84)['excludedFrom']==144128805
        assert exclusion['excludedFrom']==144131290
        if s>=144128805:assert p['decision']!='pair'
    if s==146400000:
        timer=d['rows']['17']
        i,=[i for i,row in enumerate(timer) if row[1]<p['retire55']<row[-1]]
        assert timer[i-1:i+1]==[[144111118,144111118,144113001],[144159078,144159079,144160433]]
        assert [t for t,axis,sign,rise,*_ in d['pulses'] if axis==1 and not sign and rise
                and 144111118<=t<=p['retire55']]==[144111713,144159674]
    n57=chk.at_end(data,rx,tx,at,p,win)
    r=chk.phase(data,rx,tx,at,win)
    if p['second']:
        own=b['stages']['decision']
        assert own[0]==8989 and p['guards'][2][5]==6009
    for i,(a,u,v) in enumerate(rx['reads']):
        assert rx['irq'][i][1]+33==u and u-a<1280
        if i<len(rx['head']):assert rx['head'][i]==u+22
        if len(rx['irq'][i])==3:assert rx['irq'][i][2]==u+49
    return dict(start=s,stop=d['stop'],checks=checks,window=win,plan=p,budget=b,
                rxMax=max(u-a for a,u,v in rx['reads']),heaters=len(r),exclusion=exclusion,
                n57=n57,service=[delivery(d,p[k]) for k in ('retire55','retire57')])
