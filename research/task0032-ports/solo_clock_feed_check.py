"""Full X44 prints for seven one-clock pairs, including signed E and foreground reserve."""
from bisect import bisect_right
from contextlib import redirect_stdout
from collections import Counter
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch
import solo_reserve_check as audit
from solo_queue_reserve import clocks
from solo_joint_cpu import PINS
from solo_clock_feed import STARTS,DELAY,EDGES
from solo_rate_check import position

DIGEST='6f6a88b83fb920ef09eeea1a95ddeb98be409ce7dab304780b089e6435ffcd0a'


def witnesses(clock):
    expected={}
    digest=sha256()
    with (clock/'prices.jsonl').open('rb') as f:
        for line in f:
            digest.update(line)
            off=int(line.split(b',',1)[0][1:])
            if DELAY+off in STARTS or not off:
                k,d,p=json.loads(line)
                assert off==k and p['split']==147950015
                expected[DELAY+off]=d
    assert digest.hexdigest()==DIGEST and len(expected)==15
    return expected


def extend(d,prior,guards):
    edge=prior['slots'][-1]
    assert d['packets'][223][1]==prior['start']
    assert d['reads'][4974:5018]==prior['reads']
    assert d['commands'][230:230+len(prior['commands'])]==prior['commands']
    assert [r for r in d['depths'] if 147950015<r[0]<edge]==prior['queue']
    assert [r for r in d['extruder'] if 147950015<r[0]<edge]==prior['edges']
    rises=[t for t,a,s,r,p,n in d['pulses'] if d['commands'][7]<t<=edge and a==0 and r]
    assert rises[8167:]==prior['slots']
    for n,label in ((238,'probes'),(239,'second')):
        assert [r for r in d['guards'] if r[1]==n]==[
            [t,k,pc,q,ptr,i] for t,k,pc,q,reg,rate,ptr,i in prior[label] if pc in guards]


def slack(d,events):
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    by_step={bisect_right(x,t):t for t,old,new,pc in d['depths'] if old>new}
    results=[]
    for n,levels,rate,gap in events:
        # The protected range begins with retirement of n-3. Verify
        # that the movement actually ended there on this trajectory.
        stop=by_step[1372+position(n-3)]
        t=[r[0] for r in d['guards'] if r[1]==n][-1]
        assert (t<stop)==bool(rate)
        a,b=sorted((stop,t))
        available=clocks(d['rows'],a,b)[0]
        assert available>0
        results.append((n,levels,rate,gap,stop-t,available if rate else -available))
    return results


def config(objdump,folder,name,booking):
    with patch.dict(audit.group.HEX,{key:v[0] for key,v in audit.IMAGES.items()}):
        image=audit.group.identify(folder)
    assert image==('1a' if name=='reference' else 'half')
    with patch.dict(audit.checks.EXTRA,audit.IMAGES),patch.dict(audit.checks.SITES,audit.SITES):
        linked=audit.checks.sites(objdump,folder,image)
    _,_,guards=audit.addresses(folder)
    board=folder/audit.group.joint_auto.BOARD
    entry,=re.findall(r'^([0-9a-f]+) 00000040 [tT] ExtrusionOutput::drain\(\).*$',(board/'symbols.txt').read_text(),re.M)
    pc=int(entry,16)+32
    assert re.search(rf'^\s*{pc-4:x}:\s+80 93 43 0a\s+sts\s+0x0A43, r24',(board/'disassembly.txt').read_text(),re.M)
    audit.endpoint.terms(booking)
    return linked,guards,name,pc,json.loads(booking.read_bytes())['timing']


def reversal(d,e):
    age,start,at,sign,level,end=e['longestSubsequent']
    assert end=='step' and age==at-start
    held,first,direction,kind=e['longestOpposite']
    if (start,sign)!=(first,direction):
        return None
    # The longest later fulfilled request is also the longest held
    # reversal here. Use the actual demand writes, DIR and STEP edges.
    assert kind in ('base','lead')
    wanted=64 if sign==1 else 0
    assert next(bits&0x50 for t,bits,_ in reversed(d['controls']) if t<start)==64-wanted
    writes=[(t-start,value,irq) for t,pc,address,value,i,irq in d['eLog']['writes']
            if address==0xa35 and start<=t<=at+4]
    assert writes==[(0,sign&255,17),(held,(2*sign)&255,17),(age+4,sign&255,21)]
    pins=[(t,bits&0x50) for t,bits,_ in d['controls'] if start<=t<=at]
    assert len(pins)==2 and pins[0][1]==wanted and pins[1]==(at,wanted+16)
    change=pins[0][0]
    assert start+held<change and change+40*64<=at
    assert not any(start<=s<start+held for _,s,_ in d['rows']['21'])
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    where=[bisect_right(x,t) for t in (start,at)]
    return [sign,held,change-start-held,at-change,*where]


