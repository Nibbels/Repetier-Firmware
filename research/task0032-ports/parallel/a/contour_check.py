"""Audit paired X44 contour captures after the deposition-only ECMP change.

CPython 3.11+, assertions. Arguments:
--pins COMMIT SHA_A SHA_N Arduino.zip Native.zip A_DIR N_DIR
[profile ...] [--dense] [--pilot X44_DIR avr-objdump]. Folders may contain
one subdirectory per batch. With --images supply only the two archives.
For regression against the pinned #3000 / #1436 pins use --old and the same
two directories, without ZIPs. A named subset is never a complete result.
"""
import argparse
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from joint import solo_native_check as old, solo_window_check as window
from joint.solo_focus import HOLDS
from solo_endpoint_print_check import motor

cpu=old.timing.cpu
warm=window.warm
tx=window.focus.tx
layers=warm.layers
PROFILES=old.timing.PINS | old.WINDOW
UNIT=1<<23
PERIOD=16384
BOARD='RF2000-X44'


def bookings(rows,base_pc,extra_pc,previous):
    # All numbered contour E increments are positive XY deposition. The
    # second store observes the reduced carry in the new image. On #3000
    # the reduction came after the second booking.
    base,extra=[],[]
    carry=due=last=prior=0
    for t,pc,ratio,seen in rows:
        assert t>last and 0<=ratio<=UNIT
        last=t
        if due:
            assert pc==extra_pc and ratio==prior
            assert seen==carry+(UNIT if previous else 0)
            extra.append(t)
            due=0
        else:
            assert pc==base_pc and seen==carry
            base.append(t)
            due,carry=divmod(carry+ratio,UNIT)
            prior=ratio
    assert not due
    return base,extra


def motion(d,start,pcmap,previous):
    # Reconstruct the switch model, both STEP edges and XYZ at every command
    # and snapshot. Do not equate programmed E on M114 to net motor pulses.
    commands=d['commands']
    assert len(commands)==225 and all(a<b for a,b in zip(commands,commands[1:]))
    times=[]
    positions=[[36,28,40]]
    high=[None]*3
    closed=[False]*3
    switches=[]
    rises=[0]*3
    starts=[s for _,s,e in d['rows']['17']]
    for when,axis,positive,rise,_,count in d['pulses']:
        assert not times or when>times[-1]
        assert count==bisect_right(commands,when)
        assert 0<=axis<=2 and (high[axis] is None)==rise
        index=bisect_right(starts,when)-1
        assert index>=0 and when<d['rows']['17'][index][-1]
        pos=positions[-1].copy()
        if rise:
            high[axis]=positive
            pos[axis]+=1 if positive else -1
            hit=pos[axis]<=0 or closed[axis] and pos[axis]<3
            if hit!=closed[axis]:
                switches.append([when,axis,hit,*pos])
                closed[axis]=hit
            if when>start:
                rises[axis]+=1
        else:
            assert high[axis]==positive
            high[axis]=None
        positions.append(pos)
        times.append(when)
    assert high==[None]*3 and switches==d['switches']
    for state in d['states']:
        i=bisect_right(times,state['at'])
        assert state['edges']==i and state['xyz']==positions[i]
        assert state['commands']==bisect_right(commands,state['at'])
        assert not any(state[k] for k in ('queued','lines','e','loss','terminal'))
    et,net,width=motor(d)
    assert width==31 and all(b-a==31 for a,b in zip(et[::2],et[1::2],strict=True))
    for _,when,x,y,z,e,count in d['checkpoints']:
        assert positions[bisect_right(times,when)]==[x,y,z]
        assert count==bisect_right(et,when) and e==net[count]
    assert et[0]>start and et[-1]<commands[-3]
    assert [n for n,_,_ in d['packets'][-4:]]==[229,230,231,232]
    # The independent geometric audit expects M104 as its final command.
    job=dict(d,case='mesh',pulses=[p for p in d['pulses'] if p[0]>start],
             checkpoints=d['checkpoints'][:-1])
    with patch.object(layers.xyz,'START',start):
        corners=layers.xyz.check(job)
    base_pc,extra_pc=pcmap[0x2d454],pcmap[0x2d4f4]
    def ledger(rows):
        return bookings(rows,base_pc,extra_pc,previous)
    with patch.object(layers.flow,'bookings',ledger):
        extrusion=layers.flow.check(job,corners)
    assert (extrusion['base'],extrusion['extra'],extrusion['net'])==(840,2,842)
    assert extrusion['endDifference']==0 and d['depth']==40
    base,extra=ledger(d['book'])
    booked=sorted(base+extra)
    # A queue retirement can occur before a final held pulse. Preserve
    # pending and lead instead of requiring a settled motor at each corner.
    for t,_,x,y,z,e,pending,lead,*_ in d['retired']:
        assert e==net[bisect_right(et,t)]
        assert e+pending-lead==bisect_right(booked,t)
    counts,lag=window.sections.layers(d,corners)
    assert len(counts)==16
    return dict(xyz=d['states'][-1]['xyz'],xyzRises=rises,layers=counts,
                end=d['checkpoints'][-3][2:6],ePulseWidth=width,ePulses=len(et)//2,
                layerTail=lag,settledBeforeM114=commands[-3]-et[-1],
                duration=layers.elapsed(d['retired'],corners),extrusion=extrusion)


