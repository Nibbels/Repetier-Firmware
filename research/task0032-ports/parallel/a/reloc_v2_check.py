"""Read-only checks on the short V2 history, N14 to N273 on the X44 pilot.
Supply pilot directory, avr-objdump, output directory of reloc_v2.py.
Requires parallel/a, C 0aaa5d15 parallel/c and task0032-ports on PYTHONPATH.
"""
from bisect import bisect_right
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import struct
import sys

import reloc_v2 as host
from reloc_refill_check import machine,planner
from joint import solo_continuity as points, solo_credit as credit
import solo_endpoint_print_check as wire

HEAD,BATCH,SINGLE,WRITE=0x672,0x33a58,0x33acc,0x3396a
PINS={'275':'a07944075a5811feac6dafc5d6cfd8857b1024ba613da58060597ec04ebde52c',
      '500':'bb65c6b5c4727fc899cdaafe7932315237e46b7b381a442e6898c0a755c9cb90',
      'ascii':'075cfbae2be11c7ddf31ea6c117398ce407570577ca565021ff0874c6d4c77b1'}
EXTERNAL='1dddac7fb13ffa04211dbc67db3e7b67398811fe7bab88716a201d173f51c880'


def placed(app,objdump):
    img,_,pins,_=host.site.load_image(app,objdump)
    assert app.is_dir() and pins['ELF']==host.PILOT
    host.locations(img)
    ram,fifo,depths,gm,_,_=machine(img)
    assert tuple(gm)==host.GUARD and ram[0x66a]==HEAD
    assert (fifo[0x2db18],fifo[0x2cc5c])==(0x102a0,0xf3e4)
    for pc,dest,reg in ((BATCH,HEAD,'r25'),(SINGLE,HEAD,'r25'),(WRITE,0xc6,'r25'),
                       (0x2d97e,host.MODE,'r1'),(0x2db54,host.MODE,'r24'),
                       (0x2db64,host.RECEIVE+17,'r24')):
        assert img.code[pc-4][:3]==(4,'sts',(f'0x{dest:04X}',reg))
        assert img.flash[pc-2:pc]==dest.to_bytes(2,'little')
    return depths,gm


def arrivals(d):
    # The same 256 binary motions for all branches. Only N271 changes
    # format in the additional mixed control.
    from solo_endpoint_binary import packets
    frames=packets()
    if d['case']=='ascii':
        frames[256]=b'N271 M400*35\n'
    tx=d['tx']
    assert all(t not in tx for t in ('Error:', 'Resend:', 'Skip'))
    entry=d['states'][4]
    assert entry['commands']==7 and not entry['queued']
    prefix=[(t+i*640,v) for t,s in d['sender'] for i,v in enumerate(s.encode())]
    assert bytes(v for t,v in prefix)==(b'G28\nM104 S210\nM105\nG1 Z0.2 F300\n'
        b'G1 X9.4 F5880\nM400\nM114\nN14 M110*22\n')
    data=[list(row) for row in prefix]
    acks=d['acknowledgements']
    for i,((n,t,u),frame) in enumerate(zip(d['packets'],frames,strict=True)):
        start=max(data[-1][0],entry['at']+10000 if i<5 else acks[i-5][1]+640)
        if n==238:
            assert start==d['before']
            start+=d['ms']*16000
        assert (n,t,u)==(i+15,start,start+len(frame)*640)
        data.extend([t+(j+1)*640,b] for j,b in enumerate(frame))
    age=wire.base.audit_wire(d,data)
    if d['case']!='ascii':
        assert wire.wire(d,True,pause=d['ms']*16000)==age
    return age


