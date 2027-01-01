"""Join TIMSK0 writes to E/Z edges, queued motion, grants and actual RX.

Run after reloc_bound and reloc_six with the root containing six profiles.
For diagnostics pass selected profile names after the directory.
"""
from bisect import bisect_left as left,bisect_right as right
from hashlib import sha256
import json
from pathlib import Path
import sys

PROFILES=('steady','fault','aligned','pause','ack','gap')


def counters(edges):
    times,levels=[],[0]
    for t,direction in edges:
        assert direction in (-1,1) and (not times or t>times[-1])
        times.append(t)
        levels.append(levels[-1]+direction)
    return times,levels


def audit(d,writes):
    begin=d['states'][4]['at']
    assert begin==120466718 and writes
    ends=[r[0] for r in d['reads']]
    reads=[r[1] for r in d['reads']]
    assert ends==sorted(ends) and reads==sorted(reads)
    assert all(t<r<t+1280 for t,r in zip(ends,reads,strict=True))
    books=[r[0] for r in d['book']]
    edges,motor=counters((t,s) for t,s,high,_ in d['extruder'] if high)
    assert len(books)==motor[-1]==842
    ztimes,zpos=counters((t,1 if sign else -1) for t,k,sign,high,*_ in d['pulses'] if k==2 and high)
    xy=[[t for t,k,_,high,*_ in d['pulses'] if k==axis and high] for axis in (0,1)]
    a=d['rows']['21']
    selected=[s for _,s,_ in a]
    t1=d['rows']['17']
    step=[s for _,s,_ in t1]
    tx=d['txSelections']
    txat=[s for s,*_ in tx]
    assert txat==sorted(txat)
    # First controller entry through the last positive grant in each pair.
    masks=[t for t,_ in d['leaseMask'] if t>d['controllers'][0][0]]
    hot=[(row[0],masks[2*i+1]) for i,row in enumerate(d['controllers'][:len(d['grants'])])]
    assert all(s<e for s,e in hot)
    windows=[]
    last=begin
    consumed=left(selected,begin)
    active=False
    for row in writes:
        (t,pc,old,new,p,h,relax,interval,wait,direction,drain,advance,inhibit,
         z,nom,over,target,applied,depth,fifo,control,queued,i)=row
        if t<begin:continue
        assert last<t
        last=t
        assert (new^old)==2 and i==0 and interval==36 and advance and not inhibit
        assert not wait and not over and not drain and direction in (-1,0,1)
        assert z==nom+applied==40+zpos[right(ztimes,t)]
        assert right(books,t)==motor[right(edges,t)]+p-h
        assert fifo==right(ends,t)-right(reads,t)
        if not active:
            assert pc==0x1830c and (old,new)==(5,7) and p and depth and relax==70
            j=right(step,t)-1
            _,entry,ret=t1[j]
            assert j>=0 and entry<t<ret
            x,y=[right(axis,ret)-right(axis,entry) for axis in xy]
            assert x+y==1
            assert left(selected,t)==consumed
            flag,start,stop=a[consumed]
            assert t<start<stop and flag<=start
            # A natural equality can set OCF0A while OCIE0A is still masked.
            # Require the specific retained comparison in this history.
            if t==137852929 and d['focus']=='gap':
                assert (flag,start,stop)==(t-1,t+8,t+188)
                assert a[consumed-1]==[137705472,137705472,137705617]
                assert flag-a[consumed-1][0]==9*16384
                assert (p,h,direction,target-applied)==(2,3,-1,0)
                assert a[consumed+1][0]==flag+44*64
            else:
                assert flag>t
            before,after=right(txat,t),left(txat,ret)
            assert all(u>t for u in txat[before:after])
            atcut=sum(pc==0x2c07a for _,pc,_ in tx[before:after])
            windows.append(dict(t=t,p=p,h=h,dir=direction,z=target-applied,x=x,
                depth=depth,fifo=fifo,udrie=bool(control&32),tx=after-before,cut=atcut,
                controller=any(s<t<e for s,e in hot),delay=start-t,done=stop-t))
        else:
            assert pc==0x2b374 and (old,new)==(7,5)
            w=windows[-1]
            consumed=right(selected,t)
            _,s,e=a[consumed-1]
            assert w['t']<s<t<e
            # A final held reverse step is allowed. Check the actual balance,
            # including intervening lead changes and fresh E bookings.
            assert (e-s,p) in ((145,0),(168,-1))
            w.update(disable=t-w['t'],held=p,rx=right(ends,t)-right(ends,w['t']))
            if w['z']:
                origin=w['t']
                first=right(ztimes,origin)
                assert first<len(ztimes)
                w.update(nextZ=ztimes[first]-origin,
                         rxDistance=min(abs(origin-v) for v in ends),
                         txDistance=min(abs(origin-v) for v in txat))
        active=not active
    assert not active and windows and consumed==len(a)
    return windows


