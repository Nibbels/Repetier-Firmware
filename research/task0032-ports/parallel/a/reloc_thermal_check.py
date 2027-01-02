"""Audit the X44 fan burst, actual ADC reservations and renewal.
Arguments: objdump, 3006 1442 3007 1443 ZIPs, seam A N, thermal A N.
"""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
import reloc_seam_check as seam
from reloc_thermal_body import ANCHOR,GRID,KEYS,PINS,ADC
from parallel.c.windows_ack import TEMP,BUSY

def pins(img):
    for pc,ins in [(0x1db26,'cli'),(0x1dbb4,'out'),(0x1dc78,'st'),
                   (0x2bcb0,'cli'),(0x2bd14,'sbrs'),(0x2bd3a,'and'),
                   (0x2bd38,'st'),(0x2c846,'sts'),(0x2c876,'wdr')]:
        assert img.code[pc][1]==ins
    assert PINS==[0x3516a,0x2bcb0,0x2bcb0,0x3543c,0x2c846,0x2c876,0x35440]

def overlap(i,row,d,clock,fan):
    start,stop=i['port']['t'],row['stop']['t']
    assert d['start']==row['start']==ANCHOR
    for k in KEYS:
        if k in ('sent','acked'):
            assert d['packets' if k=='sent' else 'acks'][43:43+len(row[k])]==row[k]
        elif k=='received':
            assert [[a,c] for a,b,c in d['reads'] if start<=b<stop]==row[k]
        else:
            field={'e_edges':'extruder','eBook':'book','temps':'temperatures',
                   'bedgrants':'bedGrants','txs':'txSelections'}.get(k,k)
            data=fan[1] if k=='pwm' else d[field]
            assert [v for v in data if start<=(v if k=='commands' else v[int(k=='published')])<stop]==row[k],k
    for k,group in row['rows'].items():
        assert group==[v for v in d['rows'][k] if start<=v[1]<stop],k
    assert clock[1][-1][0]==row['points'][4]['t']+2 and clock[2]==row['clock']
    assert i['due']==((clock[1][-2][0]-22)//256+12501)*256
    assert i['epoch']==clock[0][1] and i['epochs']['5']==clock[0][2]
    for k,field,j in [('previous','17',1),('heat','grants',0),('bed','bedGrants',0),
                      ('pub','published',1),('last','retired',0),('fan','pwm',0)]:
        data=fan[1] if field=='pwm' else d['rows']['17'] if field=='17' else d[field]
        assert [v for v in data if v[j]<start][-1]==i[k]
    assert len([r for r in d['rows']['23'] if r[-1]<start])==8930
    assert i['ports']==[93,93] and i['b']==33211 and start==146359003
    assert [v[2:] for v in d['published'] if v[0] in (33152,33184)]==[[0,9129],[1,9137]]

def receive(i,d,frames):
    wire=[]
    assert len(d['sent'])==5+len(d['acked'])
    for j,(n,x,y) in enumerate(d['sent']):
        assert n==58+j and y-x==640*len(frames[n])
        earliest=d['sent'][j-1][2] if j else d['start']
        if j>=5:earliest=max(earliest,d['acked'][j-5][1]+640)
        assert x==earliest
        wire.extend([[x+640*k,c] for k,c in enumerate(frames[n],1)])
    end=d['stop']['t']
    assert d['received']==[r for r in wire if r[0]<=end]==[[a,c] for a,b,c in d['reads']]
    assert d['next']==wire[len(d['reads']):len(d['reads'])+1]
    heads=[];tails=[];fifo=[];pops=[]
    peak=0
    for t,addr,old,new,pc,q in d['storage']:
        if addr in (0x62e,0x62f):
            seq=heads if addr==0x62e else tails
            assert old==(93+len(seq))%256 and new==(old+1)%256
            assert pc==(0x339fa if addr==0x62e else 0x2ceda)
            seq.append(t)
            assert len(tails)<=len(heads)<=len(tails)+255
            peak=max(peak,len(heads)-len(tails))
        else:
            assert addr==0x16f4
            assert old==len(fifo)-len(pops) and 0<=new<=2
            if pc==0x2db18:
                assert new==old+1
                fifo.append(t)
            else:
                assert pc==0x2cc5c and new==old-1
                pops.append(t)
    for (x,y,v),(f,u,t),head in zip(d['reads'],d['rows']['25'],heads,strict=True):
        assert x==f<=u and y==u+33 and head==u+55 and t==u+82 and y-f<1280
    assert len(pops)<=len(d['commands'])<=len(fifo)
    for j,cmd in enumerate(d['commands']):
        out=pops[j] if j<len(pops) else end+1
        assert fifo[j]<cmd<out
    for p in d['points']+[d['stop']]:
        t=p['t']
        a=bisect_right(tails,t);b=bisect_right(heads,t)
        assert p['rx']==bytes(c for x,c in wire[a:b]).hex()
        assert p['fifo']==[[x,c] for x,u,c in d['reads'] if x<=t<u]
        assert p['lines']==bisect_right(fifo,t)-bisect_right(pops,t)
        assert p['n']==57+bisect_right(d['commands'],t)
        assert not p['loss'] and not p['irq']
    return peak

def pairs(d):
    # A byte ending at RETI belongs to the group still in service.
    rows=d['rows']['25']
    result=[]
    j=0
    while j<len(rows):
        n=j+1
        while n<len(rows) and rows[n][0]<=rows[n-1][-1]:n+=1
        assert n-j<=2
        if n==j+2:
            last=rows[j+1][-1]
            following=rows[n:n+1] if n<len(rows) else d['next']
            span=last-rows[j][0]
            assert span<1280
            gap=following[0][0]-last if following else None
            if gap is not None:assert gap>=1280-span
            result.append((span,gap))
        j=n
    return result

def send(i,d):
    writes=[(t,v) for t,pc,a,v,*_ in d['txevents'] if a==0xc6]
    output=bytes(v for t,v in writes)
    assert d['tx']==output.hex()
    assert not any(k in output for k in (b'Resend',b'Error:',b'Skip'))
    active=[]
    for (f,u,v),(at,pc,chosen) in zip(d['rows']['26'],d['txs'],strict=True):
        assert f<=u==at and chosen in (17,26) and v-u in (61,74)
        if v-u==74:active.append(u)
    assert [u+42 for u in active]==[t for t,c in writes]
    ends=[i['port']['udrEnd']]
    acks=[];pos=0
    for j,(t,c) in enumerate(writes):
        assert t>=ends[-1]-640
        ends.append(max(ends[-1],t)+640)
        if c==10:
            line=output[pos:j+1]
            pos=j+1
            if line.startswith(b'ok '):
                n=58+len(acks)
                assert line==b'ok %d\r\n'%n
                acks.append([n,ends[-1]])
            else:assert line in (BUSY,TEMP),line
    assert acks==d['acked']
    times=[t for t,c in writes]
    for p in d['points']+[d['stop']]:
        assert p['udrEnd']==ends[bisect_right(times,p['t'])]
    return active

def timing(i,d):
    r=d['rows']
    assert sorted(map(int,r))==[17,21,22,23,25,26] and not r['21']
    assert not any(d[k] for k in ('eBook','e_edges','pulses','pwm'))
    for t,q,*v in d['retired']:
        assert q in (3,4) and v==[5134,194,717,163,0,0,717,717,0,0,0]
    a=i['port'];z=d['stop']
    assert a['timer']==r['17'][0][0]
    info=seam.sites.report(seam.sites.clocks(i['previous'],r['17']))
    assert r['17'][-1][-1]<=z['t']<z['timer']
    for k,key,step in [('22','b',4096),('23','o',16384)]:
        assert [v[0] for v in r[k]]==list(range(a[key],z['t']+1,step))
        assert z[key]==r[k][-1][0]+step
        for row in r[k]:
            assert row[0]<=row[1]<row[-1]<=z['t']
            assert row[-1]<row[0]+(2816 if k=='22' else step)
            if k=='22':assert row[1]<row[2]<row[-1]
    assert [p[0] for p in d['published']]==[33216,33248]
    assert r['22'][33248-i['b']-1][0]==ADC
    for n,t,ch,word in d['published']:
        row=r['22'][n-i['b']-1]
        assert row[1]<t<row[-1] and ch==(n//32-1)%3
        assert word==(8930+sum(v[-1]<=t for v in r['23']))*128//125
    for p in d['points']+[z]:
        assert p['xyz']==[5134,194,717] and p['net']==163 and p['z']==[717,717,0,0,0]
        assert p['port']&40==32 and p['timsk0']==5
        assert p['adc']==1037+sum(v[1]<=p['t'] for v in d['published'])
    assert [p['pc'] for p in d['points']]==PINS
    R,H,B,W,L,F,E=[p['t'] for p in d['points']]
    assert R<H<B<W<L<F<E<=z['t'] and F-L==51
    spans=sorted((v[1],v[-1]) for g in r.values() for v in g if W<=v[1]<L)
    assert all(v<=L for u,v in spans)
    assert L-W-sum(v-u for u,v in spans)==183
    # Account for the union. Neither of the two calls in the exceptional
    # window contains another selected IRQ.
    if d['start']==146472320:
        assert spans==[(146477660,146478283),(146478285,146478367)]
        assert L-W==888
    else:assert not spans
    assert d['controllers']==[[R,len(d['points'][0]['tx'])//2]]
    assert d['clock']==((L+2-22)//256+12501)*256
    margins=[min(i['due']-L-2,d['clock']-z['t'])-5*256]
    assert len(d['temps'])==len(d['offers'])==2
    for ch,(key,name,t,limit) in enumerate([('heat','grants',H,B),('bed','bedgrants',B,W)]):
        g,=d[name]
        assert d['offers'][ch][1:]==[0,ch,250 if ch==0 else 255]
        assert d['temps'][ch]==[t,0,6,d['points'][ch+1]['motion'],5]
        assert d['offers'][ch][0]<t<g[0]<limit
        margins.append(min(seam.age.deadline(i['epoch'],i[key])-g[0],
                           seam.age.deadline(i['epoch'],g)-z['t']))
    assert min(margins)>0
    return margins,info

def reservations(i,d):
    assert len(d['samples'])==8
    pub=d['published'][1]
    result=None
    ages=[]
    for ch in range(2):
        a,b,c,e=d['samples'][4*ch:4*ch+4]
        assert [x[1] for x in (a,b,c,e)]==[0x1db26,0x1dbb4,0x2bd14,0x2bd3a]
        assert all(x[2:4]==[ch,8615] for x in (a,b,c,e))
        h=d['points'][ch+1]['t']
        g=d['bedgrants' if ch else 'grants'][0][0]
        assert d['points'][ch]['t']<a[0]<b[0]<h<c[0]<e[0]<g
        assert b[0]-a[0]==161 and c[0]-h==212
        def current(t):
            if ch:return [6150,9137]
            return [7174,pub[3]] if t>pub[1] else [5638,9129]
        for x in (a,b,c,e):assert x[7:9]==current(x[0])
        stamp,ms=a[7:9]
        assert a[4:7]==[255,0,3]
        assert b[4:]==[ch,stamp,31,stamp,ms,ms,stamp]
        changed=stamp!=c[7]
        assert c[4:7]==[ch,stamp,15 if changed else 31] and c[9]==stamp
        assert e[4:7]==[ch,stamp,7 if changed else 5] and e[9]==stamp
        assert e[0]-c[0]==(30 if changed else 34)
        base=i['epoch']//256
        assert (h//256-base)%65536<=c[10]<=(c[0]//256-base)%65536
        assert 0<=(c[10]-stamp)%65536<=6250
        ages.append((c[10]-stamp)%65536)
        if not ch:
            if changed:
                assert b[0]<pub[1]<h
                result='reserved'
            elif stamp==7174:
                assert pub[1]<a[0]
                result='new'
            else:
                assert e[0]<pub[1]
                result='old'
    return result,ages

def verify(i,d,frames):
    margins,info=timing(i,d)
    peak=receive(i,d,frames)
    tx=send(i,d)
    kind,ages=reservations(i,d)
    R,H,B,W,*_=[v['t'] for v in d['points']]
    a=d['published'][1][1]
    rx=[x for x,u,c in d['reads'] if R<=x<W]
    active=sum(R<=u<W for u in tx)
    joint=bool(rx and active and R<=a<W)
    near=min((abs(x-a) for x in rx),default=1000000)
    rank=(int(bool(rx) and R<=a<W),int(bool(rx) and any(R<=u<W for f,u,v in d['rows']['26'])),
          int(bool(rx)),int(R<=a<W),-near,len(rx),-d['start'])
    if d['start'] in (146449371,146449372):
        b=d['rows']['22'][36];o=d['rows']['23'][9]
        assert (b[0],o[0])==(146509312,146509248)
        if d['start']==146449371:
            assert d['samples'][0][0]<o[0]<b[0]<d['samples'][1][0]<b[1]<a<b[-1]<o[1]
            assert kind=='reserved' and d['published'][1][-1]==9153
        else:
            assert o[1]<b[0]<o[-1]<b[1]<a<b[-1]<d['samples'][0][0]
            assert kind=='new' and d['published'][1][-1]==9154
        assert joint
    return dict(s=d['start'],margins=margins,info=info,kind=kind,ages=ages,
          rx=len(d['reads']),peak=peak,lag=max(u-x for x,u,c in d['reads']),
          joint=joint,active=active,near=near,rank=rank,pairs=pairs(d),bmax=max(t-f for f,u,t,v in d['rows']['22']),
          r=R,delay=W-R,pub=a,lost=d['stop']['loss'],read=d['samples'][0][0])

def controls(i,d,frames):
    assert d['start']==146449280
    for v,key in [(d['samples'][1],5),(d['samples'][2],6),(d['samples'][3],6),
                  (d['samples'][4],8),(d['published'][1],3),(d['grants'][0],1),
                  (d['bedgrants'][0],1),(d['points'][4],'t'),(d,'clock'),
                  (d['rows']['22'][36],2),(d['rows']['23'][9],0),(d['rows']['25'][0],2),
                  (d['acked'][0],1),(d['sent'][5],1),(d['reads'][0],2),
                  (d['storage'][0],0),(d['points'][2],'net'),(d['rows']['17'][0],0)]:
        old=v[key]
        try:
            v[key]=old+(13 if v in (d['grants'][0],d['bedgrants'][0]) else 1)
            if v is d['rows']['22'][36]:v[key]=v[3]
            try:verify(i,d,frames)
            except AssertionError:continue
            raise RuntimeError('accepted invalid input',v,key)
        finally:v[key]=old
    print('negative controls rejected',18)

def summary(out):
    joint=[v for v in out if v['joint']]
    print('starts',len(out),'reads',sum(v['rx'] for v in out),'timer1',sum(v['info'][0] for v in out))
    print('all',Counter(v['kind'] for v in out),'joint',len(joint),Counter(v['kind'] for v in joint))
    print('margins watchdog, extruder, bed',*[min(v['margins'][j] for v in out) for j in range(3)])
    print('age',*[max(v['ages'][j] for v in out) for j in range(2)])
    print('timer1 margins',*[min(v['info'][j] for v in out) for j in (4,5)])
    print('maxima',[(k,max((v[k],-v['s']) for v in out)) for k in ('lag','peak','bmax','delay')])
    print('joint distances',min((v['near'],v['s']) for v in joint),
          'UDR',max(v['lag'] for v in joint),'productive',min(v['active'] for v in joint))
    print('joint age',*[max(v['ages'][j] for v in joint) for j in range(2)])

def run(dump,oa,on,fa,fn,la,ln,pa,pn):
    seam.stream.bind_pair((oa,on),(fa,fn))
    chk=seam.plan.chk
    placed=chk.verify_map(dump,oa,oa,pa)
    for app,long,short in ((oa,la,pa),(on,ln,pn)):
        assert chk.verify_map(dump,oa,app,short)==placed
        for name in ('map.json','loader.hex'):
            seam.checked_pair(short,long,name)
        img,*_=chk.cap.load(dump,oa,app)
        pins(img)
    frames=chk.log.transport.profile()
    trace,clock,fan=[json.loads(seam.checked_pair(la,ln,str(ANCHOR)+ext)) for ext in ('','.clock','.pwm')]
    seam.result(trace,placed,clock,fan)
    initial=seam.checked_pair(pa,pn,'initial.json')
    i=json.loads(initial)
    digest=sha256(initial)
    out={}
    dense=range(146448960,146449600)
    for name,starts in [('grid',GRID),('dense',dense)]:
        raw=seam.checked_pair(pa,pn,name+'.jsonl')
        digest.update(raw)
        here=[]
        for s,line in zip(starts,raw.splitlines(keepends=True),strict=True):
            d=json.loads(line)
            assert d['start']==s and d['releaseProof'] is False
            if s in (GRID[0],GRID[-1],ANCHOR):
                assert seam.checked_pair(pa,pn,str(s))==line
            if s==ANCHOR:overlap(i,d,trace,clock,fan)
            if s in out:
                assert s==146449280 and sha256(line).digest()==best_hash
                controls(i,d,frames)
            elif s==146449280:best_hash=sha256(line).digest()
            item=verify(i,d,frames)
            here.append(item)
            out[s]=item
        print(name)
        summary(here)
        best=max(v['rank'] for v in here)
        if name=='grid':assert -best[-1]-320==dense.start
        else:assert -best[-1]==146449453
    assert [v['s'] for v in here if v['kind']=='reserved']==list(range(146449273,146449372))
    assert len(out)==871 and sum(v['rx'] for v in out.values())==85852
    assert Counter(v['kind'] for v in out.values() if v['joint'])==dict(new=82,reserved=125,old=15)
    assert max(v['lag'] for v in out.values())==808 and max(v['peak'] for v in out.values())==95
    assert digest.hexdigest()=='c5ef29962838624d67d5258dece629d143dafc47374576b9ce9cc6faae14bcc0'
    groups=[p for v in out.values() for p in v['pairs']]
    assert len(groups)==348 and max(p[0] for p in groups)==940
    assert min(g for t,g in groups if g is not None)==340
    assert (940,340) in out[146362240]['pairs']
    print('unique')
    summary(out.values())
    print('SHA256',digest.hexdigest(),'releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:raise SystemExit(__doc__)
    run(*[Path(x).resolve() for x in sys.argv[1:]])