def modes(d,pub):
    # M110 resets the verified replay mode without entering the FIFO.
    reset,=[r for r in d['modes'] if r[1]==0x2d97e]
    assert reset[2:4]==[host.MODE,0] and reset[6]==14
    changes=[r for r in d['modes'] if r[0]>reset[0]]
    fifo=[row for row in d['storage'] if row[0]>reset[0]]
    assert len(changes)==len(fifo)==2*259
    adds=[r for r in fifo if r[2]<r[3]]
    pops=[r for r in fifo if r[2]>r[3]]
    assert len(adds)==len(pops)==259
    assert all(0<=before<=2 and 0<=after<=2 and abs(after-before)==1
               for t,pc,before,after,*_ in fifo)
    assert all(a[0]<b[0] and a[3]==b[2] for a,b in zip(fifo,fifo[1:]))
    old=0
    selected=[]
    for i,(add,pop,change,setflag) in enumerate(zip(adds,pops,changes[::2],changes[1::2],strict=True)):
        n=i+15
        mode=1 if d['case']=='ascii' and n==271 else 2
        assert add[1]==0x2db18 and add[5:]==[n,n,old] and pop[1]==0x2cc5c
        assert change[1:]==[0x2db54,host.MODE,mode,old,n,n,255,int(old==2)]
        assert setflag[1:]==[0x2db64,host.RECEIVE+17,int(mode==2),mode,n,n,255,int(old==2)]
        assert d['packets'][i][2]<add[0]<change[0]<setflag[0]<pub[n]<d['commands'][i+7]<pop[0]
        if n in (15,270,271,272,273):
            selected.append([n,mode,change[0]])
        old=mode
    return selected


def backlog(d,depthmap):
    marks=d['packets']
    acks=d['acknowledgements']
    result=credit.window(marks,acks)
    assert result==dict(maxBytes=110,maxFrames=5,frames=259,
                        bytes=5669 if d['case']=='ascii' else 5666)
    with patch.multiple(credit.actual,HEAD=HEAD,BATCH=BATCH,SINGLE=SINGLE,WRITE=WRITE):
        pub,_,extra=credit.actual.replies(d,d['replies'])
    calls=d['commands'][7:]
    _,starts,ends=zip(*marks)
    heads=list(pub.values())
    credit.dispatch(ends,heads,calls)
    normalized=[[t,a,b,depthmap[pc]] for t,a,b,pc in d['depths']]
    pressure=credit.pressure(normalized,starts,ends,heads,[t for _,t in acks],calls)
    assert (pressure['intervals'],pressure['dispatches'],pressure['fiveFollowing'])==(82,68,43)
    assert extra=={78:'busy: processing\r\n',273:'X:51.20 Y:0.00 Z:0.20 E:3.20\r\n'}
    lines=d['tx'][d['states'][4]['tx']:].splitlines()
    assert [s for s in lines if s.startswith('ok')]==[f'ok {n}' for n in range(15,274)]
    assert [s for s in lines if not s.startswith('ok')]==[
        'busy: processing','X:51.20 Y:0.00 Z:0.20 E:3.20','TargetExtr0:0']
    return dict(**result,full=pressure,extra=extra,modeChanges=modes(d,pub))


def axes(d):
    duration=wire.base.clocks(d)
    times,positions=wire.base.path(d,print_count=266)
    et,net,width=wire.motor(d)
    assert d['x4'][0][1] and not d['x4'][-1][1] and d['leaseMask'][-1][1]==0
    assert len(d['checkpoints'])==266 and [v for _,v in d['x44']]==[True]
    for i,t in enumerate(d['commands']):
        j=bisect_right(et,t)
        assert d['checkpoints'][i]==[i+1,t,*positions[bisect_right(times,t)],net[j],j]
    assert d['checkpoints'][264][2:]==[7802,0,254,896,len(et)]
    assert positions[-1]==[7802,0,254] and net[-1]==896
    assert times[-1]<d['commands'][264] and et[-1]<d['commands'][264]
    assert d['states'][-1]['z']==[254,256,0,-2,-2] and d['states'][-1]['cmp']
    assert all(not d['states'][-1][k] for k in ('terminal','loss','lines','queued'))
    assert d['adc13']==107 and not d['adcLost'] and d['mode']=='binary'
    return dict(end=positions[-1]+[net[-1]],minEWidth=width,overflow=duration,
                eBack=sum(s==-1 and high for _,s,high,_ in d['extruder']))


def fields(slot):
    raw=bytes.fromhex(slot)
    assert len(raw)==65
    return struct.unpack_from('<HHHH',raw,52)


