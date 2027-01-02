"""X44 paired fan seam. objdump, 3006 1442 3007 1443 ZIPs and two trace dirs."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
import json
import sys
import reloc_seam_plan as plan
import reloc_reg_stream as stream
import reloc_age as age
import reloc_lower_sites as sites
from reloc_fan_check import checked_pair

NEAR=(144056820,144056821)
CUT=143800001

def clocks(d,clock,fan):
    first,updates,end=clock
    assert first==[CUT,10324339,10332090,146477568,80,0,3,27101440]
    stop=d['stop']
    limit=first[3]-5*256
    margins=[]
    for t,pc,top in updates:
        assert CUT<t<stop and pc==0x2c846
        assert top==((t-22)//256-first[2]//256+12500)%65536
        margins.append(limit-t)
        limit=((t-22)//256+12496)*256
    assert limit+5*256==end  # Flag one prescaled tick after equality, guard of four before it.
    margins.append(limit-stop)
    thermal=[]
    for key in ('grants','bedGrants'):
        seq=d[key]
        i=bisect_right([t for t,w in seq],CUT)-1
        assert i>=0
        ts=[t for t,w in seq[i+1:]]+[stop]
        thermal.append(min(age.deadline(first[1],a)-b for a,b in zip(seq[i:],ts,strict=True)))
    assert min(*thermal,*margins)>0
    settings,edges=fan
    assert settings[-1]==[120494285,62676,80] and [v for t,pc,v in settings]==[0,0,0,80]
    assert d['commands'][7]<settings[-1][0]<d['commands'][8]
    assert sum(t<CUT for t,pc,v in edges)==15
    r=d['rows']
    b=r['22']
    last=settings[-1][0]
    for j,(t,site,value) in enumerate(edges):
        assert (site,value)==((0x2b816,0) if j%2 else (0x2b85c,32))
        assert last<t<stop
        row=b[(t-b[0][0])//4096]
        assert row[1]<t<row[-1]
        last=t
    for s in d['samples']:
        assert not s['port']&8 and s['port']&32==32*(bisect_right([e[0] for e in edges],s['t'])%2)
    assert (first[-1]-b[0][0])%4096==2816
    # Incomplete final Timer1 is not part of the interval audit.
    assert sorted(map(int,r))==[17,21,22,23,25,26]
    assert all(len(e)==4 for e in b)
    assert all(len(e)==3 for e in r['23'])
    assert all(v[-1]-v[0]<2816 for v in b)
    age.batches(dict(d,adcLost=0))  # capture requires no locked ADC loss
    timer=[z for z in r['17'] if z[0]>=d['states'][4]['at'] and len(z)==3]
    assert timer[-1][0]>d['retired'][44][0]
    t1=sites.report(sites.clocks(timer[0],timer[1:]))
    start=d['start']
    peaks=[]
    for k in ('17','21','22','23','25','26'):
        calls=[row for row in r[k] if row[0]>=CUT and len(row)>2]
        assert all(u[-1]<=v[1] and u[0]<v[0] for u,v in pairwise(calls))
        peaks.append(max(v[1]-v[0] for v in calls))
    leads=[v[2]-v[0] for v in b if v[0]>=CUT]
    pubs=[v for n,v,ch,stamp in d['published'] if CUT<=v<=stop]
    assert pubs and min(pubs)>=CUT
    return dict(thermal=thermal,watchdog=min(margins),renewals=len(updates),adc=len(pubs),
                bWrite=max(leads),selection=peaks,t1=t1,pwm=len(edges))

def result(d,placed,clock,fan):
    r=plan.check(d,placed)
    r['clock']=clocks(d,clock,fan)
    p=r['plan'];b=r['budget'];win=r['window']
    e,z=r['service']
    assert (e['p'],e['net'],e['h'],e['z'],e['dir'])==(-1,160,0,0,-1)
    assert e['prior'] and e['prior'][0][1]==-1
    assert d['retired'][43][5:8]==[159,0,0]
    assert d['retired'][43][-2:]==[0,-2]
    assert z['z']==0
    # At N59 the absolute E counter depends on the next exit rate.
    # Require the entire signed balance, not a particular pressure lead.
    net,pending,lead=d['retired'][-1][5:8]
    assert net+pending-lead==167 and 0<=lead<=16383
    assert d['retired'][-1][-5:]==[717,717,0,0,0]
    r['end']=(net,pending,lead)
    if p['decision']=='pair':
        assert (z['net'],z['p'],z['h'],z['dir'])==(169,0,6,1)
        assert not z['prior'] and z['until']<z['pulse'][0] and z['pulse'][1]==1
    else:
        assert (z['net'],z['p'],z['h'],z['dir'])==(164,-1,0,-1)
        assert z['prior']==[z['pulse']] and z['pulse'][1]==-1
    return r

def controls(d,placed,clock,fan):
    def altered(seq,i,test):
        old=seq[i]
        try:
            seq[i]+=1
            try:test()
            except AssertionError:return
            raise RuntimeError('accepted invalid input',old)
        finally:seq[i]=old
    test=lambda:clocks(d,clock,fan)
    for seq,i in ((clock[0],3),(clock[1][0],2),(fan[0][-1],2),(fan[1][1],1),
                  (d['published'][-1],2),(d['rows']['22'][-1],0)):
        altered(seq,i,test)
    test=lambda:result(d,placed,clock,fan)
    g=[x for x in d['guards'] if x[1]==59]
    for seq,i in ((g[2],3),(g[3],0),(d['acks'][44],1),(d['retired'][44],5),
                  (d['packets'][43],2),(d['samples'][-1], 'net')):
        altered(seq,i,test)
    print('negative controls rejected',12)


def scope(out):
    by={r['start']:r for r in out}
    assert len(by)==len(out)==46
    assert Counter(r['plan']['decision'] for r in out)==dict(pair=16,second=14,first=15,warmup=1)
    assert sum(not r['plan']['depth57'] for r in out)==8
    for t in NEAR:
        r=by[t]
        assert r['plan']['selected']==144159954 and r['window']['head59']==144073516
    assert by[NEAR[0]]['plan']['decision']=='pair'
    assert by[NEAR[1]]['budget']['before']=={0:6740,22:658}
    assert by[144059079]['budget']['before']=={0:7630,22:658}
    assert by[144060820]['budget']['before']=={0:8672,22:1168,23:80}
    u=by[146019566]
    end=u['plan']['retire57']
    assert end-u['window']['head59']==260 and u['plan']['published']-end==89231
    assert not u['plan']['depth57'] and u['window']['tail59']>end
    assert all(r['clock']['t1'][4]>=512 and r['clock']['t1'][5]>=17 for r in out)
    assert all(273<=r['service'][0]['pulse'][0]-r['service'][0]['t']<=275 for r in out)
    assert all(273<=r['service'][1]['pulse'][0]-r['service'][1]['t']<=355 for r in out
               if r['plan']['decision']!='pair')
    print('end',Counter(r['end'] for r in out))
    print('min heat / watchdog',*[min(r['clock']['thermal'][i] for r in out) for i in range(2)],
          min(r['clock']['watchdog'] for r in out))
    print('RX max / ADC / timer1',max(r['rxMax'] for r in out),
          sum(r['clock']['adc'] for r in out),sum(r['clock']['t1'][0] for r in out))


def run(dump,oa,on,fa,fn,pa,pn):
    stream.bind_pair((oa,on),(fa,fn))
    placed=plan.chk.verify_map(dump,oa,oa,pa)
    assert placed==plan.chk.verify_map(dump,oa,on,pn)
    starts=sorted(int(p.name) for p in pa.glob('1????????') if (pn/p.name).exists())
    assert len(starts)==46
    h=sha256()
    out=[]
    for s in starts:
        parts=[]
        for ext in ('','.clock','.pwm'):
            raw=checked_pair(pa,pn,str(s)+ext)
            h.update(raw)
            parts.append(json.loads(raw))
        d,clock,fan=parts
        assert d['start']==s
        if s==NEAR[1]:controls(d,placed,clock,fan)
        r=result(d,placed,clock,fan)
        p=r['plan']
        print('trace',s,p['decision'],p['foregroundDelta'],p['stepGap'],p['depth57'],r['rxMax'],r['clock']['thermal'],flush=True)
        out.append(r)
    scope(out)
    assert h.hexdigest()=='7f85082ad4852d19df5baa7d5517b6f99c817e410e613c3de279c1a6db81753d'
    print('SHA256',len(starts),h.hexdigest(),Counter(r['plan']['decision'] for r in out))
    print('releaseProof=False')
    return out

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=8:raise SystemExit(__doc__)
    run(*[Path(x).resolve() for x in sys.argv[1:]])
