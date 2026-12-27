"""Audit interrupted Solo admissions, both guards, physical motion and signed E debt."""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import sys
from unittest.mock import patch
from solo_reserve_run import IMAGES, group, addresses
from solo_gain_cuts import section
from solo_gain_check import PINS
from solo_feed_debt_check import trace, controls, endpoint
import solo_rate_check as checks

SITES={'stamp':(0x1707a,0x284f8),'phase':(0x1520c,0x2751a),'low':(0x2a302,0x15204),'rise':(0x1707a,0x28486),'hold':(0x1707a,0x28464),'half':(0x1707a,0x28484),'flat':(0x1707a,0x28464)}
RECORDS={
    'stamp':'ac8bd9e5458fcf3298a77113f0fb3dcddabce83882c3becdf31bc77915303f7d',
    'phase':'a5e075fcc8ea5861652962ab4676da304a33f0b03c9ba4511da1f55650f6efdb',
    'low':'7058778afa4cb966a5afe654320d3a71c6c0585626764295587ca37894180170',
    'rise':'a6d936b6f8031b2589e56b9745d69ad4e79deb97e4856451ee384d57f039d959',
    'hold':'e49a0ede4443fc4bca44ca39c2c4869075f90bed3f20bc328c3577ab3a8aa1c8',
    'flat':'bdc79a95e1a525dcbfc5bb131366c3b7486c27a776cfe94b332565f802f8388d',
    'half':'12e263d729a39274f16c62aac5ebb048f06e051b33f250a34b550a9f32efb49e',
}


def ceiling(n,q,rate,count,name):
    if name in ('stamp','phase','low','rise') or q<32 or not count or not rate or n==15:
        return checks_original(n,q,rate,count)
    v=checks_original(n,q,0,0)[0]
    limit=max(rate,(checks.position(n)-checks.position(n-1))*8)
    if name=='half':
        limit+=limit//16
    return (limit,'boost') if limit<v else (v,'feed')


checks_original=checks.ceiling


def decisions(d,guards):
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    assert len(x)==9174
    q=d['depths']
    times=[r[0] for r in q]
    probes={}
    for t,n,pc,before,ptr,enabled in d['guards']:
        assert 15<=n<=270 and not enabled and d['commands'][n-8]<t<d['commands'][n-7]
        i=bisect_right(times,t)
        assert before==(q[i-1][2] if i else 0)
        probes.setdefault(n,[]).append((pc,before))
    assert list(probes)==list(range(15,271))
    for n,seq in probes.items():
        assert seq[0][0]==guards[0] and len(seq) in (1,2)
        if len(seq)==2:
            assert seq[0][1]>=3 and seq[1][0]==guards[1] and seq[1][1]<=seq[0][1]
    trans,_=section(d)
    events=[]
    for n in (238,239):
        j=1372+(7619*(n-15)+125)//250
        a,b=x[j-1:j+1]
        g=[q for pc,q in probes[n]]
        joined=len(g)==2 and g[1]>=3
        assert joined==(n not in trans)
        published=[row for row in d['rateTrace']['pub'] if row[1]==n][-1]
        ptr=0xc63+65*published[2]
        active=[r for r in d['rates'] if a<r[0]<b]
        assert active and active[-1][2]==ptr
        assert (active[-1][1]>0)==joined
        assert not any(r[1]==0 for r in active) if joined else all(r[1]==0 for r in active)
        events.append((n,g,active[-1][1],b-a))
    return events