def heaters(d,reads,start):
    bed=warm.bed
    both,state=bed.power(d)
    assert state(start)[0]==6 and not any(state(d['states'][-1]['at']))
    assert all(state(t)[0]==6 for _,t,_ in reads)
    grants=[d['grants'],d['bedGrants']]
    passes=len(grants[0])
    assert len(grants[1])==passes>0
    # A late periodic update after both explicit shutdowns is allowed only
    # with zero proposals, disabled masks and no subsequent renewal.
    n=2*passes
    offers=d['offers']
    rest=offers[n:]
    assert len(rest)>=2 and len(rest)==2*(len(d['controllers'])-passes+1)
    assert [o[2:] for o in rest]==[[0,0],[1,0]]*(len(rest)//2)
    assert d['commands'][-2]<rest[0][0]<d['commands'][-1]<rest[1][0]
    for i,(time,_) in enumerate(d['controllers'][passes:]):
        assert rest[2*i+1][0]<time<rest[2*i+2][0]
    for o in rest[2:]:
        assert state(o[0])==(0,0)
    # From the first positive offer, each offer has one mask transition.
    # Include the two explicit shutdowns and every subsequent zero pair.
    masks=[(t,m) for t,m in d['leaseMask'] if t>offers[0][0]]
    assert len(masks)==len(offers)
    assert [m for t,m in masks]==[2]+[6]*(n-1)+[4]+[0]*(len(rest)-1)
    for i,((when,_),offer) in enumerate(zip(masks,offers,strict=True)):
        end=offers[i+1][0] if i+1<len(offers) else d['states'][-1]['at']
        assert offer[0]<when<end
    active=dict(d,controllers=d['controllers'][:passes],offers=offers[:n+2])
    stats=bed.overlap(active,state,shutdown=(0,1))
    epoch=d['timer3']
    phase=epoch+(1<<16)*256-d['wrap']
    assert 0<=phase<256
    margins=[]
    pwm=d['rows']['22']
    starts=[s for _,s,_,_ in pwm]
    for channel,series in enumerate(grants):
        bit=2<<channel
        out=d[('x4','x10')[channel]]
        assert not out[-1][1]
        for when,on in out:
            if on:
                j=bisect_right(starts,when)-1
                assert j>=0 and when<pwm[j][-1] and state(when)[0]&bit
        revoke=next(t for t,mask in d['leaseMask'] if t>series[-1][0] and not mask&bit)
        assert rest[channel][0]<revoke and out[-1][0]<d['states'][-1]['at']
        assert all(not mask&bit for t,mask in d['leaseMask'] if t>=revoke)
        stop=[t for t,_ in series[1:]]+[max(revoke,out[-1][0])]
        for i,((when,top),limit) in enumerate(zip(series,stop,strict=True)):
            # Normal Timer3, /256, counter initially zero. Infer the sample
            # plateau from the programmed compare and confirm that it
            # intersects the corresponding CLI..OCR transaction.
            assert 0<=top<65536
            ticks=(when-epoch+phase)//256
            sampled=ticks-(ticks-top+12500)%65536
            sample_at=epoch+256*sampled-phase
            cli=d['temperatures'][2*i+channel][0]
            assert sampled>=0 and sample_at<=when and cli<sample_at+256
            # Equality precedes flag visibility by one timer tick.
            equality=sample_at+12500*256
            assert when<limit<equality
            margins.append(equality-limit)
    return dict(**stats,minToEquality=min(margins),bothHighCycles=both,
                highReads=sum(state(t)==(6,6) for _,t,_ in reads),extraZeroPairs=len(rest)//2-1)


def uart(d,first,pcmap):
    name=d['focus']
    start=first['at']
    if name in old.WINDOW:
        reads,stats=window.wire(d,first)
    else:
        assert [s for _,s in d['sender']]==warm.PREFIX
        assert [t for t,_ in d['sender']]==[s['at']+10000 for s in d['states'][:4:2]]
        prefix=[[t+640*i,v] for t,s in d['sender'] for i,v in enumerate(s.encode())]
        limit,frames=warm.frames.make('buffer')
        expected=frames+[warm.SHUTDOWN]
        delay=HOLDS[name]
        assert d['packets'][43][0]==58 and d['packets'][43][1]==d['hold']+delay
        assert d['hold']==max(d['acks'][38][1]+640,d['packets'][42][2])
        wire,stats=warm.host.expand(start,limit,expected,d['packets'],d['acks'],d.get('retry'),
                                    91 if name=='fault' else None,delay)
        assert stats==dict(maxBytes=95,maxFrames=5,frames=218,bytes=3980)
        reads=d['reads'][len(prefix):]
        assert len(reads)==3980+159*(name=='fault')
        stats.update(wholeMaxRx=warm.bed.audit_wire(d,prefix+wire),wireBytes=len(wire),
                     jobMaxRx=max(t-end for end,t,_ in reads))

    # Check every ring transition, including at a heater observation. Unlike
    # a fixed phase assertion, record a nonempty ring at a new observation.
    raw=d['tx'][first['tx']:].encode('latin1')
    irqs=[r for r in d['rows']['26'] if r[1]>start]
    head=tail=first['tx']%64
    ctrl=0x98
    last=start
    events,grants=[],[]
    armed=0
    for row in d['txevents']:
        t,pc,tag,val,h,b,w,q,en,c=row
        assert t>last and (h,b,w)==(head,tail,ctrl)
        assert 0<=q<=40 and en in (5,7) and 7<=c<=225
        last=t
        if tag==pcmap[0xe438]:
            assert pc==tag and val==0
            grants.append([t,(h-b)%64,6,q,en])
            armed+=bool(ctrl&32)
            continue
        if tag==pcmap[0x2b740]:
            assert pc==tag and val==0
            row=[t,tx.REGULATE,tx.REGULATE,*row[3:]]
        else:
            assert tag in (tx.HEAD,tx.TAIL,tx.CTRL,tx.DATA)
            # All seven UART stores lie in the same relocated span as RX.
            row=[t,pc-(pcmap[0x2b740]-0x2b740),*row[2:]]
        if tag==tx.HEAD:
            head=val
        elif tag==tx.TAIL:
            tail=val
        elif tag==tx.CTRL:
            ctrl=val
        events.append(row)
    pubs,ends,stops,controls,unused,peak=tx.trace(events,start,first['tx'],raw,irqs)
    assert not unused and controls==[r for r in d['controllers'] if r[0]>start]
    assert grants==[r for r in d['temperatures'] if r[0]>start]
    assert ends[-1]<d['states'][-1]['at']
    acks,waits,bare,depths=[],[],[],[]
    pos=0
    for line in raw.splitlines(keepends=True):
        assert line.endswith(b'\r\n')
        line_end=ends[pos+len(line)-1]
        if line.startswith(b'ok '):
            acks.append([int(line[3:]),line_end])
        elif line==b'ok\r\n':
            bare.append(line_end)
        elif line==b'wait\r\n':
            waits.append(line_end)
            depths.append(pubs[pos][1])
        pos+=len(line)
    assert pos==len(raw) and acks==d['acks']
    assert raw.startswith(b'ok 15\r\nX:9.40 Y:0.00 Z:0.20 E:0.00\r\n')
    assert raw.endswith(b'ok 230\r\nX:33.17 Y:1.27 Z:2.00 E:3.00\r\nok 231\r\nTargetExtr0:0\r\nok 232\r\nTargetBed:0\r\n')
    if name in old.WINDOW:
        assert waits==d['waits'] and len(waits)==2
        assert bare==d['resync'][:1]
        if name=='gap':
            assert b'ok 47\r\nwait\r\nwait\r\n'+window.REPLAY.encode()+b'ok 48\r\n' in raw
        else:
            assert b'wait\r\nwait\r\nok 54\r\n' in raw
    elif name=='fault':
        assert bare==d['retry'][:1] and not waits
        assert b'ok 90\r\n'+window.focus.REPAIR.encode()+b'ok 91\r\n' in raw
        publication=pubs[raw.index(b'Error:')][0]
        lost=d['packets'][76][2]
        sync,replay,done=d['retry']
        assert lost<d['acks'][75][1]<publication<sync<replay<done
        assert d['commands'][82]<publication
        stats.update(repairClocks=done-lost,
                     xyDuringRepair=sum(lost<t<done and axis<2 and hi for t,axis,_,hi,*_ in d['pulses']),
                     eDuringRepair=sum(lost<t<done and hi for t,_,hi,_ in d['extruder']))
        # The corrupted N91 must not be dispatched before restoration.
        cursor=d['retry'][1]+64*640
        for i,(_,a,b) in enumerate(d['packets'][76:81],83):
            cursor+=b-a
            assert cursor<d['commands'][i]
        assert cursor==d['retry'][2]
    else:
        assert not bare and len(waits)==int(name!='steady')
        if waits:
            assert b'ok 57\r\nwait\r\nok 58\r\n' in raw
    repair={'gap':window.REPLAY,'fault':window.focus.REPAIR}.get(name)
    if repair:
        assert len(bare)==1 and raw.count(repair.encode())==1
        clean=dict(d,tx=d['tx'].replace(repair,'',1))
    else:
        clean=d
    stats.update(warm.reports(clean,first),peakTx=peak,txBytes=len(raw),waitDepth=depths,
                 waitEnd=waits,txEnabledAtCli=armed,jobCli=len(grants))
    return reads,stats


def windows(d,dense):
    # N15 M114 up to, but excluding, N230 M114 after N229 M400.
    commands=d['commands'][:-1]
    lo,hi=commands[7],commands[-2]
    rows=d['rows']
    assert all(a[-1]<=b[1] for calls in rows.values() for a,b in zip(calls,calls[1:]))
    parts=list(cpu.partition(rows,lo,hi))
    busy=[]
    for a,b,v in parts:
        if v:
            if busy and busy[-1][1]==a:
                busy[-1][1]=b
            else:
                busy.append([a,b])
    outside=sum(b-a for a,b,v in parts if not v)
    assert outside+sum(b-a for a,b in busy)==hi-lo
    longest,at=max((b-a,a) for a,b in busy)
    mix=cpu.witness(rows,at,longest,0)
    limits={}
    for width in (PERIOD,longest+1):
        t,free=cpu.minimum(parts,width)
        assert free>0
        limits[width]=cpu.witness(rows,t,width,free)
    assert limits[longest+1]['free']==1
    result=dict(span=hi-lo,outside=outside,longest=(longest,at),longestMix=mix,windows=limits)
    if dense:
        cpu.dense(dict(d,commands=commands),result)
        assert result['longestMix']==mix
    pwm=rows['22']
    result.update(overflowAck=warm.bed.clocks(d),pwm=max(w-u for u,_,w,_ in pwm),
                  longestTimer1=any((s,e)==(at,at+longest) for _,s,e in rows['17']),
                  longestADC=[t-at for _,t,_,_ in d['published'] if at<=t<at+longest],
                  adcGroups=len(d['published']),
                  adcLag=max(t-pwm[n-1][0] for n,t,_,_ in d['published']))
    return result


def changed_byte(d,h):
    """The first changed completion, assuming an initially idle receiver."""
    if d['focus']=='pause':
        n,_,anchor=d['packets'][42]
        poll,start,end=d['packets'][43]
        ack,lf=d['acks'][38]
        assert (n,poll,ack)==(57,58,53) and anchor<lf
        assert start==lf+640+HOLDS['pause'] and end-start==7*640
        lo,hi=lf+1280,start+640
        rows=[r for r in d['reads'] if anchor<=r[0]<=hi]
        assert len(rows)==2 and rows[0][0]==anchor and rows[0][1]<lo
        assert rows[-1][0]==hi and rows[-1][2]==0x83
    else:
        early,late=d['waits']
        lo,hi=early+640,late+1280
        assert max(t for u,t,_ in d['reads'] if u<lo)<early
        assert min(u for u,t,_ in d['reads'] if u>=lo)==hi
        drained,=[t for t,q,*_ in d['retired'][:-1] if not q]
        assert early<drained<late
    age=old.admission.upper(h,lo,hi)
    observed,=[t-u for u,t,_ in d['reads'] if u==hi]
    assert observed<=age
    return dict(earliest=lo,latest=hi,positions=hi-lo+1,ageBound=age,below1280=age<1280)


def audit(data,grid,pcmap,previous=False,dense=False):
    first=warm.common(data)
    name=data['focus']
    reads,wire=uart(data,first,pcmap)
    tamper(data,first,reads)
    with patch.object(old.admission,'first_poll',changed_byte):
        gaps=old.admission.check(data,grid)
    if name in old.WINDOW:
        gaps['reply']=changed_byte(data,grid['rxIrq'])
    if previous and name in ('pause','ack','gap'):
        res=old.admission.first_poll(data,grid['rxIrq']) if name=='pause' else old.first_after_wait(data,grid)
        assert gaps['N58' if name=='pause' else 'reply']['ageBound']==res['ageBound']
    drains=[r for r in data['retired'][:-1] if r[1]==0]
    assert len(drains)==int(name in ('pause','aligned','ack','gap'))
    if drains:
        stop,=drains
        resume=data['waits'][1]+640 if name in old.WINDOW else data['packets'][43][1]
        index={'gap':40,'ack':46}.get(name,50)
        good=data['packets'][index-7]
        assert stop[0]<resume<=good[1]<good[2]<data['commands'][index]
        assert data['commands'][index-1]<stop[0]
        assert not any(stop[0]<t<=resume for t,*_ in data['pulses'])
        assert not any(stop[0]<t<=resume for t,_,_ in data['reads'])
        assert data['checkpoints'][index][2:6]==stop[2:5]+[stop[5]-1]
        last=[(t-stop[0],k) for t,k,hi,_ in data['extruder'] if hi and stop[0]<t<=resume]
        assert len(last)==1 and last[0][1]==-1
        gaps.update(emptyAt=stop[0],resumeAfter=resume-stop[0],lastE=last[0][0],
                    acceptedFrameAfter=good[2]-stop[0],position=stop[2:6])
    timing=windows(data,dense)
    assert wire['wholeMaxRx']<1280 and timing['overflowAck']<PERIOD and timing['pwm']<4032
    return dict(name=name,origin=first['at'],motion=motion(data,first['at'],pcmap,previous),
                uart=wire,heating=heaters(data,reads,first['at']),timing=timing,opportunities=gaps)


def reject(fn,*args):
    try:
        fn(*args)
    except (AssertionError,ValueError):
        return
    raise AssertionError(('accepted altered evidence',fn.__name__))


def controls():
    cpu.controls()
    base=[[10,20,UNIT-1,0],[12,20,2,UNIT-1]]
    post=[14,22,2,1]
    pre=[14,22,2,UNIT+1]
    for previous,good,bad in ((False,post,pre),(True,pre,post)):
        assert bookings(base+[good],20,22,previous)==([10,12],[14])
        for rows in (base,base+[bad],base+[good,good],base+[[14,22,1,1]],
                     base+[[11,22,2,1]],base+[[14,20,2,1]]):
            reject(bookings,rows,20,22,previous)


def tamper(d,first,reads):
    # Exercise semantic checks independently of the hash and pair checks.
    old_level=d['extruder'][0][2]
    d['extruder'][0][2]=not old_level
    try:
        reject(motor,d)
    finally:
        d['extruder'][0][2]=old_level
    for channel in ('grants','bedGrants'):
        grant=d[channel][0]
        grant[1]^=32768
        try:
            reject(heaters,d,reads,first['at'])
        finally:
            grant[1]^=32768
    row=d['rows']['22'][0]
    saved=row[2]
    row[2]=row[0]+4032
    try:
        reject(warm.bed.clocks,d)
    finally:
        row[2]=saved


def image_sites(img,site,gates):
    site.route.joint_auto.check_gates(img,gates)
    pcmap=site.sites(img)
    # This proof covers the Z-hop layout with the ECMP commit only.
    delta=pcmap[0x2b740]-0x2b740
    assert delta==2 and pcmap[0x29f80]==0x29f82 and pcmap[0x29f84]==0x29f86
    assert pcmap[0x2d454]==0x2d456 and pcmap[0x2d4f4]==0x2d4fa
    assert bytes(img.flash[0x2d4cc:0x2d4dc]).hex()=='4093de075093df076093e0077093e107'
    assert img.symbols['__vector_17']==0xe5ba and img.symbols['_etext']==247216
    for address,pcs in tx.PCS.items():
        if address in (tx.REGULATE,tx.GRANT):
            continue
        for pc in pcs:
            size,op,args,_=img.code[pc+delta-4]
            assert (size,op)==(4,'sts') and int(args[0],0)==address
    return {**{k:hex(v) for k,v in site.layout(img).items()},
            'observers':{hex(k):hex(v) for k,v in pcmap.items()}}


def program(path,index,build,archives,gates=None,pilot=None):
    assert sha256(path.read_bytes()).hexdigest()==archives[index]
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import contour_sites as site
    with ZipFile(path) as z:
        status=json.loads(z.read('summary.json'))
        assert status['sha']==build and not status['failures']
        assert len(z.namelist())==len(set(z.namelist()))
        def member(name):
            body=z.read(BOARD+'/'+name)
            if name==site.DIS:
                _,body=body.split(b'Disassembly of section .text:\n')
            return sha256(body).hexdigest()
        img=site.route.cold_boot.linked.Image(path,BOARD)
        pins=dict(ELF=member(site.ELF),FLASH=sha256(img.flash).hexdigest(),
                  PINS={k:member(k) for k in (site.DIS,site.SYMS,site.HEX)})
        assert pins['ELF']==status['targets'][BOARD]['elf_sha256']
        if index==0:
            report=json.loads(z.read('task0032/irq-cpu.json'))
            assert report['testedMerge']==build
            vector=report['boards'][BOARD]['17']
            assert vector['conditionalOwnCpuBudget']['elfSha256']==pins['ELF']
            gates=vector['pendingAdvanceGate']
        else:
            report=json.loads(z.read('overflow-readiness.json'))
            assert report['testedMerge']==build and report['sha256']==archives[0]
        mapping=image_sites(img,site,gates)
    candidates=[dict(input=dict(BUILD=build,ARCHIVE=archives[index]),
                     image=pins,map=mapping,kind='candidate',report=archives[0],releaseProof=False)]
    if pilot:
        directory,objdump=pilot
        assert index==0 and directory.is_dir() and objdump.name=='avr-objdump'
        other,meta,observed,_=site.load_image(directory,objdump)
        assert not meta and observed['FLASH']==pins['FLASH']
        assert all(observed['PINS'][k]==pins['PINS'][k] for k in (site.HEX,site.SYMS))
        # The local debug sections and the lines in objdump -S may differ.
        # Compare *all* decoded instructions and bytes, including build date.
        assert other.code==img.code and other.flash==img.flash
        assert other.symbols==img.symbols and other.sizes==img.sizes and other.initial==img.initial
        assert image_sites(other,site,gates)==mapping
        candidates.append(dict(input={},image=observed,map=mapping,kind='pilot',
                               report=site.model.ARDUINO,releaseProof=False))
    return candidates,gates


def programs(archives,pilot,pins):
    build,*checksums=pins
    assert re.fullmatch('[a-f0-9]{40}',build)
    assert len(set(checksums))==len(checksums)==2 and all(re.fullmatch('[a-f0-9]{64}',x) for x in checksums)
    if pilot:
        # Validate the ELF-checking tools against the pinned Native report.
        assert sha256(archives[1].read_bytes()).hexdigest()==checksums[1]
        with ZipFile(archives[1]) as z:
            tools=json.loads(z.read('summary.json'))['toolchain_sha256']
        for name in ('avr-nm','avr-objdump','avr-objcopy'):
            assert sha256(pilot[1].with_name(name).read_bytes()).hexdigest()==tools[name]
    a,gates=program(archives[0],0,build,checksums,pilot=pilot)
    n,_=program(archives[1],1,build,checksums,gates)
    assert a[0]['map']['observers']==n[0]['map']['observers']
    assert a[0]['image']['PINS']['symbols.txt']==n[0]['image']['PINS']['symbols.txt']
    print(json.dumps(dict(programs=a+n),sort_keys=True),flush=True)
    return a,n


def manifests(path,wanted,profiles):
    sources={}
    for file in sorted(path.rglob('*capture.json')):
        meta=json.loads(file.read_bytes())
        assert any(all(meta.get(k)==v for k,v in item.items()) for item in wanted),file
        if file.name=='capture.json':
            names=meta['profiles'].keys()
        else:
            assert file.name.endswith('.capture.json')
            names=[file.name.removesuffix('.capture.json')]
        for name in names:
            assert name in PROFILES and name in meta['profiles']
            pins=meta['profiles'][name]
            assert set(pins)=={name,name+'.gaps'}
            row=(file.parent,pins,meta['origin'],meta['kind'])
            # Per-profile checkpoints and the final manifest in one
            # directory must describe exactly the same completed output.
            assert name not in sources or sources[name]==row
            sources[name]=row
    assert set(profiles)<=sources.keys(),(path,set(profiles)-sources.keys())
    return sources


def compare(archives,folders,profiles,dense,pilot,identity):
    previous=not archives
    if previous:
        origins=[{name:(folder,{name:PROFILES[name],name+'.gaps':old.GRIDS[name]},120503505,'historical')
                  for name in profiles} for folder in folders]
        pcmap={k:k for k in (0x2d454,0x2d4f4,0xe438,0x2b740)}
    else:
        a,n=programs(archives,pilot,identity)
        pcmap={int(k,16):int(v,16) for k,v in a[0]['map']['observers'].items()}
        origins=[manifests(root,wanted,profiles) for root,wanted in zip(folders,(a,n),strict=True)]
    for name in profiles:
        (left,pins,lo,kind),(right,other,hi,native)=(source[name] for source in origins)
        assert left.resolve()!=right.resolve() and pins==other and lo==hi
        def read(suffix):
            key=name+suffix
            body=(left/key).read_bytes()
            assert body==(right/key).read_bytes() and sha256(body).hexdigest()==pins[key]
            return json.loads(body)
        d,g=read(''),read('.gaps')
        assert d['focus']==name and d['states'][4]['at']==lo
        result=audit(d,g,pcmap,previous,dense)
        if previous:
            worst=result['timing']['windows'][PERIOD]
            assert (worst['at'],worst['free'])==(122082371,801)
        result.update(pins=pins,sources=[kind,native])
        print(json.dumps(result,sort_keys=True),flush=True)
    print('MATCH',len(profiles),'complete',set(profiles)==set(PROFILES),'releaseProof=False')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dense',action='store_true')
    parser.add_argument('--old',action='store_true')
    parser.add_argument('--images',action='store_true')
    parser.add_argument('--pins',nargs=3,metavar=('COMMIT','SHA_A','SHA_N'))
    parser.add_argument('--pilot',nargs=2,type=Path,metavar=('X44_DIR','avr-objdump'))
    parser.add_argument('paths',nargs='*')
    args=parser.parse_args()
    if not __debug__:
        raise SystemExit('Assertions required')
    controls()
    if args.paths and (bool(args.pins)==args.old):
        parser.error('Supply --pins COMMIT SHA_A SHA_N for the current pair only')
    if args.images:
        if args.old or len(args.paths)!=2:
            parser.error('Supply exactly the two current archives in image mode')
        programs(list(map(Path,args.paths)),args.pilot,args.pins)
        print('Images checked. No traces supplied. releaseProof=False')
    elif args.paths:
        if args.old and args.pilot:
            parser.error('The pilot only applies to the current pair')
        count=2 if args.old else 4
        if len(args.paths)<count:
            parser.error('Missing input directories or archives')
        paths=list(map(Path,args.paths[:count]))
        names=args.paths[count:] or list(PROFILES)
        assert len(set(names))==len(names) and set(names)<=PROFILES.keys()
        compare(paths[:-2],paths[-2:],names,args.dense,args.pilot,args.pins)
    elif args.pilot or args.old or args.pins:
        parser.error('Missing input directories or archives')
    else:
        print('CPU and ECMP controls passed. No firmware traces supplied.')