def report(rows):
    z=[r for r in rows if r['z']]
    return dict(arms=len(rows),x=sum(r['x'] for r in rows),
        pending=sum(bool(r['fifo']) for r in rows),newEnds=sum(r['rx'] for r in rows),
        tx=sum(bool(r['tx']) for r in rows),cut=sum(r['cut'] for r in rows),
        duringController=sum(r['controller'] for r in rows),
        held=sum(bool(r['held']) for r in rows),openZ=len(z),
        maxSelect=max(r['delay'] for r in rows),maxOff=max(r['disable'] for r in rows),
        minZSlack=min((r['nextZ']-r['disable'] for r in z),default=None),
        pendingZ=sum(bool(r['fifo'] or r['rx'] or r['udrie'] or r['tx']) for r in z),
        minRX=min((r['rxDistance'] for r in z),default=None),
        minTX=min((r['txDistance'] for r in z),default=None))


def n91(d,rows):
    # The last byte changes, the interrupt prefix and scheduling do not.
    was_bad=d['focus']=='fault'
    w,=[r for r in rows if r['z'] and r['fifo']]
    t=w['t']
    assert (t,w['x'],w['depth'],w['fifo'],w['z'],w['controller'])==(140059643,1,40,1,1,True)
    assert (w['p'],w['h'],w['dir'],w['rx'],w['tx'],w['udrie'])==(2,1,-1,0,0,False)
    assert (w['delay'],w['disable'],w['held'],w['nextZ'])==(133,8309,0,32987)
    packet,next_packet=d['packets'][76:78]
    assert packet==[91,t-12185,t-25] and next_packet[0]==92
    assert [r[0] for r in d['packets'][72:77]]==list(range(87,92))
    assert d['acks'][71:73]==[[86,t-12825],[87,t+562414]]
    assert next_packet[1]==d['acks'][72][1]+640
    assert d['reads'][1482]==[t-25,t+41,50+int(was_bad)]
    assert d['reads'][1483][0]==next_packet[1]+640
    assert not any(t-4323<=s<=t+17875 for s,*_ in d['txSelections'])
    def rel(vector):
        return [tuple(x-t for x in r) for r in d['rows'][str(vector)] if t-26<=r[1]<t+8351]
    assert rel(25)==[(-25,8,90)]
    assert rel(21)==[(133,133,313),(2949,2949,3180),(5509,5509,5740),(8069,8205,8350)]
    assert [(s-t,k) for s,k,up,_ in d['extruder'] if t<s<t+8350 and up]==[(3064,1),(5624,1)]
    assert d['controllers'][15][0]==t-4323
    assert [(u-t,n,p) for u,_,n,p in d['offers'][30:32]]==[(7227,0,250),(14538,1,255)]
    assert [r[0]-t for r in d['temperatures'][30:32]]==[7267,17488]
    assert [d[k][15][0]-t for k in ('grants','bedGrants')]==[7575,17802]
    assert [u-t for u,m in d['leaseMask'] if m==6 and t<u<t+18000]==[7643,17875]
    ack,command=d['acks'][76],d['commands'][83]
    assert ack[0]==91 and command<ack[1]
    if was_bad:
        assert d['tx'].count('Resend:91')==1 and d['tx'].count('Wrong checksum')==1
        assert d['retry']==[141628084,141900084,142001844]
        train=[v for end,_,v in d['reads'] if d['retry'][1]<end<=d['retry'][2]]
        expected=[v for end,_,v in d['reads'] if packet[1]<end<=d['packets'][80][2]]
        assert expected[18]==51
        expected[18]^=1
        assert len(train)==159 and train==[0]*64+expected
        assert (command,ack[1])==(141961136,141964404)
    else:
        assert (command,ack[1])==(141608998,141610336)
    assert len(d['commands'])==225 and sum(x[0]==91 for x in d['acks'])==1
    assert all(r[1] for r in d['retired'][:-1])