def inspect(ticks,raw,reference,prior,params):
    linked,guards,name,pc,timing=params
    d=json.loads(raw)
    ms=d['ms']
    assert ms*16000==ticks and d['packets'][223][1]==d['before']+ticks
    if ticks in STARTS:
        assert d['pauseTicks']==ticks
    if name=='reference':
        if ticks in PINS:
            orig={k:v for k,v in d.items() if k not in ('eLog','rateTrace','guards','rates')}
            assert sha256((json.dumps(orig,separators=(',',':'))+'\n').encode()).hexdigest()==PINS[ticks]
        if ticks:
            extend(d,prior[ticks],guards)
    report=StringIO()
    scan=audit.checks.scan
    measured={}
    def capture(data):
        assert not measured and data is d
        measured.update(scan(data))
        return measured
    with redirect_stdout(report),patch.object(audit.checks,'scan',capture):
        audit.inspect(d,reference,ms,*params)
    report=json.loads(report.getvalue())
    assert measured['outside']==report['free'] and measured['rx']==report['rx']
    assert measured['ack']==report['overflow']
    if name=='reference':
        summary=dict(repeated=[n for n in range(15,271) if n not in {r[1] for r in d['rateTrace']['pub']}],empty=report['empty'])
        audit.checks.test(d,summary)
    assert not report['empty']
    events=audit.decisions(d,guards)
    gaps=slack(d,events)
    assert report['e']['peak']==[-2,2]
    assert report['rx']<1280 and report['overflow']<16384
    return dict(ticks=ticks,guards=gaps,speed=report['speed'],cv=report['cv'],reverse=report['reverse'],
                later=report['e']['longestSubsequent'][0],rx=measured['rx'],overflow=measured['ack'],
                pwm=measured['pwm'],busy=measured['longest'][0],outside=measured['outside'],
                available=[measured['windows'][w]['free'] for w in (640,4096,16384,160000)],
                settled=report['settled'],before=d['before'],reversal=reversal(d,report['e']),
                withdrawn=report['e']['longestCancelled'][0],eligible=report['e']['longestEligible'][0])


def filename(ticks):
    if ticks in STARTS:
        return 'pause'+str(ticks)+'clk.json'
    assert ticks in (0,DELAY)
    return 'pause275.json' if ticks else 'wet.json'


def compare(base,other):
    assert set(base)==set(other)=={0,DELAY,*STARTS}
    for name,cases in (('reference',base),('half',other)):
        tests=[cases[t] for t in STARTS]
        assert len(tests)==14
        assert len({r['before'] for r in cases.values()})==1
        print(name,'pause origin',tests[0]['before'])
        for j in (0,1):
            guards=[r['guards'][j] for r in tests]
            print(j+238,'joined',sum(g[2]>0 for g in guards),
                  'levels',sorted({tuple(g[1]) for g in guards}),
                  'gap',min(g[3] for g in guards),max(g[3] for g in guards),
                  'slack',min(g[5] for g in guards),max(g[5] for g in guards))
        for field in ('speed','cv','reverse','later','rx','overflow','pwm','busy','outside','settled'):
            print(field,min(r[field] for r in tests),max(r[field] for r in tests))
        print('free minima',list(map(min,zip(*(r['available'] for r in tests),strict=True))))
    for field in ('speed','cv','reverse','later','rx','overflow','pwm','busy','outside'):
        diff=[other[t][field]-base[t][field] for t in STARTS]
        print(field,'higher',sum(v>0 for v in diff),'lower',sum(v<0 for v in diff))
    for ticks in STARTS:
        assert base[ticks]['ticks']==other[ticks]['ticks']==ticks
    for pool,counts,free in ((base,{(True,True):5,(True,False):6,(False,False):3},247),
                             (other,{(True,True):14},358)):
        tests=[pool[t] for t in STARTS]
        assert Counter(tuple(g[2]>0 for g in r['guards']) for r in tests)==counts
        for r in tests:
            assert r['available']==[0,0,free,6775] and r['eligible']==5384
            assert (r['rx'],r['overflow'],r['pwm'])==(948,1013,668)
            assert r['reversal'] and sum(r['reversal'][1:4])==r['later']
    for t in STARTS:
        a,b=base[t],other[t]
        assert a['before']==143621339 and b['before']==143946219
        assert b['speed']<a['speed'] and b['cv']<a['cv'] and b['reverse']==8<a['reverse']
        joined=bool(a['guards'][0][2])
        assert (b['later']<a['later'])==joined==(a['reversal'][0]>0)
        assert b['reversal'][0]>0
    for left in EDGES:
        a,b=(base[DELAY+left+i] for i in (0,1))
        assert any(bool(x[2])!=bool(y[2]) for x,y in zip(a['guards'],b['guards'],strict=True))


def suite(objdump,folder,name,records,prior,booking):
    params=config(objdump,folder,name,booking)
    ticks=(0,DELAY,*STARTS)
    assert {f.name for f in records.glob('*.json')}=={filename(t) for t in ticks}
    reference=json.loads((records/'wet.json').read_bytes())
    summary={}
    digest=sha256()
    for t in ticks:
        raw=(records/filename(t)).read_bytes()
        digest.update(sha256(raw).digest())
        info=inspect(t,raw,reference,prior,params)
        summary[t]=info
        print(name,json.dumps(info),flush=True)
    assert digest.hexdigest()=={
        'reference':'b42d2701cc1f512c7c97688090936b7662256f310933a4f1fb28776d4895eba7',
        'half':'03652c89a2af727861338d9ca63b11b429a4e6c3288ca814b3b90cc79e01b05a'}[name]
    return summary


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit('Supply OBJDUMP reference-build half-build reference-runs half-runs clock booking.json')
    objdump,original,half,ref,candidate,clock,booking=(Path(x).resolve() for x in sys.argv[1:])
    previous=witnesses(clock)
    compare(suite(objdump,original,'reference',ref,previous,booking),suite(objdump,half,'half',candidate,previous,booking))
    print('28 complete shifted runs, four controls, releaseProof=False')
