"""Reconcile a short Single refill. The 47 completed commands end with N61.

Arguments are the X44 machine directory, avr-objdump, unmodified aligned
trace and output directory of reloc_refill.py. Place the original parallel/a,
parallel/c, task0032-ports and reloc_bound.py on the module search path.
"""
from pathlib import Path
from bisect import bisect_right
from hashlib import sha256
import json,sys,types
import reloc_refill as pilot
import reloc_bound
import parallel
# The separate C branch may be a flat directory in a disposable checkout.
if 'parallel.c' not in sys.modules:
    module=types.ModuleType('parallel.c')
    module.__path__=[str(Path(pilot.c.__file__).parent)]
    sys.modules['parallel.c']=parallel.c=module
from parallel.c import transport,planner
from joint import solo_focus_tx as uart

assert sha256(Path(transport.__file__).read_bytes()).hexdigest()=='618fd8c28ee4743dcce107dd4a314588990284e094e154eacea6346d870bf4e5'
assert sha256(Path(planner.__file__).read_bytes()).hexdigest()=='e19e48dd2fac7f5a8bef754281b06d3f9a7a41016f6bbea3aff8014d789f7f80'

def machine(img):
    observers=reloc_bound.machine(img)
    ram,guards=pilot.locate(img)
    def owner(name):
        key,=[k for k in img.symbols if k.startswith(name) and ')::' not in k]
        return img.symbols[key],img.sizes[key]
    def store(key,offset,addr,reg):
        pc,n=owner(key)
        assert 4<=offset<=n
        end=pc+offset
        assert img.code[end-4][:3]==(4,'sts',(f'0x{addr:04X}',reg))
        assert img.flash[end-2:end]==addr.to_bytes(2,'little')
        return end
    storage={
        store('GCodeInput::readFrame(',0xdf4,ram[0x16ec],'r24'):0x102a0,
        store('GCodeInput::popCurrentCommand(',0x20,ram[0x16ec],'r24'):0xf3e4,
        store('__vector_25',0x6c,ram[0x626],'r24'):0x29fd0,
        store('GCodeInput::readFrame(',0x1b6,ram[0x627],'r24'):0xf662}
    depth={store('MoveQueue::publish(',0x24,ram[0x168f],'r25'):0x1707a,
           store('MoveQueue::retireFront(',0x30,ram[0x168f],'r24'):0x28484}
    assert depth[observers[0x28484]]==0x28484
    # In addition to both LDS/CPI sites, confirm the prior CLI and
    # the exact two-way accept/reject branches and exit-rate stores.
    def raw(pc,hexdata):
        data=bytes.fromhex(hexdata)
        assert img.flash[pc:pc+len(data)]==data
    raw(0x18308,'30936e00')  # TIMSK0 arm, STS
    raw(0x2b370,'80936e00')  # TIMSK0 off, STS
    raw(guards[0]-2,'f894 80919716 8330 08f4 7ec0')
    raw(guards[2]-2,'f894 80919716 8330 50f0 d101 d996 3c93 2e93 d897 8c91 8260 8c93 9fbf')
    raw(guards[5],'17aa 16aa fbcf')
    raw(guards[-1],'812c')
    gm=dict(zip(guards,pilot.OLD,strict=True))
    delta=observers[uart.REGULATE]-uart.REGULATE
    txmap={p+delta:p for tag,pcs in uart.PCS.items() if tag not in (uart.REGULATE,uart.GRANT) for p in pcs}
    txmap.update({observers[k]:k for k in (uart.REGULATE,uart.GRANT)})
    return ram,storage,depth,gm,txmap,observers