def n107(d,rows):
    w,=[r for r in rows if r['z'] and r['tx']]
    t=w['t']
    assert (t,w['depth'],w['fifo'],w['z'],w['controller'])==(159323318,40,0,1,False)
    assert (w['p'],w['h'],w['dir'],w['rx'],w['tx'],w['udrie'])==(2,1,-1,10,1,True)
    assert (w['delay'],w['disable'],w['held'],w['nextZ'])==(138,8178,0,33512)
    tx,=[r for r in d['txSelections'] if t<r[0]<t+w['disable']]
    assert tx==[t+14,0x1a74c,17] and [t+14,t+14,t+75] in d['rows']['26']
    # TX now sees an empty software ring. It disables UDRIE while the
    # last in-flight hardware bytes finish the acknowledgement.
    update,=[r for r in d['txevents'] if t<r[0]<t+w['disable']]
    assert update[0]==t+52 and update[2:7]==[0xc1,0x98,31,31,0xb8]
    assert d['acks'][87]==[102,t+654]
    assert d['packets'][92]==[107,t+1294,t+13454]
    packet=[(x-t,s-x) for x,s,_ in d['reads'] if t<x<=t+13454]
    assert [x for x,_ in packet]==[1934+i*640 for i in range(19)]
    assert max(n for x,n in packet)==103
    assert [(s-t,k) for s,k,up,_ in d['extruder'] if t<s<t+8178 and up]==[(3070,1),(5630,1)]


def controls(d,writes,windows,check):
    def reject(obj,key,value,fn):
        old=obj[key]
        assert old!=value
        obj[key]=value
        try:fn()
        except AssertionError:return
        finally:obj[key]=old
        raise AssertionError(('accepted',key,value))
    idx=next(i for i,row in enumerate(writes) if row[3]==7 and row[16]!=row[17])
    row=writes[idx]
    for key in (1,2,4,5,7,8,13,17,19,22):
        reject(row,key,row[key]^1,lambda:audit(d,writes))
    if d['focus']=='gap':
        service,=[r for r in d['rows']['21'] if r[1]==137852937]
        reject(service,0,service[0]-64,lambda:audit(d,writes))
        reject(service,0,service[0]+2,lambda:audit(d,writes))
    if check:
        w=next(r for r in windows if r['z'] and (r['tx'] or r['fifo']))
        for key in ('depth','rx','delay','nextZ'):
            reject(w,key,w[key]+1,lambda:check(d,windows))


def shifted(windows,train):
    # At selection q the sender may have changed, but all preceding CPU
    # instructions and the sampled E/Z state still belong to this execution.
    times=[w['t'] for w in windows]
    covered=0
    hits=[]
    for first,last,q,pc,depth,mask,target,applied,reads in train['trains']:
        j=right(times,q)-1
        active=j>=0 and q<times[j]+windows[j]['disable']
        assert mask==(7 if active else 5)
        if not active:continue
        covered+=last-first+1
        if target!=applied:
            w=windows[j]
            hits.append((first,last,q,depth,w['t'],w['z'],reads))
    return covered,hits


def run(folder,names):
    if names==PROFILES:
        from reloc_six import files,digest
        digest(files(folder))
        parts=sorted(folder.rglob('*.arms'),key=lambda f:f.name)
        assert len(parts)==6
        bundle=b''.join(f.name.encode()+b'\0'+sha256(f.read_bytes()).digest() for f in parts)
        assert sha256(bundle).hexdigest()=='a628a22337974fa55aefd0616864213a406d24849dadb1c28ee22f0ebe8a4a59'
    rows=[]
    for name in names:
        file,=folder.rglob(name+'.arms')
        raw=file.read_bytes()
        d=json.loads((file.parent/name).read_bytes())
        assert d['focus']==name
        writes=json.loads(raw)
        w=audit(d,writes)
        print(name,sha256(raw).hexdigest(),report(w),flush=True)
        check={'steady':n91,'fault':n91,'ack':n107}.get(name)
        if check:check(d,w)
        if name=='fault' and names==PROFILES:
            steady,=folder.rglob('steady')
            other=json.loads(steady.read_bytes())
            assert other['reads'][:1482]==d['reads'][:1482]
            assert other['commands'][:83]==d['commands'][:83]
        controls(d,writes,w,check)
        if name in ('pause','ack','gap'):
            print('active at first RX',shifted(w,json.loads(file.with_suffix('.trains').read_bytes())))
        rows.extend(w)
    print('total',report(rows))


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    run(Path(sys.argv[1]),sys.argv[2:] or PROFILES)