def retirement(d,xs,gm,depthmap):
    # Pair admissions with physical retirements, respecting warmups and
    # shared slots. Check X counts independently against the wire targets.
    edges,done=points.signal(d)
    x=[t for t,s in edges['x']]
    assert [s for t,s in edges['x']]==[-1]*1402+[1]*7772
    pubs={n:[] for n in range(15,271)}
    exits=[]
    levels=[0]
    ticks=[]
    for (t,a,b,pc),record in zip(d['depths'],d['slots'],strict=True):
        assert record[0]==t and 0<=record[1]<40 and a==levels[-1]
        assert record[-1]==bisect_right(d['commands'],t)+7
        ticks.append(t)
        levels.append(b)
        if depthmap[pc]==0x1707a:
            pubs[record[-1]].append(record)
        else:
            assert depthmap[pc]==0x28484
            exits.append((t,b,record))
    def depth_at(t):return levels[bisect_right(ticks,t)]
    warm=[]
    repeated=[]
    plan=[]
    for n,slots in pubs.items():
        assert len(slots) in (0,1,5)
        if not slots:
            assert plan and plan[-1][0]==n-1 and n-1 not in repeated
            plan[-1]=(n,plan[-1][1])
            repeated.append(n)
            continue
        if len(slots)==5:
            warm.append(n)
            for rec in slots[:-1]:
                assert bytes.fromhex(rec[3])[1]&1
                plan.append((None,rec))
        assert not bytes.fromhex(slots[-1][3])[1]&1
        plan.append((n,slots[-1]))
    assert len(plan)==len(exits)==256-len(repeated)+4*len(warm)
    assert repeated==[57,223,265]
    retired={}
    empty=[]
    rises=0
    for (n,p),(t,left,r) in zip(plan,exits,strict=True):
        assert p[0]<t and p[1]==r[1]
        if n:
            retired[n]=(t,left,r)
            rises=1402+xs[n-14]-30
        assert bisect_right(x,t)==rises,(n,rises,bisect_right(x,t))
        if left==0:
            assert n
            empty.append(n)
    assert empty[-1]==270 and warm==[15]+[n+1 for n in empty[:-1]]
    assert empty==([237,270] if d['ms']==500 else [270])
    assert tuple(d['guards'])==tuple(gm)
    decisions={}
    for n in (238,239):
        checks=[[t,k,gm[pc],a,*other] for t,k,pc,a,*other in d['joins'] if k==n]
        assert checks and all(depth_at(r[0])==r[3] for r in checks)
        action=planner.decision(checks,n in warm)
        p=pubs[n][-1]
        end,left,r=retired[n-1]
        assert d['commands'][n-8]<checks[0][0]<p[0]
        rate=checks[-1][5] if action=='pair' else 0
        assert fields(p[3])[1]==fields(retired[n][2][3])[1]==fields(r[3])[2]==rate
        if n not in warm:
            assert fields(p[2])[2]==rate
        j=bisect_right(x,end)
        assert x[j-1]<end<x[j]
        decisions[n]=dict(route=action,tests=[[t,q] for t,_,pc,q,*_ in checks
                          if pc in (planner.FIRST[0],planner.SECOND[0])],
                          rate=rate,publish=p[0],retire=end,remaining=left,
                          gap=x[j]-x[j-1],prevX=xs[n-15],
                          reverse=sum(s==-1 for t,s in edges['e'] if x[j-1]<t<x[j]))
    summary=[(r['route'],[q for t,q in r['tests']],r['rate'],r['remaining']) for r in decisions.values()]
    assert summary==([('warmup',[4],0,0),('pair',[4,4],2947,13)] if d['ms']==500 else
                     [('first',[2],0,6),('first',[2],0,13)])
    return dict(warm=warm,repeats=repeated,drains=empty[:-1],joins=decisions,
                firstN238=d['packets'][223][1],origin=d['before']),retired