def reconcile(d,ref,placed,*,active=False):
    ram,store,depthmap,gm,txpc,observers=placed
    zero=d['start']
    assert d['pilot'] and d['releaseProof'] is False
    if active:
        from reloc_burst import FIRST,STARTS
        cut=FIRST-1000
        assert zero in STARTS
    else:
        cut=pilot.CUT
        assert zero in pilot.STARTS
    assert d['hold']==pilot.ORIGIN
    assert d['states']==ref['states'][:5]
    first=d['states'][4]
    origin=first['at']
    assert d['commands'][:50]==ref['commands'][:50] and d['packets'][:43]==ref['packets'][:43]
    assert d['acks'][:43]==ref['acks'][:43] and d['acks'][38][1]+640==d['hold']
    for key in ('retired','reads','txevents','book'):
        assert [r for r in d[key] if r[0]<zero]==[r for r in ref[key] if r[0]<zero],key
    packets=d['packets'][:47]
    frames=transport.profile()
    assert len(d['commands'])==54 and d['acks'][46][0]==61
    assert [r[0] for r in packets]==list(range(15,62))
    assert packets[43][1]==zero and packets[44][-1]==zero+16640
    reads=[r for r in d['reads'] if r[0]>=origin]
    all_wire=[(s+640*i,v) for n,s,e in d['packets'] for i,v in enumerate(frames[n],1)]
    assert [(t,b) for t,_,b in reads]==all_wire
    assert all(0<=udr-t<1280 for t,udr,_ in reads)
    vector=[r for r in d['rows']['25'] if r[1]>=origin]
    assert [r[0] for r in vector]==[t for t,_,_ in reads]
    for i,(n,s,e) in enumerate(d['packets']):
        assert e-s==len(frames[n])*640
        earliest=origin+10000 if i<5 else d['acks'][i-5][1]+640
        if i: earliest=max(earliest,d['packets'][i-1][-1])
        assert s==(zero if n==58 else earliest)
    addrs={ram[a]:a for a in (transport.RX,transport.TAIL,transport.CMD)}
    normal=[[t,addrs[a],old,v,store[pc],q] for t,a,old,v,pc,q in d['storage']]
    ext={key:[] for key in addrs.values()}
    short=[]
    nbytes=sum(len(frames[n]) for n,s,e in packets)
    for row in normal:
        t,addr,old,v,pc,q=row
        ext[addr].append(t)
        if addr==transport.CMD or len(ext[addr])<=nbytes:
            short.append(row)
    data=transport.storage(short,reads[:nbytes],vector[:nbytes],packets,d['commands'][7:])
    assert len(ext[transport.TAIL])==nbytes==849
    rx,tail=ext[transport.RX],ext[transport.TAIL]
    assert len(rx)==len(reads)
    for i,t in enumerate(rx):
        due,irq,back=vector[i]
        assert due==reads[i][0] and irq+33==reads[i][1]<t<back
    rx_rows=[r for r in normal if r[1]==transport.RX]
    for i,(t,a,old,v,pc,q) in enumerate(rx_rows):
        assert pc==0x29fd0 and v==(old+1)%256
        if i: assert old==rx_rows[i-1][3] and t>rx_rows[i-1][0]
    assert all(0<=i+1-bisect_right(tail,t)<=255 for i,t in enumerate(rx))
    normalized=reloc_bound.normalize(d)
    events=[[t,txpc[pc],txpc.get(tag,tag),*r] for t,pc,tag,*r in normalized['txevents']]
    # output() needs the time at the end of observation. This is the
    # actual N61 FIFO pop, with motion, RX and sometimes E still active.
    endpoint={'at':d['stop']}
    assert d['stop']==data['popped'][-1]
    normal_tx=dict(d,txevents=events,states=d['states']+[endpoint])
    lines,_,(pubs,writes,ends,raw,tails)=transport.output(normal_tx,first)
    marks=transport.credits(packets,d['acks'],data['admitted'],d['commands'][7:],data['popped'],lines)
    assert len(marks)==47
    tx=([r[0] for r in pubs],writes,ends,tails)
    old=0
    depths=([],[])
    releases=[]
    publications=[]
    for t,q,pc,n in d['depths']:
        assert 0<=q<=40 and n==7+bisect_right(d['commands'],t)
        assert not depths[0] or depths[0][-1]<t
        if depthmap[pc]==0x1707a:
            assert q==old+1
            publications.append((t,q,n))
        else:
            assert q==old-1
            releases.append([t,q])
        depths[0].append(t);depths[1].append(q)
        old=q
    assert releases==[r[:2] for r in d['retired']]
    assert [r[2] for r in publications[42:]]==[55,56,57,59,60,61]
    assert len(publications)-len(releases)==depths[1][-1]
    wire=[r[0] for r in reads]
    udr=[r[1] for r in reads]
    def snapshot(t):
        result=transport.snapshot(t,dict(data,ring=rx,consumed=tail),tx,depths)
        result['hardwareRx']=bisect_right(wire,t)-bisect_right(udr,t)
        return result
    for t,a,old,v,pc,q in normal:
        assert snapshot(t)['motion']==q
    assert [r for r in d['extruder'] if r[0]<zero]==[r for r in ref['extruder'] if cut<=r[0]<zero]
    base,extra=reloc_bound.cc.bookings(d['book'],observers[0x2d454],observers[0x2d4f4],False)
    start_net=sum(k for t,k,hi,_ in ref['extruder'] if t<cut and hi)
    if active:
        assert not extra and start_net==55
    else:
        assert len(extra)==1 and start_net==d['retired'][41][5]==163
    pulses=d['extruder']
    assert len(pulses)%2==0
    rising=pulses[::2]
    for up,down in zip(rising,pulses[1::2],strict=True):
        t,k,hi,n=up
        assert hi and abs(k)==1 and down==[t+31,k,False,n]
        irq,=[r for r in d['rows']['21'] if r[1]<t and r[2]>down[0]]
        assert n==bisect_right(d['commands'],t)
    assert all(a[0]<b[0] for a,b in zip(pulses,pulses[1:]))
    for r in d['samples']:
        actual=snapshot(r['t'])
        if r['event'] in ('arm','off','fifo','motion'):
            # joint_start moves newly finished characters into the simulated
            # FIFO on instruction entry. A two-cycle STS callback runs before
            # the next boundary. Keep wire occupancy and CPU view distinct.
            sites={'arm':(0x1830c,), 'off':(0x2b374,), 'fifo':{pc for pc in store if pc in (0x2cc5c,0x2db18)}, 'motion':depthmap}
            assert r['pc'] in sites[r['event']]
            t=r['t']
            assert bisect_right(udr,t-2)==bisect_right(udr,t)
            observed=bisect_right(wire,t-2)-bisect_right(udr,t-2)
            assert 0<=observed<=actual['hardwareRx']<=2
            actual=dict(actual,hardwareRx=observed)
        assert r['net']==start_net+sum(k for t,k,hi,_ in rising if t<=r['t'])
        assert r['net']+r['e']-r['lead']==bisect_right(base,r['t'])+bisect_right(extra,r['t'])
        assert r['en'] in (5,7)
        assert not r['loss']
        assert tuple(r[k] for k in ('q','fifo','ring','hardware','tx'))==tuple(actual[k] for k in
            ('motion','fifo','unread','hardwareRx','txRing')),(r,actual)
    guards=[[t,n,gm[pc],*rest] for t,n,pc,*rest in d['guards'] if n==59]
    picked=[r for r in d['samples'] if r['event']=='guard' and r['n']==59]
    observed_checks=[(s['t'],s['n'],s['pc'],s['q'],s['I']) for s in d['samples'] if s['event']=='guard']
    assert observed_checks==[(t,n,pc,q,I) for t,n,pc,q,*_,I in d['guards'] if t>=cut]
    joins=[r for r in publications if r[2]==59]
    assert len(joins) in (1,5)
    result=planner.decision(guards,warmup=len(joins)==5)
    later={}
    for line in (60,61):
        checks=[[t,n,gm[pc],*rest] for t,n,pc,*rest in d['guards'] if n==line]
        pub=[r for r in publications if r[2]==line]
        assert len(pub)==1 and marks[line-15][7]<checks[0][0]<checks[-1][0]<pub[0][0]<marks[line-15][8]
        later[line]=dict(decision=planner.decision(checks,warmup=len(pub)==5),checks=checks,
                         published=pub,rxEnd=packets[line-15][-1])
    assert marks[44][7]<guards[0][0]<guards[-1][0]<joins[-1][0]<marks[44][8]
    if active:
        assert len(joins)==1 and result=='pair'
        assert all(x['decision']=='pair' for x in later.values())
        assert all(r[1]>0 for r in d['retired'])
        return dict(start=zero,until=d['stop'],checks=guards,later=later,
                    published=joins[0],entry=marks[44],rxMax=max(u-t for t,u,_ in reads),
                    peakRing=max(i+1-bisect_right(tail,t) for i,t in enumerate(rx)))
    anchors={'start':zero,'wire59':packets[44][-1],'head59':rx[sum(len(frames[n]) for n in range(15,60))-1],'admit59':marks[44][3],
             'call59':marks[44][7],'first':guards[0][0],'pub59':joins[-1][0]}
    if len(guards)>3:anchors['second']=guards[2][0]
    observed=[r for r in d['samples'] if r['event']=='motion']
    for i in (42,43,44):
        if i<len(d['retired']):
            row=d['retired'][i]
            anchors['retire'+str(i+13)]=row[0]
            m,=[s for s in observed if s['t']==row[0]]
            assert [*m['xyz'],m['net'],m['e'],m['lead']]==row[2:8]
    assert d['retired'][42][2:5]==[5054,194,561]
    w55=d['retired'][42][0]
    irq55,=[r for r in d['rows']['17'] if len(r)==3 and r[1]<w55<r[2]]
    assert result==('pair' if zero==pilot.STARTS[0] else 'first')
    assert all(x['decision']==result for x in later.values())
    assert len(joins)==1 and len(d['retired'])==(43 if result=='pair' else 45)
    assert all((s['ring'],s['hardware'],s['tx'],s['fifo'])==(95,0,0,1) for s in picked)
    assert all(s['en']==5 and s['e']==0 for s in picked)
    settlement={}
    for i in ((42,) if result=='pair' else (42,44)):
        w,_,x,y,z,net,pending,lead,*_=d['retired'][i]
        assert pending==-1 and lead==0
        assert next(s['en'] for s in observed if s['t']==w)==7
        edge=next(e for e in rising if e[0]>w)
        assert edge[1]==pending
        vector21,=[r for r in d['rows']['21'] if r[1]<edge[0]<r[2]]
        vector17,=[r for r in d['rows']['17'] if r[1]<w<r[2]]
        assert w<vector17[2]<vector21[1]<edge[0]
        next_state=next(s for s in d['samples'] if s['t']>edge[0])
        assert (next_state['net'],next_state['e'],next_state['lead'])==(net+pending,0,0)
        settlement[i+13]=dict(timer1=vector17,compa=vector21,edge=edge,nextState=next_state)
    if result=='pair':
        assert guards[2][0]+19<=irq55[1] and joins[-1][0]<w55
        assert [(s['q'],s['net'],s['lead']) for s in picked[0:3:2]]==[(3,161,2),(3,160,1)]
        assert guards[2][5]==6009 and joins[-1][1]==4
        checks=later[60]['checks']
        assert checks[0][3]==4 and checks[2][3]==3 and checks[0][0]<w55<checks[2][0]
    else:
        assert len(d['retired'])>=45 and w55<zero
        assert anchors['head59']<anchors['retire57']<data['consumed'][sum(len(frames[n]) for n in range(15,59))]
        assert d['retired'][44][1:8]==[0,5134,194,717,164,-1,0]
        w=anchors['retire57']
        assert (picked[0]['q'],picked[0]['net'],picked[0]['lead'])==(0,163,0)
        assert [x['checks'][0][3] for x in later.values()]==[1,2]
        state=snapshot(w)
        assert [state[k] for k in ('motion','fifo','unread','hardwareRx','txRing','txHardware')]==[0,1,30,1,15,2]
        # At motion queue empty, UDR has not been read. Another wire
        # byte arrives while this one is still waiting for the ISR.
        i=bisect_right(wire,w)-1
        assert wire[i]==packets[45][1]+12*640
        assert wire[i]<w<settlement[57]['edge'][0]<wire[i+1]<vector[i][1]<udr[i]<rx[i]<udr[i+1]
        settlement[57]['rx']=[[wire[j],vector[j][1],udr[j],rx[j],reads[j][2]] for j in (i,i+1)]
    around=[p for p in d['extruder'] if p[2] and p[0]<=d['retired'][-1][0]]
    assert all(not x['loss'] for x in d['samples'])
    return dict(start=zero,until=d['stop'],decision=result,checks=guards,guardStates=picked,
                later=later,irq55=irq55,lastReleases=d['retired'][42:],recentE=around[-6:],
                publications=joins,entries=marks[42:47],snapshots={k:snapshot(v) for k,v in anchors.items()},
                motionStates=observed,settlement=settlement,rxMax=max(u-t for t,u,_ in reads),releaseProof=False)

