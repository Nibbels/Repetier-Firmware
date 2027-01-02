"""X44 fan, close the eight open balances on the actual N60/N61 paths.
Arguments: objdump, 3006 1442 3007 1443 ZIPs, seam A N, tail A N.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import sys
import reloc_seam_check as seam
from reloc_seam_tail import STARTS

chk=seam.plan.chk
decode=chk.state.decoded

def ledger(d,placed):
    assert d['releaseProof'] is False and d['done'] and 'Resend' not in d['tx']
    frames=chk.log.transport.profile()
    assert frames[15]==seam.plan.FIRST
    frames[15]=seam.plan.FAN
    data=chk.log.bind(d,placed)
    with patch.object(chk.log.transport,'profile',lambda:frames):
        depth,pubs,tx,rx,at,marks=chk.log.ledger(data)
    end=d['samples'][-1]
    assert end['event']=='end' and end['t']==d['stop'] and not end['irq'] and not end['loss']
    assert end['motion']==depth(end['t'])
    chk.state.match(dict(d,samples=d['samples'][:-1]),placed,chk.linked.reloc_bound.cc.bookings,depth,tx,at)
    numbered=[n for t,n in sorted((t,n) for n,slots in pubs.items() for t,q in slots)]
    assert numbered[len(d['retired'])-3:len(d['retired'])]==[59,60,61]
    assert all(len(pubs[i])==1 for i in [59,60,61])
    return max(y-x for x,y,v in rx['reads'])

def before(d,prefix):
    assert d['start']==prefix['start'] and d['stop']>prefix['stop']
    assert d['retired'][:-2]==prefix['retired']
    assert d['retired'][-3][0]==prefix['stop']
    for key,value in prefix.items():
        if isinstance(value,list):assert d[key][:len(value)]==value,key
    for vector,calls in prefix['rows'].items():
        actual=d['rows'][vector]
        assert len(actual)>=len(calls)
        for old,new in zip(calls,actual):
            assert new[:len(old)]==old
    assert d['tx'].startswith(prefix['tx'])
    return prefix['samples'][-1]

def writes(d,io,placed,origin):
    base,changes=io
    assert base==placed[0][0xa35]
    ram=dict(enumerate(bytes.fromhex(origin['e']),base))
    ram.update({0x22:origin['port'],0x47:origin['ocr0a'],0x6e:origin['timsk0']})
    last=origin['t']
    edges=[]
    direction=[]
    books=[]
    ports=iter(r for r in d['samples'] if r['t']>last)
    r=next(ports)
    for t,a,old,new,pc,irq in changes:
        while r['t']<t:
            sample(r,ram,base)
            r=next(ports)
        assert last<t<=d['stop'] and old==ram[a]
        ram[a]=new
        last=t
        if a==0x22:
            assert not new&8
            if (old^new)&64:
                assert irq==21 and not (old|new)&16
                direction.append((t,1 if new&64 else -1))
            if (old^new)&16:
                assert irq==21 and new&4
                edges.append((t,1 if new&64 else -1,bool(new&16)))
        elif a==base and pc in (placed[-1][0x2d454],placed[-1][0x2d4f4]):
            assert irq==17
            books.append((t,pc))
    sample(r,ram,base)
    for r in ports:sample(r,ram,base)
    assert edges==[(t,k,b) for t,k,b,n in d['extruder'] if t>origin['t']]
    assert books==[(t,pc) for t,pc,*_ in d['book'] if t>origin['t']]
    return edges,direction,books

def sample(r,ram,base):
    assert bytes(ram[a] for a in range(base,base+17)).hex()==r['e']
    assert (ram[0x22],ram[0x47],ram[0x6e])==(r['port'],r['ocr0a'],r['timsk0'])

def balance(io,begin,edges,directions,books):
    # Rebuild the signed 16-bit counters from both bytes of each store.
    # An Advance update writes the lead first, then adds its delta to p.
    base,changes=io
    p,h=begin[6:8]
    net=begin[5]
    amount=net+p-h
    assert (amount,h)==(167,0)
    pulses=[(t,k) for t,k,hi in edges if hi]
    low=[r for r in changes if r[1] in (base,base+2)]
    high=[r for r in changes if r[1] in (base+1,base+3)]
    debt=0
    history=[]
    moves=[]
    for upper,(t,a,old,new,pc,q) in zip(high,low,strict=True):
        assert upper[:2]==[t-2,a+1] and upper[-1]==q
        def signed(lo,hi):
            return ((hi*256+lo+32768)%65536)-32768
        previous=signed(old,upper[2])
        value=signed(new,upper[3])
        if a==base+2:
            assert q==17 and pc==0x18326 and h==previous and not debt
            debt=value-h
            assert abs(debt)==1 and 0<=value<=5
            h=value
            continue
        assert p==previous
        if debt:
            assert q==17 and pc==0x1833a and value==p+debt
            debt=0
            kind='lead'
        elif pc==0x2b2c2:
            assert q==21 and abs(p-value)==1 and abs(value)<abs(p)
            moves.append((t-4,p-value))
            net+=p-value
            kind='pulse'
        else:
            assert q==17 and (t,pc) in books and value==p+1
            amount+=1
            kind='book'
        p=value
        assert net+p-h==amount
        history.append((t,kind,p,h))
    assert not debt and moves==pulses and len(books)==9
    assert (net,p,h,amount)==(181,0,5,176)
    assert [t for t,k,p,h in history if k=='book']==[t for t,pc in books]
    # The first negative unit in the deceleration of N60 cancels
    # against a base booking. The next one grows to two and changes DIR.
    changes=[]
    for x,y in zip(history,history[1:]):
        if x[1:] in (('lead',-1,3),('lead',-1,2)):
            changes.append((x,y))
    (a,b),(c,d)=changes
    assert b[1:]==('book',0,3) and d[1:]==('lead',-2,1)
    assert not any(a[0]<t<d[0] for t,k in directions)
    reverse,=[t for t,k in directions if k==-1 and t>d[0]]
    assert not any(a[0]<t<=reverse for t,k in moves)
    assert any(reverse<t and k==-1 for t,k in moves)
    return b[0]-a[0],d[0]-c[0],reverse-d[0]

def check(d,prefix,io,placed):
    begin=before(d,prefix)
    assert begin['event']=='motion' and begin['t']==prefix['stop']
    peak=ledger(d,placed)
    rows=d['rows']
    j=len(prefix['rows']['17'])-1
    assert rows['17'][j][1]<begin['t']<rows['17'][j][-1]
    timer=seam.sites.report(seam.sites.clocks(rows['17'][j-1],rows['17'][j:]))
    a,b,c=d['retired'][-3:]
    assert a[2:5]==[5213,194,717] and a[6] in (-1,-2)
    assert b[2:8]==[5292,194,717,173,-1,0] and c[2:8]==[5292,256,717,181,0,5]
    assert all(r[8:]==[717,717,0,0,0] for r in (a,b,c))
    end=d['samples'][-1]
    assert (end['net'],decode(end)['pending'],decode(end)['lead'])==(181,0,5)
    assert all(r['z']==c[8:] for r in d['samples'] if r['t']>=a[0])
    edges,directions,books=writes(d,io,placed,begin)
    changes=balance(io,a,edges,directions,books)
    assert 6233<=changes[0]<=6234 and 82187<=changes[1]<=82937 and 312<=changes[2]<=365
    assert timer[0]==144 and timer[4]>=860 and timer[5]>=70
    assert peak<=743
    assert all(v[0]<w[0] for v,w in zip(edges,edges[1:]))
    assert len(edges)%2==0
    for (t,k,hi),(u,j,lo) in zip(edges[::2],edges[1::2],strict=True):
        assert hi and not lo and j==k and u==t+31
    result=[]
    for prev,nxt,axis,steps,base in [(a,b,0,79,5),(b,c,1,62,4)]:
        t=prev[0]
        events=[(u,k) for u,k,hi in edges if hi and t<u<nxt[0]]
        rises=[u for u,k,hi in edges if t<u<nxt[0] and hi and k<0]
        pulses=[(u,j,s) for u,j,s,hi,*_ in d['pulses'] if hi and t<u<nxt[0]]
        assert len(pulses)==steps and all(j==axis and s for u,j,s in pulses)
        bookings=[u for u,pc in books if t<u<nxt[0]]
        assert len(bookings)==base
        first=bookings[0]
        prior=[u for u,k in events if u<first]
        assert len(prior)==-prev[6] and prior==rises[:len(prior)]
        assert prior[-1]+31<first<pulses[0][0]
        s,=[r for r in d['samples'] if r['t']==t and r['event']=='motion']
        e=decode(s)
        assert e['direction']==e['pin']==(-1 if prev[6]==-1 else 1)
        assert not e['draining'] and e['enabled'] and not e['inhibit']
        assert s['timsk0']==7 and e['wait']==0
        dirs=[u for u,k in directions if t<u<first]
        assert len(dirs)==-prev[6]-1 and all(u<prior[0] for u in dirs)
        if prev is a and prev[6]==-2:
            assert 281<=dirs[0]-t<=285 and 3060<=prior[0]-t<=3105
            assert 5621<=prior[-1]-t<=5693
        else:
            assert 273<=prior[0]-t<=274
        assert first-prior[-1]>=42395
        calls=[(u,v,w) for u,v,w in rows['21'] if t<v<first]
        assert calls[0][0]==s['nextA']
        for u in prior:assert any(v<u<u+31<w for f,v,w in calls)
        result.append(([u-t for u in dirs],[u-t for u in prior],first-t,first-prior[-1],pulses[0][0]-t))
    return dict(wait=result,hold=changes,timer=timer,peak=peak)

def controls(d,prefix,io,placed):
    base,changes=io
    first=prefix['stop']
    pulse=next(r for r in d['extruder'] if r[0]>first)
    port=next(r for r in changes if r[1]==34 and (r[2]^r[3])&64)
    lead=next(r for r in changes if r[1]==base+2)
    booked=next(r for r in changes if r[1]==base and r[4]==0x36e7e)
    for r,key in ((pulse,0),(port,3),(lead,3),(booked,4),(d['retired'][-2],6),
                  (d['retired'][-1],7),(d['rows']['17'][-1],1),(d['samples'][-1],'net')):
        old=r[key]
        try:
            r[key]+=4096 if key==1 else 1
            try:check(d,prefix,io,placed)
            except AssertionError:continue
            raise RuntimeError('invalid input accepted',r,key)
        finally:r[key]=old
    print('negative controls rejected',8)

def run(dump,oa,on,fa,fn,la,ln,pa,pn):
    seam.stream.bind_pair((oa,on),(fa,fn))
    placed=chk.verify_map(dump,oa,oa,pa)
    assert chk.verify_map(dump,oa,on,pn)==placed
    for short,long in ((la,pa),(ln,pn)):
        for f in ('map.json','loader.hex'):
            seam.checked_pair(short,long,f)
    out=[]
    digest=sha256()
    for start in STARTS:
        name=str(start)
        prior=[]
        for ext in ('','.clock','.pwm'):
            original=seam.checked_pair(la,ln,name+ext)
            assert original==seam.checked_pair(pa,pn,name+'.prefix'+ext)
            prior.append(json.loads(original))
        pre,clock,pwm=prior
        assert pre['start']==start
        seam.result(pre,placed,clock,pwm)
        complete=[]
        for ext in ('','.io','.pwm'):
            data=seam.checked_pair(pa,pn,name+ext)
            digest.update(data)
            complete.append(json.loads(data))
        d,io,fan=complete
        edges=[[t,pc-2,new&32] for t,a,old,new,pc,q in io[1] if a==34 and (old^new)&32]
        assert len(edges)==1 and edges[0][1:]==[0x2b816,0]
        assert fan==[pwm[0],pwm[1]+edges]
        r=check(d,pre,io,placed)
        if start==STARTS[1]:controls(d,pre,io,placed)
        # Compare with the deadlines already armed at N59. No extension
        # of those deadlines is credited to the continuation.
        assert d['grants']==pre['grants'] and d['bedGrants']==pre['bedGrants']
        limits=[seam.age.deadline(clock[0][1],d[k][-1]) for k in ('grants','bedGrants')]
        limits.append(clock[2]-5*256)
        r['margin']=[x-d['stop'] for x in limits]
        assert min(r['margin'])>0
        print(start,r,flush=True)
        out.append(r)
    assert Counter(len(r['wait'][0][1]) for r in out)=={1:1,2:7}
    for tag in ('hold','timer','margin'):
        print(tag,[(min(col),max(col)) for col in zip(*(r[tag] for r in out),strict=True)])
    for i in (0,1):
        waits=[r['wait'][i] for r in out]
        print('after',59+i,[(min(col),max(col)) for col in zip(*(r[2:] for r in waits),strict=True)])
    assert digest.hexdigest()=='247fa44e7a2e51977f738c48d295185dbd813e85f6059ad30c3cca608336033e'
    print('SHA256',len(out),digest.hexdigest(),'releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:raise SystemExit(__doc__)
    run(*[Path(x).resolve() for x in sys.argv[1:]])
