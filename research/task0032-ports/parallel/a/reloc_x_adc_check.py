"""X44 N197: two raw directories and the common prefix up to the delayed byte.
Arguments: firmware checkout, objdump, 3006 1442 3007 1443, two sweep folders, steady, steady.t5.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import reloc_x_check as base
import reloc_x_adc_body as body
import reloc_x_prices as pc

phase=base.phase
stream=phase.stream
BYTES=base.window.frames.make('buffer')[1][182]
assert len(BYTES)==19 and BYTES[2:4]==b'\xc5\x00'


def before(d,ref):
    assert d['acked']==ref['acks'][:178] and d['acked'][-1]==[192,182876485]
    assert d['sent'][:-1]==ref['packets'][:182] and d['sent'][-1]==[197,body.LATE,body.LATE+12160]
    assert ref['packets'][182]==[197,body.FIRST-640,body.FIRST-640+12160]
    assert d['commands']==ref['commands'][:185]
    for k in ('received','reads','eBook','retired','e_edges','pulses','grants','bedgrants','txevents','published'):
        key={'eBook':'book','e_edges':'extruder','bedgrants':'bedGrants'}.get(k,k)
        def early(rows):
            return [r for r in rows if r[int(k=='published')]<body.FIRST]
        assert early(d[k])==early(ref[key]),k
    assert d['received']==[[a,v] for a,t,v in d['reads']]
    assert d['received'][-1]==[181659677,189]
    for k in d['rows']:
        def entry(rows):
            return [[t for t in r if t<body.FIRST] for r in rows if r[0]<body.FIRST]
        assert entry(d['rows'][k])==entry(ref['rows'][k]),k
    assert d['grants'][-1]==[181703758,26591] and d['bedgrants'][-1]==[181711183,26620]
    assert d['cut']==d['port']['t']
    assert d['rows']['22'][-1][0]+4096==d['port']['b']
    assert d['rows']['23'][-1][0]+16384==d['port']['o']
    a=d['port']
    assert a['xyz']==[5132,194,1792] and a['z']==[1792,1792,0,0,0]
    assert (a['motion'],a['lines'],a['net'],a['adc'])==(40,1,537,1319)
    assert a['t']==183302275 and a['e'].startswith('00000600')
    assert bytes.fromhex(a['rx'])==b''.join(base.window.frames.make('buffer')[1][178:182])
    assert not a['fifo'] and not a['irq'] and not a['loss']
    tick=d['rows']['22'][391*108-1]
    assert tick[0]==183291392 and tick[-1]<a['t']
    return a


def balance(s):
    p,h=struct.unpack_from('<hh',bytes.fromhex(s['e']))
    return s['net']+p-h


def verify(q,start,anchor,limits,*,fan=0):
    assert q['start']==start
    stop=q['stop'];points=q['points']
    assert [s['pc'] for s in points]==body.PINS and not q['commands']
    assert points[0]==anchor
    t=stop['t'];r=anchor['t']
    assert r<=start and r<t<body.LATE
    assert all(x['t']<y['t'] for x,y in zip(points,points[1:]))
    assert t>=points[-1]['t']
    rows=q['rows']
    assert set(rows)=={'17','21','22','23','25','26'} and not rows['26']
    assert all(x[2] in (0x3516a,0x2bcb0) for x in q['txevents'])
    pos=16 if fan else 4
    assert q['txevents']==[[x['t'],x['pc'],x['pc'],0,pos,pos,152,x['motion'],x['timsk0'],185]
                           for x in points[:3]]
    assert t-183291392<1597184
    for i,k in enumerate(('grants','bedgrants')):
        (at,target),=q[k]
        assert at==points[1+i]['t']+(308,314)[i]
        assert (target-at//256+10324339//256)&65535 in (12499,12500)
        assert at<limits[i]
    assert t<limits[-1]
    wire=[[start+640*i,c] for i,c in enumerate(BYTES,1)]
    rx=rows['25'];reads=q['reads']
    assert q['received']==[x for x in wire if x[0]<=t]==[[a,c] for a,b,c in reads]
    for (a,b,c),(f,u,v) in zip(reads,rx,strict=True):
        assert a==f and u+33==b and v==u+82 and b-a<1280
    assert not stop['fifo'] and not stop['irq']
    for s in points+[stop]:
        assert not s['tx'] and not s['loss'] and s['ctrl']==152 and not s['irq']
        assert s['n']==192 and s['lines']==anchor['lines'] and s['timsk0'] in (5,7)
        done=[[a,c] for a,b,c in reads if b<=s['t']]
        assert done+s['fifo']==[w for w in wire if w[0]<=s['t']]
        assert bytes.fromhex(s['rx'])==bytes.fromhex(anchor['rx'])+bytes(c for a,c in done)
        assert s['motion']==anchor['motion']-sum(e[0]<s['t'] for e in q['retired'])
        assert s['net']==anchor['net']+sum(sign for when,sign,high,_ in q['e_edges'] if high and when<s['t'])
        assert balance(s)==balance(anchor)+sum(e[0]<s['t'] for e in q['eBook'])
        assert s['adc']==anchor['adc']+sum(x[1]<s['t'] for x in q['published'])
    assert len(q['retired'])==1 and q['retired'][0][1:]==[39,5134,194,1792,537,0,6,1792,1792,0,0,0]
    assert all(x['z']==anchor['z'] for x in points+[stop])
    assert all(x[1]==0x36e7e and any(u<x[0]<v for f,u,v in rows['17']) for x in q['eBook'])
    assert len(q['pulses'])==2*len(rows['17'])
    for i,(f,u,v) in enumerate(rows['17']):
        a,b=q['pulses'][2*i:2*i+2]
        assert a[1:]==[0,True,True,0x37024,185] and b[1:]==[0,True,False,0x37326,185]
        assert u<a[0]<b[0]<v
    for k in range(3):
        assert stop['xyz'][k]==anchor['xyz'][k]+sum((1 if sign else -1)
            for when,axis,sign,up,*_ in q['pulses'] if up and axis==k)
    assert len(q['e_edges'])%2==0
    for (a,d,up,n),(b,e,down,m) in zip(q['e_edges'][::2],q['e_edges'][1::2],strict=True):
        assert up and not down and d==e and n==m==185 and b-a==31
        assert any(u<a<b<v for f,u,v in rows['21'])
    busy=[]
    for k,events in rows.items():
        prev=r
        for f,u,*mid,v in events:
            assert f<=u<v<=t and prev<=u and len(mid)==(k=='22')
            prev=v
            if k!='17':busy.append((u,v))
    busy.sort()
    assert all(v<=s for (_,v),(s,_) in zip(busy,busy[1:]))
    for _,u,v in rows['17']:
        assert all(e<=u or v<=s or u<s<e<v for s,e in busy)
    outer=[(u,v) for f,u,v in rows['17']]
    union=sorted(outer+[(u,v) for u,v in busy if not any(a<u<b for a,b in outer)])
    fg=[]
    for a,b in zip(points,points[1:]):
        x,y=a['t'],b['t']
        assert not any(u<x<v or u<y<v for u,v in union)
        fg.append(y-x-sum(v-u for u,v in union if x<=u<y))
    assert fg[0] in (6698,6710) and fg[1:]==[6834,624,183,51,15],fg
    assert rows['17'][0][0]==anchor['timer'] and stop['timer']>t
    assert len(q['published'])==1 and q['published'][0][0]==42240
    assert q['published'][0][2]==2
    # The overflow at B-64 can be served on either side of the ADC store.
    (ov,)=((u,v) for f,u,v in rows['23'] if f==body.B-64)
    pub=q['published'][0]
    assert pub[3]==11455+int(ov[1]<pub[1])
    prices=[]
    for k,step,key,first in [('22',4096,'b',phase.FIRST_B),('23',16384,'o',phase.FIRST_O)]:
        assert [x[0] for x in rows[k]]==list(range(anchor[key],stop[key],step))
        assert stop[key]>=t
        for f,u,*mid,v in rows[k]:
            n,rem=divmod(f-first,step);n+=1
            assert rem==0 and u+5-f<step
            if k=='22':
                assert u<mid[0]<v<f+2816
                if n%32==0:assert f==body.B and u<q['published'][0][1]<v
            c=stream.stream.timer_cost(int(k),n,n%32==0)
            assert v-u<=c
            prices.append((int(k),n,f,u,v,c))
    for f,u,v in rows['21']:
        edges=[a for a,d,up,n in q['e_edges'] if up and u<a<v]
        assert f<=u<v<f+16384 and v-u==(231 if edges else 145)
        assert not edges or edges==[u+115]
        prices.append((21,0,f,u,v,262))
    i=0;pairs=bounded=cut=over=0;worst=limit=wide=peak=fan_limit=0
    inside=last=inside_max=inside_bound=0
    while i<len(rx):
        x,u,v=rx[i];j=i+1
        while j<len(rx) and rx[j][0]<=v:
            v=rx[j][-1];j+=1
        assert j-i<=2 and v-x<1280
        pairs+=j-i-1
        worst=max(worst,v-x)
        if x+1280>=t:
            cut+=1;i=j;continue
        hits=[(k,n,f-x,s-x,e-x,c,e-s) for k,n,f,s,e,c in prices if x<e and f<x+1280]
        rest=v-x-82*(j-i)-sum(min(e,v-x)-max(s,0) for k,n,f,s,e,c,z in hits if s<v-x)
        assert rest>=0
        if len({r[0] for r in hits})!=len(hits):
            over+=1;i=j;continue
        _,coarse,_=stream.price(rest,hits)
        if coarse>=1280:
            wide+=1;peak=max(peak,rest)
            if not fan:assert {(k,n,z) for k,n,f,s,e,c,z in hits}=={(22,42240,490),(23,11188,80),(21,0,145)}
        # Only use the branch price with a matching linked PC path. A
        # different branch or different residual needs its own bound.
        tight=[]
        for k,n,f,s,e,c,z in hits:
            if k==22 and n==42240:c=534 if fan else 517
            if k==21:c=z
            assert z<=c,(k,n,z,c)
            tight.append((k,n,f,s,e,c,z))
        _,bound,marker=stream.price(rest,tight)
        # Change only B's cost budget. No inference about U, COMPA
        # or re-timing in a different print with the part fan running.
        other=[(k,n,f,s,e,534 if k==22 and n==42240 else c,z)
               for k,n,f,s,e,c,z in tight]
        _,alternate,why=stream.price(rest,other)
        if why is not None and len(why)==4:assert j-i==1 and rx[i][1]-x<=rest
        assert v-x<=alternate<1280
        fan_limit=max(fan_limit,alternate)
        assert v-x<=bound
        if marker is not None and len(marker)==4:assert j-i==1 and rx[i][1]-x<=rest
        if j==i+2:
            if j<len(rx):
                assert rx[j][0]==x+1280
                inside+=1
                inside_max=max(inside_max,v-x)
                inside_bound=max(inside_bound,bound)
            else:last+=1
        if bound>=1280:over+=1
        else:limit=max(limit,bound);bounded+=1
        i=j
    assert bounded+cut+over==len(rx)-pairs
    interior=dict(inside=inside,last=last,insideMax=inside_max,insideBound=inside_bound) if fan else {}
    return dict(**interior,count=len(rx),both=pairs,wide=wide,peak=peak,bounded=bounded,cut=cut,open=over,
                age=max((b-a for a,b,c in reads),default=0),group=worst,bound=limit,fanBudget=fan_limit,
                UDR2=sum(b-a>=640 and i+1<len(reads) for i,(a,b,c) in enumerate(reads)),
                ties=sum(b-a==640 and i+1<len(reads) for i,(a,b,c) in enumerate(reads)),
                reti=max((v-f for f,u,v in rx),default=0),
                X=sum(p[1]==0 and p[3] for p in q['pulses']),book=len(q['eBook']),
                pulses=len(q['e_edges'])//2,A=len(rows['21']),
                adcRX=int(any(f<=q['published'][0][1]<v for f,u,v in rx)),
                eRX=int(any(f<=ue<ve<=v or ue<=f<ve for f,u,v in rx for fe,ue,ve in rows['21'])),
                pulseRX=int(any(f<=high<v for f,u,v in rx for high,sign,rise,n in q['e_edges'] if rise)),
                pubEarly=int(pub[3]==11455),pubLag=pub[1]-body.B,
                Aage=max(u-f for f,u,v in rows['21']),
                fg=fg[0],margin1=limits[0]-q['grants'][0][0],margin2=limits[1]-q['bedgrants'][0][0],
                margin5=limits[2]-t,
                first=points[1]['t']-r,second=points[2]['t']-r,
                B=max(u+5-f for f,u,w,v in rows['22']),O=max(u+5-f for f,u,v in rows['23']),
                T1=max(u-f for f,u,v in rows['17']),T1end=max(v-f for f,u,v in rows['17']),
                feed=points[-2]['t']-r,end=t-r)


def controls(q,anchor,limits,*,fan=0):
    paths=[('start',),('reads',0,1),('rows','25',0,2),('rows','22',0,0),
           ('received',0,1),('points',3,'t'),('pulses',0,1),('txevents',1,3),
           ('bedgrants',0,0),('points',1,'adc'),('eBook',0,1),('e_edges',1,0),
           ('published',0,3),('stop','net'),('retired',0,1),('stop','z',0)]
    for path in paths:
        bad=deepcopy(q);obj=bad
        for k in path[:-1]:obj=obj[k]
        obj[path[-1]]+=1
        try:verify(bad,q['start'],anchor,limits,fan=fan)
        except AssertionError:continue
        raise AssertionError(path)
    print('mutations rejected',len(paths))


def path_controls(whole,tail,checked,*,fan=0):
    for k in ('fan','ap','bp'):
        bad=deepcopy(tail)
        if k=='fan':bad[k][0]=1
        if k=='ap':bad[k][1][0]=88
        if k=='bp':bad[k][bad[k].index(0x2b814 if fan else 0x2b816)]=0x2b816 if fan else 0x2b814
        try:pc.verify(whole,bad,checked,fan=fan)
        except AssertionError:continue
        raise AssertionError(k)
    print('path mutations rejected',3)


def join(q,tail,anchor,limits,checked,*,fan=0,late=body.LATE):
    assert q['start']==tail['start']
    cut=q['stop'];t=cut['t'];end=tail['stop']
    assert cut==q['points'][-1] and t<=end['t']
    assert set(q['rows'])==set(tail['rows'])
    whole=dict(start=q['start'],stop=end,points=q['points'],
               rows={k:v+tail['rows'][k] for k,v in q['rows'].items()},
               **{k:q[k]+tail[k] for k in body.KEYS})
    for k,v in q['rows'].items():
        assert all(r[-1]<=t for r in v) and all(t<=r[1] for r in tail['rows'][k])
    if q['start']!=late:
        assert len(whole['reads'])==19 and end['t']>q['start']+12160+1280
    pc.verify(whole,tail,checked,fan=fan)
    info=verify(whole,q['start'],anchor,limits,fan=fan)
    assert not info['cut'] and not info['open']
    lag=0
    if cut['timer']<t:
        f,u,v=tail['rows']['17'][0]
        assert q['rows']['25'][-1][1]<f<t==q['rows']['25'][-1][2]
        assert f==cut['timer'] and u>=t
        lag=u-f
    info.update(readLater=len(tail['reads']),lateT1=lag,tail=end['t']-t,
                delay=t-anchor['t'],WDRbytes=len(q['reads']))
    return whole,info


def run(tree,dump,oa,on,fa,fn,pa,pn,steady,timer,prefix=False):
    assert sha256(Path(base.cap.__file__).read_bytes()).hexdigest()==phase.C_PIN
    stream.bind_pair((oa,on),(fa,fn))
    assert base.cc.verify_map(dump,oa,oa,pa)==base.cc.verify_map(dump,oa,on,pn)
    assert sha256(steady.read_bytes()).hexdigest()=='306f38218d119df5b96d08e309a0454e232e24eb79505723a5da2d6d05ae44f4'
    assert sha256(timer.read_bytes()).hexdigest()=='e95e70bc5bdbdaaf2695a9734cc20c08ed3f98ce480f990395cc34c9194b301e'
    ref=json.loads(steady.read_bytes());t5=json.loads(timer.read_bytes())
    base.audit(ref,t5)
    assert t5['renewals'][106][4]==181711656
    early=(pa/'prefix.json').read_bytes()
    assert early==(pn/'prefix.json').read_bytes() and not pa.samefile(pn)
    assert sha256(early).hexdigest()=='1b46fd7dfc2b9e261caa9c7fac1dbb203315e386506616832eba2589676b42b3'
    assert not (pa/'samples.jsonl').samefile(pn/'samples.jsonl')
    d=json.loads(early);anchor=before(d,ref)
    print('common cut',anchor['t'],'prefix digest',sha256(early).hexdigest())
    limits=[base.deadline(ref['timer3'],d[k][-1]) for k in ('grants','bedgrants')]
    limits.append((181711656//256+12496)*256)
    print('old limits',limits)
    pc.schedule(d,ref['wrap'])
    checked=pc.prices(tree,fa,fn)
    assert not (pa/'tail.jsonl').samefile(pn/'tail.jsonl')
    h=sha256();g=sha256();stats=[]
    with ((pa/'samples.jsonl').open('rb') as aa,(pn/'samples.jsonl').open('rb') as nn,
          (pa/'tail.jsonl').open('rb') as ta,(pn/'tail.jsonl').open('rb') as tn):
        first=aa.readline()
        assert first==nn.readline()
        h.update(first);ctrl=json.loads(first)
        aux=ta.readline()
        assert aux==tn.readline() and ctrl['start']==body.LATE
        g.update(aux)
        print('control',join(ctrl,json.loads(aux),anchor,limits,checked)[1])
        for group in body.starts(ctrl):
            count=0
            for i in range(640):
                a,n,at,nt=aa.readline(),nn.readline(),ta.readline(),tn.readline()
                if prefix and not all(s.endswith(b'\n') for s in (a,n,at,nt)):break
                assert a==n and at==nt and a.endswith(b'\n') and at.endswith(b'\n'),(group,i)
                h.update(a);g.update(at)
                q=json.loads(a);tail=json.loads(at)
                assert q['start']==group+i
                whole,result=join(q,tail,anchor,limits,checked)
                if not stats:
                    controls(whole,anchor,limits)
                    path_controls(whole,tail,checked)
                if q['start']==183334698:
                    assert whole['rows']['25'][8:11]==[[183340458,183341464,183341546],
                                                          [183341098,183341603,183341685],
                                                          [183341738,183341836,183341918]]
                    assert [183340544,183340574,183340657,183341064] in whole['rows']['22']
                    assert [183341056,183341065,183341210] in whole['rows']['21']
                    assert [183340480,183341211,183341291] in whole['rows']['23']
                    assert [result[k] for k in ('peak','group','bound')]==[348,1227,1259]
                    assert result['fanBudget']==1276
                stats.append((group+i,result))
                count+=1
            if count:
                data=stats[-count:]
                print('group',group,'count',count,'read',sum(v['count'] for s,v in data),
                      'pairs',sum(v['both'] for s,v in data),
                      'age',max(v['age'] for s,v in data),'group end',max(v['group'] for s,v in data),
                      'open',sum(v['open'] for s,v in data))
            if count<640:break
        if not prefix:assert not any(f.read(1) for f in (aa,nn,ta,tn))
    assert (prefix or len(stats)==2560) and stats
    print('prefix',prefix,'samples',len(stats),'SHA256 incl control',h.hexdigest())
    print('tail digest',g.hexdigest())
    if not prefix:
        assert h.hexdigest()=='df20408eff005c8efbe678c9130d07205d4f3b9650d9dfd5f9a51a8b3a59df9f'
        assert g.hexdigest()=='ed5769bd3590f55f9cef6a744c5b17cec543fb34d83b9d7c0338a5f8a3264aa4'
        def by(func,keys):
            return [func(v[k] for _,v in stats) for k in keys.split()]
        assert by(sum,'count bounded both wide UDR2 ties open cut')==[48640,47846,794,287,649,2,0,0]
        assert by(sum,'adcRX eRX pulseRX pubEarly readLater')==[509,1414,808,1264,362]
        assert by(max,'age reti group bound peak B O Aage T1 T1end')==[1039,1088,1227,1259,348,397,870,502,313,5204]
        assert by(max,'fanBudget')==[1276]
        assert by(min,'margin1 margin2 margin5')==[1565398,1543669,1541531]
        assert by(max,'lateT1 tail delay end')==[15,2861,66786,66786]
        assert by(max,'book pulses A')==by(min,'book pulses A')==[2,3,6]
        assert [sum(v['WDRbytes']==n for _,v in stats) for n in (16,17,19)]==[110,16,2434]
        assert [s for s,v in stats if v['lateT1']]==list(range(183353419,183353424))
    for k in stats[0][1]:
        data=[(v[k],s) for s,v in stats]
        high=max(val for val,_ in data)
        print(k,'min',min(data)[0],'max',high,'first',next(i for v,i in data if v==high),
              'sum',sum(v for v,i in data),'nonzero',sum(v>0 for v,i in data))
    print('releaseProof=False')


if __name__=='__main__':
    args=sys.argv[1:];prefix='--prefix' in args
    if prefix:args.remove('--prefix')
    if not __debug__ or len(args)!=10:raise SystemExit(__doc__)
    run(*map(Path,args),prefix=prefix)
