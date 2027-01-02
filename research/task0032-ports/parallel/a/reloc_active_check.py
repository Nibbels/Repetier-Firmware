"""X44. Check N88 with active Y, E and ADC. Inputs objdump, four ZIPs,
two completed thermal-resume folders, two N88 folders, two --heater folders.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
import reloc_thermal_resume_check as prior
from reloc_thermal_check import seam, pairs, pins, PINS
from reloc_active_fan import START,ORIGINAL,HOLD
from reloc_active_body import FLAG,SLOTS,REG

chk=prior.chk
decode=prior.decode

def before(p,d,clock,frames):
    assert d['start']==START and p['acks']==d['acks'][43:69]
    assert p['acks'][-1]==[83,ORIGINAL-640] and p['schedule'][:-1]==d['packets'][43:73]
    assert p['schedule'][-1]==[88,HOLD,HOLD+12160] and d['packets'][73]==[88,ORIGINAL,ORIGINAL+12160]
    assert p['heat']==d['grants'][-2] and p['bed']==d['bedGrants'][-2]
    assert p['due']==clock[2] and p['epoch']==clock[0][1]
    anchor=p['port']
    t=anchor['t']
    assert ORIGINAL<t<FLAG-12160 and not anchor['fifo'] and not anchor['irq']
    assert anchor['n']==83 and anchor['motion']==21 and anchor['lines']==1
    assert anchor['net']==178 and decode(anchor)['lead']==4 and decode(anchor)['pending']==0
    assert anchor['t']==148040000 and anchor['udrEnd']==148018989 and p['epoch']==10324339
    assert anchor['xyz']==[5292,212,717] and p['ports']==[131,55] and p['b']==33621 and p['ovf']==9033
    assert anchor['rx']==b''.join(frames[k] for k in range(84,88)).hex()
    assert not anchor['tx'] and not anchor['loss']
    for k in ('commands','storage','reads','retired','eBook','e_edges'):
        field={'eBook':'book','e_edges':'extruder'}.get(k,k)
        def prefix(rows):
            return [v for v in rows if (v if k=='commands' else v[0])<ORIGINAL]
        assert prefix(p[k])==prefix(d[field]),k
    for k,events in p['rows'].items():
        assert [v for v in events if v[-1]<ORIGINAL]==[v for v in d['rows'][k] if 146359003<=v[0] and v[-1]<ORIGINAL]
    assert p['pub']==[v for v in d['published'] if v[1]<ORIGINAL][-4:]
    assert p['previous']==p['rows']['17'][-1] and p['last']==d['retired'][50]

def balance(p,d):
    a=p['port']
    r=d['rows']
    assert not any(d[k] for k in ('retired','pwm'))
    assert len(d['eBook'])==1 and len(d['e_edges'])==6
    assert [v-u for f,u,v in r['21']]==[231,145]*3
    assert [v[0] for v in d['e_edges'][::2]]==[u+115 for f,u,v in r['21'][::2]]
    assert d['stop']['net']==181 and decode(d['stop'])['lead']==6 and not decode(d['stop'])['pending']
    assert len(d['pulses'])==2*len(r['17'])
    for (f,u,v),hi,lo in zip(r['17'],d['pulses'][::2],d['pulses'][1::2],strict=True):
        assert u<hi[0]<lo[0]<v
        assert hi[1:4]==[1,True,True] and lo[1:4]==[1,True,False]
    for hi,lo in zip(d['e_edges'][::2],d['e_edges'][1::2],strict=True):
        assert hi[1:3]==[1,True] and lo[1:3]==[1,False] and hi[0]+31==lo[0]
        assert any(u<hi[0]<lo[0]<v for f,u,v in r['21'])
    for book in d['eBook']:
        assert book[1]==0x36e7e and any(u<book[0]<v for f,u,v in r['17'])
    def nominal(x):
        e=decode(x)
        return x['net']+e['pending']-e['lead']
    for x in d['points']+[d['stop']]:
        t=x['t']
        assert x['motion']==23 and x['n']==84 and not x['lines'] and not x['loss'] and not x['irq']
        assert not x['tx'] and x['ctrl']==152 and not x['port']&40 and x['timsk0'] in (5,7)
        assert x['z']==[717,717,0,0,0] and x['xyz']==[5292,a['xyz'][1]+sum(v[0]<t for v in d['pulses'][::2]),717]
        assert x['net']==a['net']+sum(v[0]<t for v in d['e_edges'][::2])
        assert nominal(x)==nominal(a)+sum(v[0]<t for v in d['eBook'])
        assert x['adc']==a['adc']+sum(v[1]<t for v in d['published'])

def wire(p,d,frames):
    s=d['start']
    frame=frames[88]+frames[89]
    expected=[[s+j*640,v] for j,v in enumerate(frame,1)]
    reads=d['reads']
    assert len(frame)==38 and d['received']==([] if s==HOLD else expected)
    assert d['next']==([] if s!=HOLD else expected[:1])
    assert [[t,v] for t,u,v in reads]==d['received']
    assert d['commands']==[148058211] and d['acked']==[[84,148061479]]
    assert s>=d['acked'][0][1]+640 and d['sent']==[[89,s+12160,s+24320]]
    assert d['depths'][0]==[148044170,22,0x151be,83] and len(d['depths'])==2
    assert d['depths'][1][1:]==[23,0x151be,84]
    assert len(d['guards'])==4
    for j,(t,q,pc,n) in enumerate(d['depths']):
        a,b=d['guards'][2*j:2*j+2]
        assert a[0]<b[0]<t and a[1:5]==[n,0x15232,q-1,0] and b[1:5]==[n,0x15236,q-1,q-1]
    fifo=[];tail=[];heads=[]
    for row in d['storage']:
        t,addr,old,new,pc,q=row
        if addr==0x62e:heads.append(row)
        elif addr==0x62f:
            assert old==p['ports'][1]+len(tail) and new==old+1 and pc==0x2ceda
            tail.append(t)
        else:
            assert addr==0x16f4
            fifo.append(row)
    assert len(tail)==19 and [x[2:] for x in fifo]==[[1,0,0x2cc5c,22],[0,1,0x2db18,22],[1,0,0x2cc5c,23]]
    assert d['depths'][0][0]<fifo[0][0]<tail[0]<tail[-1]<fifo[1][0]<d['commands'][0]
    assert d['commands'][0]<d['depths'][1][0]<fifo[2][0]<d['points'][0]['t']
    for j,((t,u,v),(f,y,z),head) in enumerate(zip(reads,d['rows']['25'],heads,strict=True)):
        old=p['ports'][0]+j
        assert head[:5]==[y+55,0x62e,old,old+1,0x339fa]
        assert t==f<=y and u==y+33 and z==y+82 and u-t<1280
    writes=[(t,v) for t,pc,a,v,*_ in d['txevents'] if a==0xc6]
    assert bytes(v for t,v in writes)==b'ok 84\r\n'
    end=p['port']['udrEnd']
    for j,((f,u,v),(at,pc,chosen)) in enumerate(zip(d['rows']['26'],d['txs'],strict=True)):
        assert f<=u==at and chosen in (17,26) and v-u==(74 if j<7 else 61)
        if j<7:
            t=writes[j][0]
            assert u+42==t>=end-640
            end=max(t,end)+640
    assert len(d['txs'])==8 and d['acked'][0][1]==end
    for x in d['points']+[d['stop']]:
        t=x['t']
        assert x['udrEnd']==end and x['rx']==p['port']['rx'][38:]+bytes(v for f,u,v in reads if u<=t).hex()
        assert x['fifo']==[[f,v] for f,u,v in reads if f<=t<u]
    return pairs(d)

def clocks(p,d):
    r=d['rows']
    assert set(r)=={'17','21','22','23','25','26'}
    a=p['port'];z=d['stop']
    assert z['t']<min(z['b'],z['o'],z['timer'])
    assert r['17'][0][0]==a['timer']
    t1=seam.sites.report(seam.sites.clocks(p['previous'],r['17']))
    assert [v['pc'] for v in d['points']]==PINS
    R,H,B,W,L,F,E=[v['t'] for v in d['points']]
    assert R<H<B<W<L<F<E<=z['t'] and E==z['t']
    assert d['clock']==((L+2-22)//256+12501)*256
    margins=[min(p['due']-L-2,d['clock']-z['t'])-1280]
    for ch,(name,field,t,limit) in enumerate([('heat','grants',H,B),('bed','bedgrants',B,W)]):
        g,=d[field]
        assert d['offers'][ch][1:]==[0,ch,250 if ch==0 else 255]
        assert d['temps'][ch]==[t,0,6,23,d['points'][ch+1]['timsk0']]
        assert d['offers'][ch][0]<t<g[0]<limit
        margins.append(min(seam.age.deadline(p['epoch'],p[name])-g[0],
                           seam.age.deadline(p['epoch'],g)-z['t']))
    assert min(margins)>0
    busy=[]
    for k,calls in r.items():
        prev=a['t']
        for f,u,*mid,v in calls:
            assert f<=u<v<=z['t'] and prev<=u and len(mid)==(k=='22')
            prev=v
            if k!='17':busy.append((u,v))
    busy.sort()
    assert all(v<=s for (_,v),(s,_) in zip(busy,busy[1:]))
    outer=[(u,v) for f,u,v in r['17']]
    for u,v in outer:
        assert all(e<=u or v<=s or u<s<e<v for s,e in busy)
    union=sorted(outer+[(u,v) for u,v in busy if not any(a<u<b for a,b in outer)])
    fg=[]
    for x,y in zip(d['points'],d['points'][1:]):
        x,y=x['t'],y['t']
        assert not any(u<x<v or u<y<v for u,v in union)
        fg.append(y-x-sum(v-u for u,v in union if x<=u<y))
    assert fg[-3:]==[183,51,15]
    for k,step,key in [('22',4096,'b'),('23',16384,'o')]:
        assert [x[0] for x in r[k]]==list(range(a[key],z[key],step))
        assert z[key]==r[k][-1][0]+step
        assert all(f<u+5<v<f+(2816 if k=='22' else step) for f,u,*_,v in r[k])
    pub,=d['published']
    assert pub[0]==33632 and pub[2]==0
    b=r['22'][33632-p['b']-1]
    assert b[0]==FLAG and b[1]<b[2]<pub[1]<b[3]
    assert pub[3]==(p['ovf']+sum(t<=pub[1] for f,u,t in r['23']))*128//125
    return margins,t1,fg

def reservations(p,d):
    assert len(d['samples'])==8 and len(d['temps'])==len(d['offers'])==2
    assert d['controllers']==[[d['points'][0]['t'],0]]
    assert d['published'][0][1]<d['points'][0]['t']
    ages=[]
    for ch,(stamp,ms) in enumerate([(13318,d['published'][0][3]),(12294,p['pub'][-2][3])]):
        a,b,c,e=d['samples'][4*ch:4*ch+4]
        assert [x[1] for x in (a,b,c,e)]==[0x1db26,0x1dbb4,0x2bd14,0x2bd3a]
        assert all(x[2:4]==[ch,8615] and x[7:9]==[stamp,ms] for x in (a,b,c,e))
        h=d['points'][ch+1]['t']
        g=d['bedgrants' if ch else 'grants'][0][0]
        assert d['points'][ch]['t']<a[0]<b[0]<h<c[0]<e[0]<g
        assert b[0]-a[0]==161 and c[0]-h==212 and e[0]-c[0]==34
        assert a[4:7]==[255,0,3]
        assert b[4:]==[ch,stamp,31,stamp,ms,ms,stamp]
        assert c[4:7]==[ch,stamp,31] and e[4:7]==[ch,stamp,5]
        assert c[9]==e[9]==stamp
        base=p['epoch']//256
        assert (h//256-base)%65536<=c[10]<=(c[0]//256-base)%65536
        ages.append((c[10]-stamp)%65536)
    assert max(ages)<=6250
    return ages

def costs(p,d):
    # Fixed trace. Preserve the observed non-timer remainder through RX
    # selection. Ignore every window without a full 1280-clock horizon.
    r=d['rows']
    prices=[]
    assert (p['epoch']//256*256-FLAG)%4096==2816
    for k,index in [('22','b'),('23','ovf'),('21',None)]:
        for j,(f,u,*_,v) in enumerate(r[k],1):
            n=p[index]+j if index else 0
            c=seam.stream.stream.timer_cost(int(k),n,n%32==0)
            assert v-u<=c
            prices.append((int(k),n,f,u,v,c))
    end=d['stop']['t']
    rx=r['25']
    i=cut=wide=maximum=total=peak=0
    while i<len(rx):
        x,u,v=rx[i]
        j=i+1
        while j<len(rx) and rx[j][0]<=v:
            v=rx[j][-1]
            j+=1
        peak=max(peak,v-x)
        assert j-i<=2 and v-x<1280
        if x+1280>=end:
            cut+=1
            i=j
            continue
        hits=[(k,n,f-x,s-x,e-x,c,e-s) for k,n,f,s,e,c in prices if x<e and f<x+1280]
        assert len({k for k,*_ in hits})==len(hits)
        rest=v-x-82*(j-i)-sum(min(e,v-x)-max(s,0) for k,n,f,s,e,c,z in hits if s<v-x)
        assert rest>=0
        _,bound,marker=seam.stream.price(rest,hits)
        if marker is not None and len(marker)==4:assert j-i==1 and u-x<=rest
        assert v-x<=bound
        if bound>=1280:wide+=1
        maximum=max(maximum,bound)
        total+=1
        i=j
    return total,cut,wide,maximum,peak

def verify(i,d,frames):
    assert d['releaseProof'] is False
    balance(i,d)
    groups=wire(i,d,frames)
    margins,t1,fg=clocks(i,d)
    assert fg==[6698,6822,624,183,51,15]
    ages=reservations(i,d)
    s=d['start']
    r=d['rows']
    R,H,B,W,*_=[v['t'] for v in d['points']]
    pub=d['published'][0]
    rx=r['25']
    edges=[t for t,k,hi,n in d['e_edges'] if hi]
    def open_rx(t):
        return any(f<=t<u for f,u,v in d['reads'])
    assert any(R<=t<W for t in edges)
    if s==148070422:
        assert rx[17:20]==[[148081942,148082750,148082832],
                           [148082582,148082834,148082916],
                           [148083222,148083222,148083304]]
        assert [148079650,148079651,148082154] in r['17']
        assert [148082112,148082156,148082236] in r['23']
        assert [FLAG,148082238,148082321,148082748] in r['22']
        assert pub[1]==148082638 and open_rx(pub[1]) and (974,306) in groups
    if s==148114879:
        assert H==148130602 and d['grants'][0][0]==148130910
        assert d['reads'][24][:2]==[148130879,148131014]
        assert d['reads'][36][:2]==[148138559,148138826] and edges[-1]==148138675
        assert open_rx(d['grants'][0][0]) and open_rx(edges[-1])
    within=sum(R<=f<W for f,u,v in rx)
    if s!=HOLD:
        assert len(rx)==38
        if REG<=s<REG+640:
            assert R==148113262<s and within==38 and W==148148499
            assert pub[1]==148082593 and rx[-1][-1]<B
            h=d['grants'][0][0]
            assert open_rx(h)==any(H<=f<=h for f,u,v in rx)
            if s==148114910:assert h==148130910==rx[24][0]
        else:
            assert rx[-1][-1]<R and within==0
            k,=[k for k in SLOTS if 0<=s+640*k-FLAG<640]
            assert rx[k-1][0]==FLAG+(s-FLAG)%640
    return dict(s=s,age=ages,margin=margins,t1=t1,pair=groups,prices=costs(i,d),
                udr=max([u-f for f,u,v in d['reads']],default=0),
                read=len(rx),ms=pub[3],adc=open_rx(pub[1]),edge=any(map(open_rx,edges)),
                cli=any(H<=f<d['grants'][0][0] for f,u,v in rx),
                bed=any(B<=f<d['bedgrants'][0][0] for f,u,v in rx),
                joint=within,R=R,H=H,B=B,W=W,pub=pub[1],yt=len(r['17']),
                bmax=max(v-f for f,u,x,v in r['22']))

def controls(i,d,frames):
    for seq,k in [(i['port'],'net'),(d['commands'],0),(d['acked'][0],1),
                  (d['sent'][0],1),(d['depths'][1],1),(d['storage'][1],3),
                  (d['rows']['25'][0],2),(d['reads'][0],1),(d['eBook'][0],1),
                  (d['e_edges'][0],0),(d['pulses'][1],1),(d['samples'][1],5),
                  (d['samples'][7],6),(d['published'][0],3),(d['bedgrants'][0],1),
                  (d['points'][2],'net'),(d['points'][4],'t'),(d,'clock')]:
        old=seq[k]
        try:
            seq[k]+=1
            try:verify(i,d,frames)
            except AssertionError:continue
            raise RuntimeError('invalid trace accepted',k)
        finally:seq[k]=old
    print('negative controls rejected',18)

def report(label,data):
    groups=[t for x in data for t in x['pair']]
    print(label,'starts',len(data),'udr',sum(x['read'] for x in data),
          'pairs',len(groups),'span',max((v for v,g in groups),default=0),
          'gap',min((g for v,g in groups if g is not None),default=None),
          'wait',max((x['udr'],x['s']) for x in data),'ms',Counter(x['ms'] for x in data))
    print('age maxima',*[max(x['age'][j] for x in data) for j in range(2)],
          'margins',*[min(x['margin'][j] for x in data) for j in range(3)])
    print('t1',sum(x['yt'] for x in data),*[min(x['t1'][j] for x in data) for j in (4,5)],
          'bmax',max(x['bmax'] for x in data),'overlaps',
          *[sum(bool(x[k]) for x in data) for k in ('adc','edge','cli','bed','joint')],
          'adc+edge',sum(x['adc'] and x['edge'] for x in data),
          'cli+edge',sum(x['cli'] and x['edge'] for x in data))
    print('costs full,cut,wide,max,actual',*[sum(x['prices'][j] for x in data) for j in range(3)],
          *[max((x['prices'][j],x['s']) for x in data) for j in (3,4)])
    print('regulator',*[ (min(x[k] for x in data),max(x[k] for x in data)) for k in ('R','H','B','W')])
    assert sum(sum(x['prices'][:2])+len(x['pair']) for x in data)==sum(x['read'] for x in data)

def run(dump,oa,on,fa,fn,la,ln,pa,pn,ha,hn):
    seam.stream.bind_pair((oa,on),(fa,fn))
    placed=chk.verify_map(dump,oa,oa,la)
    for app,long,short,late in ((oa,la,pa,ha),(on,ln,pn,hn)):
        assert chk.verify_map(dump,oa,app,long)==placed
        for name in ('map.json','loader.hex'):
            seam.checked_pair(short,long,name)
            seam.checked_pair(late,long,name)
        img,*_=chk.cap.load(dump,oa,app)
        pins(img)
    frames=chk.log.transport.profile()
    long,pre,clock,io,fan=[json.loads(seam.checked_pair(la,ln,str(START)+ext)) for ext in
                          ('','.prefix','.prefix.clock','.details','.pwm')]
    _,first=prior.ledger(long,placed)
    prior.motion(long,first)
    prior.timeline(long,pre,io,clock)
    assert long['commands'][76]==148133187 and long['controllers'][-1]==[148072435,0]
    def common(name):
        raw=seam.checked_pair(pa,pn,name)
        assert seam.checked_pair(ha,hn,name)==raw
        return raw
    raw=common('initial.json')
    digest=sha256(raw)
    i=json.loads(raw)
    before(i,long,clock,frames)
    assert i['fan']==[v for v in fan[1] if v[0]<ORIGINAL][-1]
    hold=common(str(HOLD))
    digest.update(hold)
    assert json.loads(hold)['start']==HOLD
    print('hold',verify(i,json.loads(hold),frames))
    out=[]
    for name,start,folder,other in [('position-%02d'%k,FLAG-k*640,pa,pn) for k in SLOTS]+[('heater',REG,ha,hn)]:
        raw=seam.checked_pair(folder,other,name+'.jsonl')
        digest.update(raw)
        here=[]
        for j,line in zip(range(640),raw.splitlines(keepends=True),strict=True):
            d=json.loads(line)
            assert d['start']==start+j
            if start+j in (FLAG-12160,FLAG-5846,FLAG-1,REG,REG+319,REG+639):
                assert seam.checked_pair(folder,other,str(start+j))==line
            here.append(verify(i,d,frames))
            if start+j==FLAG-12160:controls(i,d,frames)
        report(name,here)
        out+=here
    assert len({x['s'] for x in out})==2560
    assert all(x['yt']==22 and x['prices'][1:3]==(0,0) for x in out)
    assert sum(x['adc'] and x['edge'] for x in out)==295
    assert max(x['udr'] for x in out[:1920])==841
    assert max(x['prices'][3] for x in out)==1177
    assert sum(x['cli'] for x in out)==346
    assert sum(x['cli'] and x['edge'] for x in out)==82
    assert max(x['udr'] for x in out[1920:])==605
    assert digest.hexdigest()=='598950a0862808e66bae59877ee147acc825b0555d3510019b48c310664bea9c'
    report('ADC',out[:1920])
    report('all',out)
    print(digest.hexdigest(),'releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=12:raise SystemExit(__doc__)
    run(*[Path(x).resolve() for x in sys.argv[1:]])