def inspect(d,ref,ms,linked,guards,name,pc,timing):
    assert all(not (s['lines'] or s['queued'] or s['terminal'] or s['loss'] or s['e']) for s in d['states'])
    s=checks.inspect(d,ms,ref,**linked)
    change,_=section(d)
    e=trace(d,d['eLog'],pc,timing)
    assert controls(d,d['eLog'],pc,timing)==10
    result=dict(name=name,ms=ms,speed=round(7709*16e6/152.38/s['time'],4),cuts=change,
                **{k:s[k] for k in ('cv','gap','low','reverse','empty','maxGap','rx','overflow','settled')})
    result['e']=e
    if name!='reference':
        result['events']=decisions(d,guards)
    log=d['rateTrace']
    pre,pub=log['pre'],log['pub']
    assert [r[1] for r in pre]==list(range(15,271))
    assert [(r[0],r[3]) for r in pub]==[(t,q) for t,q,b,p in d['depths'] if b>q]
    result['deepActive']=sum(q>=32 and old>0 and count>0 for _,n,index,q,actual,old,count,start in pre)
    result['firstReset']=next((n for t,n,index,q,actual,old,count,start in pre if old and not count),None)
    result['tail']=[r[3:7] for r in pre[222:225]]
    for t,n,index,q,actual,old,count,start in pre:
        assert d['commands'][n-8]<t<d['commands'][n-7]
        value=(checks_original(n,q,old,count) if name=='reference' else ceiling(n,q,old,count,name))[0]
        rows=[r for r in pub if r[1]==n]
        if rows:
            assert (index,value)==(rows[-1][2],rows[-1][4]),(name,n,index,value,rows[-1])
        else:
            assert n in s['repeated'] and value==last
        last=value
    if name in ('half','hold','rise','low','phase','stamp'):
        with patch.object(checks,'ceiling',lambda *args:ceiling(*args,name)):
            checks.test(d,s)
    window=checks.scan(d)
    checks.dense(d,window)
    result['free']=window['outside']
    print(json.dumps(result),flush=True)


def check(objdump,folder,records,booking):
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(folder)
    if name=='1a':
        name='reference'
        assert {f.name:sha256(f.read_bytes()).hexdigest() for f in records.glob('*.json')}==PINS
        linked=checks.sites(objdump,folder,'1a')
    else:
        assert name in IMAGES
        with patch.dict(checks.EXTRA,IMAGES),patch.dict(checks.SITES,SITES):
            linked=checks.sites(objdump,folder,name)
        files=sorted(records.glob('*.json'))
        assert len(files)==4
        assert sha256(b''.join(sha256(f.read_bytes()).digest() for f in files)).hexdigest()==RECORDS[name]
    _,_,guards=addresses(folder)
    board=folder/group.joint_auto.BOARD
    entry,=re.findall(r'^([0-9a-f]+) 00000040 [tT] ExtrusionOutput::drain\(\).*$',(board/'symbols.txt').read_text(),re.M)
    pc=int(entry,16)+32
    assert re.search(rf'^\s*{pc-4:x}:\s+80 93 43 0a\s+sts\s+0x0A43, r24', (board/'disassembly.txt').read_text(),re.M)
    endpoint.terms(booking)
    timing=json.loads(booking.read_bytes())['timing']
    ref=checks.read(records)
    for ms in (0,200,275,500):
        d=checks.read(records,'pause'+str(ms)) if ms else ref
        inspect(d,ref,ms,linked,guards,name,pc,timing)
    print(name,'four histories, releaseProof=False')


def inventory(checkout,folder):
    from solo_cruise_inventory import Local, BOARD
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(folder)
    tools=checkout/'tools'
    sys.path[:0]=[str(tools/n) for n in ('task0034','task0032')]
    irq=runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    result=irq['inventory'](Local(folder),BOARD,constant_pwm=True,timer1_budget=True)
    t=result[17]
    assert t['states']==38254
    assert t['conditionalOwnCpuBudget']['closedConditionalGraph']
    assert t['conditionalOwnCpuBudget']['pathBudget']['closedConditionalPaths']
    print(name,'conditional inventory',t['states'],'releaseProof=False')


if __name__=='__main__':
    if __debug__ and sys.argv[1:2]==['--inventory'] and len(sys.argv)==4:
        inventory(*(Path(x).resolve() for x in sys.argv[2:]))
        raise SystemExit(0)
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply OBJDUMP build-dir completed-routes booking.json')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