def marks(d,retired,xs):
    # Retain the old physical and mesh oracles. Derive line-to-slot
    # landmarks from this run instead of assuming historical depths.
    chosen={n:retired[n][:2] for n in points.LINES}
    profile=points.job.profile()
    mesh=dict(enumerate((z+256 for z in points.job.heights(profile,xs[216:])),start=xs[216]))
    def own(ms,depths):
        assert ms==d['ms'] and depths==d['depths']
        return chosen
    original=points.controls
    def changed_mark(edges,at,start,n):
        # The positive Z edge now falls in N240 on both runs. The
        # original loss, duplicate and late-edge checks still apply.
        if start==points.START['z']:
            n=240
        return original(edges,at,start,n)
    with patch.object(points,'marks',own),patch.object(points,'controls',changed_mark):
        return points.run_one(d,xs,mesh)


def prefix(a,b,n):
    count=n-15
    assert a['packets'][:count]==b['packets'][:count]
    assert a['acknowledgements'][:count-4]==b['acknowledgements'][:count-4]
    cut=min(d['packets'][count][1] for d in (a,b))+640
    for key in ('replies','storage','modes','slots','joins','reads','pulses','extruder','depths','received'):
        assert [r for r in a[key] if r[0]<cut]==[r for r in b[key] if r[0]<cut],key
    return cut


def controls(d,depthmap,gm,xs):
    def reject(check,row,key,value):
        original=row[key]
        row[key]=value
        try:
            check()
        except (ValueError,AssertionError):
            return 1
        finally:
            row[key]=original
        raise AssertionError(('accepted damaged trace',key))
    wire_check=lambda:backlog(d,depthmap)
    move_check=lambda:retirement(d,xs,gm,depthmap)
    count=0
    head=next(r for r in d['replies'] if r[1]==BATCH and r[0]>d['commands'][7])
    count+=reject(wire_check,head,4,(head[4]+1)%64)
    mode,=[r for r in d['modes'] if r[1]==0x2db54 and r[5]==271]
    count+=reject(wire_check,mode,3,3-mode[3])
    guard=next(r for r in d['joins'] if r[1]==239)
    count+=reject(move_check,guard,3,guard[3]+1)
    publish,=[r for r,s in zip(d['slots'],d['depths'],strict=True) if r[-1]==239 and s[1]<s[2]]
    slot=bytearray.fromhex(publish[3])
    slot[54]^=1
    count+=reject(move_check,publish,3,slot.hex())
    return count


def main(app,objdump,folder):
    depthmap,gm=placed(app,objdump)
    xs=points.job.moves()
    data,results,positions={},{},{}
    for case,pin in PINS.items():
        raw=(folder/(case+'.json')).read_bytes()
        assert sha256(raw).hexdigest()==pin
        d=data[case]=json.loads(raw)
        assert d['case']==case and d['elf']==host.PILOT and d['releaseProof'] is False
        assert d['bank']==host.pair.bank.watch.BANK and d['external']==EXTERNAL
        assert d['before']==143644506
        assert d['ms']==(500 if case=='500' else 275)
        age=arrivals(d)
        flow=backlog(d,depthmap)
        motion,landmarks=retirement(d,xs,gm,depthmap)
        signals=axes(d)
        pos,geometry=marks(d,landmarks,xs)
        geometry['invalidRowsRejected']=controls(d,depthmap,gm,xs)
        positions[case]=pos
        results[case]=dict(sha256=sha256(raw).hexdigest(),rx=age,flow=flow,signals=signals,
                           motion=motion,geometry=geometry)
        print(case,json.dumps(results[case],sort_keys=True),flush=True)
    split=prefix(data['275'],data['500'],238)
    transition=prefix(data['275'],data['ascii'],271)
    compare={}
    for key in ('500','ascii'):
        diff={k:points.differences(positions['275'][k],positions[key][k]) for k in points.START}
        assert all(not d['end'] for d in diff.values()) and not diff['x']['different']
        assert [(diff[k]['different'],diff[k]['peak']) for k in ('e','z')]==(
            [(19,7),(2,1)] if key=='500' else [(16,1),(0,0)])
        compare[key]=diff
    print(json.dumps(dict(prefix=[split,transition],differences=compare,releaseProof=False),sort_keys=True))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:raise SystemExit(__doc__)
    main(*(Path(p).resolve() for p in sys.argv[1:]))