def controls(trace,ref,placed):
    def reject(obj,key,value):
        old=obj[key]
        assert old!=value
        obj[key]=value
        try:
            reconcile(trace,ref,placed)
        except (AssertionError, KeyError, ValueError):
            return 1
        finally:
            obj[key]=old
        raise AssertionError('mutant accepted')
    first=next(s for s in trace['samples'] if s['event']=='guard')
    count=reject(first,'I',1)+reject(first,'ring',94)
    g=[x for x in trace['guards'] if x[1]==59]
    count+=reject(g[-2],4,g[-2][4]^1)
    count+=reject(g[0],3,g[0][3]+1)
    head=next(s for s in trace['storage'] if s[1]==placed[0][transport.RX] and s[0]>trace['start'])
    count+=reject(head,4,head[4]+2)
    count+=reject(trace['retired'][-1],6,0)
    count+=reject(trace['extruder'][0],1,1)
    count+=reject(first,'lead',first['lead']+1)
    count+=reject(trace['book'][-1],3,trace['book'][-1][3]+1)
    if trace['start']==pilot.STARTS[1]:
        release=next(s for s in trace['samples'] if s['t']==trace['retired'][-1][0])
        count+=reject(release,'en',5)
        count+=reject(release,'hardware',0)
    return count

if __name__=='__main__':
    if not __debug__:raise SystemExit('active assertions required')
    pilot_dir,objdump,aligned,out=(Path(p).resolve() for p in sys.argv[1:])
    img,_,pins,_=pilot.site.load_image(pilot_dir,objdump)
    manifest=json.loads(Path(str(aligned)+'.capture.json').read_text())
    assert pins==manifest['image']
    assert sha256(aligned.read_bytes()).hexdigest()==manifest['profiles']['aligned']['aligned']
    placed=machine(img)
    reference=json.loads(aligned.read_bytes())
    for start in pilot.STARTS:
        trace=json.loads((out/str(start)).read_bytes())
        assert trace['start']==start
        result=reconcile(trace,reference,placed)
        result['negativeControls']=controls(trace,reference,placed)
        result['sha256']=sha256((out/str(start)).read_bytes()).hexdigest()
        print(json.dumps(result,ensure_ascii=False,sort_keys=True),flush=True)
