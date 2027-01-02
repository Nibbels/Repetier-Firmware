"""X44 V1. N88 to M400, M114, M104 S0 and M140 S0.
objdump, four ZIPs, paired follow, active, during and active_end folders.
"""
from bisect import bisect_right
from hashlib import sha256
from unittest.mock import patch
from pathlib import Path
import json
import struct
import sys

import reloc_active_check as active
import reloc_active_power as power
import reloc_active_cost as cost
import reloc_fan_post_check as old
from reloc_active_end import STARTS,START,ORIGINAL,PINS,pack
from reloc_thermal_body import KEYS
from reloc_fan_seam import FAN

seam=active.seam
REPEATS=[35,62,88,115,141,168,194,221]


def overlap(d,raw):
    s=d['start']
    if s==ORIGINAL:
        assert sha256(raw).hexdigest()=='0125313c83e8408bf3922d137c3de36ae3f8f92d3671401504b461b8a5527741'
        q=json.loads(raw)
        assert q['start']==START and q['stop']==148457219
        for k,v in q.items():
            if k in d and isinstance(v,list):
                a=d[k]
                if k=='pulses':a=[r for r in a if r[0]>=143800000]
                assert a[:len(v)]==v,k
        for k,v in q['rows'].items():assert d['rows'][k][:len(v)]==v
        return
    assert sha256(raw).hexdigest()=={
        148070422:'8c012c1deefb228d6a5376d823bf6348941fd45afb505926b2f5d50fdd1de218',
        148114879:'cba2008c824c3753fdd8288a261fea1c2cad065303aecb3e3d4778e5dc637112'}[s]
    q=json.loads(raw)
    assert q['start']==s and q['stop']==q['points'][-1]
    assert [r for r in d['ports'] if r['pc'] in PINS][:7]==q['points']
    assert d['samples32'][:8]==q['samples']
    start,end=148040000,q['stop']['t']
    for k in KEYS:
        if k in ('sent','acked'):
            assert d['packets' if k=='sent' else 'acks'][74 if k=='sent' else 69]==q[k][0]
            assert len(q[k])==1
        else:
            field={'e_edges':'extruder','eBook':'book','temps':'temperatures',
                   'bedgrants':'bedGrants','txs':'txSelections'}.get(k,k)
            assert [v for v in d[field] if start<=(v if k=='commands' else v[int(k=='published')])<end]==q[k],k
    for k,v in q['rows'].items():
        assert [x for x in d['rows'][k] if start<=x[1]<end]==v,k
    assert d['feed'][0][0]==q['points'][4]['t']+2


def wire(d):
    packets=list(old.base.window.frames.make('buffer')[1])
    packets[0]=FAN
    packets.append(old.base.window.frames.encoded(struct.pack('<HHBi',0x483,232,140,0)))
    acks=d['acks']
    assert [n for n,t in acks]==[n for n,x,y in d['packets']]==list(range(15,233))
    assert d['packets'][43][1]==START and d['packets'][73][1]==d['start']
    assert acks[68]==[83,ORIGINAL-640]
    expected=[[t+640*i,v] for t,s in d['sender'] for i,v in enumerate(s.encode())]
    assert len(expected)==72
    for i,((n,x,y),packet) in enumerate(zip(d['packets'],packets,strict=True)):
        if i:assert x>=d['packets'][i-1][-1] and acks[i][1]>acks[i-1][1]
        if i>=5:assert x>=acks[i-5][1]+640
        assert y==x+len(packet)*640 and y<acks[i][1]
        expected.extend([x+j*640,v] for j,v in enumerate(packet,1))
    assert len(expected)==4056 and d['received']==expected==[[a,v] for a,b,v in d['reads']]
    for (a,b,_),(f,u,v) in zip(d['reads'],d['rows']['25'],strict=True):
        assert f==a and b==u+33 and v==u+82 and 0<=b-a<1280
    # Return bytes really leave at 640 clocks per byte. A completed
    # LF ends an acknowledgement. Pending TX may hold another byte.
    tx=bytearray()
    last=0
    seen=[]
    for t,pc,address,v,*_ in d['txevents']:
        if address!=0xc6:continue
        assert pc==0x3396a and t>=last-640
        last=max(t,last)+640
        tx.append(v)
        if v==10:
            key=tx.splitlines()[-1]
            if key.startswith(b'ok '):seen.append([int(key[3:]),last])
    assert seen==acks and d['tx'].encode().endswith(tx) and last<=d['finish']['t']
    assert all(s not in d['tx'] for s in ('Error:','Resend','Skip'))
    for s in ('Fanspeed:128','TargetExtr0:0','TargetBed:0','X:33.17 Y:1.27 Z:2.00 E:3.00'):
        assert d['tx'].count(s+'\r\n')==1
    return max(b-a for a,b,v in d['reads'])


def lines(d):
    heads=tails=72
    adds=[];pops=[]
    peak=0
    ts=[v[0] for v in d['depths']]
    assert ts==sorted(set(ts))
    previous=0
    for t,a,b,c,pc,q in d['storage']:
        assert previous<t
        previous=t
        j=bisect_right(ts,t)
        assert q==(d['depths'][j-1][1] if j else 0)
        if a==0x62e:
            assert pc==0x339fa and (b,c)==(heads%256,(heads+1)%256)
            assert t==d['rows']['25'][heads][1]+55
            heads+=1
        elif a==0x62f:
            assert pc==0x2ceda and (b,c)==(tails%256,(tails+1)%256)
            tails+=1
        else:
            assert a==0x16f4
            if pc==0x2db18:
                assert (b,c)==(0,1) and len(adds)==len(pops)
                adds.append([t,q,tails])
            else:
                assert pc==0x2cc5c and (b,c)==(1,0) and len(adds)==len(pops)+1
                pops.append(t)
        assert 0<=heads-tails<=255
        peak=max(peak,heads-tails)
    assert heads==tails==4056 and peak==95
    count=72
    for i,((n,x,y),(when,q,tail),pop) in enumerate(zip(d['packets'],adds,pops,strict=True)):
        count+=(y-x)//640
        assert count==tail and y<when<d['acks'][i][1]
        assert when<d['commands'][n-8]<pop
        if i:assert pops[i-1]<when
    return adds,pops


def queue(d):
    adds,pops=lines(d)
    put=[];depth=0
    done=[]
    for t,q,pc,n in d['depths']:
        assert bisect_right(d['commands'],t)+7==n and 0<=q<=40
        if pc==0x151be:
            assert q==depth+1 and d['commands'][n-8]<t<pops[n-15]
            put.append([n,t])
        else:
            assert pc==0x31eae and q==depth-1
            done.append([t,q])
        depth=q
    assert done==[v[:2] for v in d['retired']] and len(done)==len(put)==209
    assert [t for t,q in done if not q]==[146036206,done[-1][0]]
    assert done[-1][1]==0 and done[-1][0]>d['commands'][-4]
    # N16 and N59 each start with four warmup slots.
    want=[]
    for n in range(16,229):
        if n not in REPEATS+[58,109,160,211]:want.extend([n]*(5 if n in (16,59) else 1))
    assert [n for n,t in put]==want
    assert all(x<y for (n,x),(y,k) in zip(put,done,strict=True))
    for n in REPEATS:
        idx=want.index(n-1)
        a,b=d['retired'][idx-1:idx+1]
        assert put[idx][1]<adds[n-15][0]<pops[n-15]<a[0]
        assert a[2:4]==[5292,194] and b[2:4]==[5292,318] and a[4]==b[4]
        assert b[5]+b[6]-b[7]==a[5]+a[6]-a[7]+8
        ys=[r for r in d['pulses'] if a[0]<r[0]<b[0] and r[3]]
        assert len(ys)==124 and all(r[1:3]==[1,True] for r in ys)
        assert sum(a[0]<t<b[0] for t,*_ in d['book'])==8
    return [d['packets'][73][-1],*adds[73][:2],d['commands'][80],d['acks'][73][1],pops[73],done[76][0]]


def split_layers(d,corners):
    # This history has one early reversal. Compare every signed edge
    # with the settled balances on both sides of each Z-only movement.
    rows=d['retired']
    idx={v[0]:i for i,v in enumerate(rows)}
    assert corners[55]==rows[183] and rows[183][:8]==[204546093,25,5054,194,2253,737,0,0]
    starts=[0]+[rows[idx[r[0]]+1][0] for r in corners[3:-1:4]]
    ends=starts[1:]+[d['commands'][-3]]
    rises=[(t,k) for t,k,high,_ in d['extruder'] if high]
    assert rises[-1][0]<ends[-1]
    total=0
    counts=[]
    lag=[]
    for i,(start,r,end) in enumerate(zip(starts,corners[3::4],ends,strict=True),1):
        assert start<r[0]<end and r[6:8]==([0,0] if i==14 else [-1,0])
        pulses=[k for t,k in rises if start<=t<end]
        counts.append([pulses.count(1),pulses.count(-1)])
        total+=sum(pulses)
        assert total==sum(t<end for t,*_ in d['book'])
        if i<16:
            nxt=rows[idx[r[0]]+1]
            assert nxt[5:8]==[total,0,0]
        else:assert d['finalE']==total
        last=max(t for t,axis,_,high,*_ in d['pulses'] if high and axis<2 and t<r[0])
        (pulse,sign),=[(t,k) for t,k in rises if last<t<end]
        assert sign==-1 and (pulse<r[0])==(i==14)
        lag.append(pulse-r[0])
    assert lag[13]==-151
    adc,=[r for r in d['rows']['22'] if r[0]==204545536]
    active_e,=[r for r in d['rows']['21'] if r[0]==204545664]
    assert adc[1]<active_e[0]<adc[3]==active_e[1]-1
    assert active_e==[204545664,204545827,204546058]
    return counts,max(lag)


def motion(d):
    assert d['settings'][-1]==[120494285,62676,80]
    times=[]
    for j,(t,site,value) in enumerate(d['pwm']):
        assert (site,value)==((0x2b816,0) if j%2 else (0x2b85c,32))
        assert any(u<t<e for f,u,a,e in d['rows']['22'])
        times.append(t)
    assert times==sorted(set(times)) and len(times)==61
    for t,v,_ in d['controls']:
        assert not v&8 and (v&32)==32*(bisect_right(times,t)%2)
    job=dict(d,controls=[[t,v&~32,pc] for t,v,pc in d['controls']])
    origin=job['states'][4]['at']
    assert origin==120466718
    early=204546093 if d['start']==148114879 else None
    sections=old.cov.cc.window.sections
    with patch.object(sections,'layers',split_layers if early else sections.layers):
        full=old.cov.cc.motion(job,origin,{0x2d454:0x36e7e,0x2d4f4:0x36f22},False)
    pulses=old.cov.pulses(job)
    cover=old.cov.cover(job,early=early)[1]
    end=old.ends.trace(job,origin,early=early)
    assert full['end']==[5054,194,2560,842] and full['extrusion']['endDifference']==0
    assert end['tails']==17 and end['corners']==64 and len(end['drains'])==2
    timer=[r for r in d['rows']['17'] if r[0]>=origin]
    assert all(len(v)==3 for v in timer)
    t1=seam.sites.report(seam.sites.clocks(timer[0],timer[1:]))
    return ([pulses[k] for k in ('pulses','spacing','setup','hold','response')],
            [cover[k] for k in ('coveredAtBooking','waiting','maxDelay','minSlack')],t1)


def finish(d):
    points=d['ports']
    assert all(not x['loss'] for x in points)
    assert [v['t'] for v in points if v['pc']==0x1f410]==d['commands'][75:]
    m,=[s for s in points if s['pc']==0x20c5c]
    z,=[s for s in points if s['pc']==0x20910 and s['n']==229]
    assert m['n']==229 and m['motion']==40 and not z['motion']
    assert z['e'].startswith('00000000') and z['net']==842 and z['z']==[2560,2560,0,0,0]
    t=d['retired'][-1][0]
    assert d['retired'][-1][5:8]==[843,-1,0]
    assert m['t']<t<d['extruder'][-2][0]<d['extruder'][-1][0]<z['t']<d['commands'][-3]
    final=d['finish']
    assert final['xyz']==[5054,194,2560] and final['net']==842 and final['n']==232
    assert final['z']==z['z'] and final['e'].startswith('00000000')
    assert all(not final[k] for k in ('loss','rx','tx','fifo','irq','lines','motion'))
    assert final['t']>d['acks'][-1][1]
    return [t,d['extruder'][-2][0]-t,z['t']-t,d['commands'][-3]-t]


def repeat(d):
    # Effective stores rather than inferring a merge from a missing
    # increment. The capture records the PC just after the store.
    entries=d['repeat']
    assert len(entries)==22
    put=[v for v in d['depths'] if v[2]==0x151be]
    add=[v for v in entries if v[3:5]==[0,32]]
    again=[v for v in entries if v[3:5]==[32,96]]
    clears=[v for v in entries if v[3:5]==[96,0]]
    assert [v[5] for v in add]==REPEATS and len(again)==8 and len(clears)==6
    marks=[]
    for i,(setbit,done) in enumerate(zip(add,again,strict=True)):
        t,pc,slot,_,_,n,rd,wr,depth,ie,irq=setbit
        assert (pc,ie,irq)==(0x29948,0,0) and slot==(wr-1)%40 and depth>=3
        assert (rd+depth)%40==wr
        idx=next(j for j,v in enumerate(put) if v[3]==n-1)
        assert slot==(16+idx)%40
        assert d['commands'][n-8]<t<d['commands'][n-7]
        u,pc2,slot2,_,_,_,rd2,wr2,depth2,ie2,irq2=done
        assert (pc2,ie2,irq2)==(0x36a2e,1,17) and rd2==slot2==slot and (rd2+depth2)%40==wr2
        a,b=[r[0] for r in d['retired'][idx-1:idx+1]]
        assert t<a<u<b
        for seq,field,expected in [(d['pulses'],3,62),(d['book'],None,4)]:
            times=[r[0] for r in seq if a<r[0]<b and (field is None or r[field])]
            assert len(times)==2*expected and times[expected-1]<u<times[expected]
        if i<len(clears):
            w,pc3,slot3,_,_,_,_,wr3,_,_,irq3=clears[i]
            assert b<w and pc3==0x28ab2 and slot==slot3==wr3 and irq3==0
        if n in (62,88):marks.append([n,t,u,b])
    return marks


def waits(d):
    group=[v for v in d['waits'] if v['n']==229]
    assert len(group)>=6
    old=group[:-5]
    assert all(v['motion']==1 and v['pc']==0x114a8 and v['net']==843 and
               v['e'].startswith('00000100') for v in old)
    assert [v['pc'] for v in group[-5:]]==[0x114a8,0x1150e,0x18378,0x11512,0x20910]
    assert all(not v['motion'] and v['net']==842 and v['e'].startswith('00000000')
               and v['z']==[2560,2560,0,0,0] for v in group[-5:])
    cli,call,ready,back,out=[v['t'] for v in group[-5:]]
    t=d['retired'][-1][0]
    rise,fall=[r[0] for r in d['extruder'][-2:]]
    active_e,off=d['rows']['21'][-2:]
    assert old[-1]['t']<t<active_e[0]<=active_e[1]<rise<fall<active_e[2]<cli<call<ready<back<out
    assert back-cli==142 and out==next(v['t'] for v in d['ports'] if v['n']==229 and v['pc']==0x20910)
    if d['start']==148070422:
        assert out<off[0] and group[-1]['timsk0']==7
    else:assert off[-1]<cli and group[-1]['timsk0']==5
    assert off[-1]<d['commands'][-3] and off[2]-off[1]==145
    return [cli-t,back-t,out-t,off[-1]-out]


def negatives(d):
    def rejected(test,rows,index,key,delta):
        original=rows[index][key]
        rows[index][key]=original^delta
        try:
            test(d)
        except ValueError as exc:
            assert test==motion and exc.args[0]=='Unexplained E balance at corner' and exc.args[1]==56
        except AssertionError:
            pass
        else:raise AssertionError(('mutation accepted',test,index,key))
        finally:rows[index][key]=original
    tests=[(wire,'reads',1500,1,1),(wire,'acks',73,1,1),(wire,'packets',73,1,1),
           (lines,'storage',-1,4,1),(queue,'retired',76,6,1),(queue,'depths',-1,1,1),
           (power.leases,'leaseMask',-2,1,2),(power.leases,'offers',-2,3,1),
           (power.leases,'bedGrants',-1,1,128),(power.consumption,'feed',-1,2,1),
           (power.consumption,'samples32',2,9,1),(motion,'pwm',1,2,32),
           (motion,'controls',-1,1,32),(finish,'retired',-1,5,1),
           (waits,'waits',0,'net',1),(cost.audit,'reads',1500,1,1),
           (repeat,'repeat',0,4,32),(repeat,'repeat',1,2,1)]
    if d['start']==148114879:
        tests.extend([(motion,'retired',183,6,1),(motion,'retired',183,5,1)])
    for fn,k,i,key,delta in tests:rejected(fn,d[k],i,key,delta)
    return len(tests)


def run(dump,oa,on,fa,fn,la,ln,pa,pn,ha,hn,sa,sn):
    seam.stream.bind_pair((oa,on),(fa,fn))
    placed=active.chk.verify_map(dump,oa,oa,sa)
    for app,long,short,late,full in ((oa,la,pa,ha,sa),(on,ln,pn,hn,sn)):
        assert active.chk.verify_map(dump,oa,app,full)==placed
        for name in ('map.json','loader.hex'):
            for before in (long,short,late):seam.checked_pair(before,full,name)
        img,*_=active.chk.cap.load(dump,oa,app)
        active.pins(img)
        for pc,op in [(0x29946,'st'),(0x36a2c,'std'),(0x28ab0,'std'),(0x114a8,'cli'),
                      (0x1150e,'call'),(0x11512,'mov'),(0x18378,'ldi')]:
            assert img.code[pc][1]==op,hex(pc)
    trials=[seam.checked_pair(pa,pn,'position-19.jsonl').splitlines(keepends=True)[406],
            seam.checked_pair(ha,hn,'heater.jsonl').splitlines(keepends=True)[319],
            seam.checked_pair(la,ln,str(START))]
    digest=sha256()
    earlier=sha256()
    controls=0
    for s,trial in zip(STARTS,trials,strict=True):
        raw=seam.checked_pair(sa,sn,str(s))
        digest.update(raw)
        d=json.loads(raw)
        assert d['start']==s and d['focus']==str(START)
        earlier.update(pack({k:v for k,v in d.items() if k not in ('repeat','waits')}).encode())
        overlap(d,trial)
        print(s,'wire',wire(d),'N88',queue(d),'repeat',repeat(d))
        print('M400',finish(d),'wait',waits(d),'stop',d['finish']['t'])
        print('motion',motion(d),'leases',power.leases(d),'adc',power.consumption(d))
        groups=cost.audit(d)
        print('RX',cost.report(groups),'N88 onward',cost.suffix(groups,s))
        controls+=negatives(d)
    assert earlier.hexdigest()=='4ce2385469e11aac1183a4efdcaf6a77546ec10fbe3783bd9f617d68f39a4a69'
    assert digest.hexdigest()=='6c008605d59b6c7ebadd99314064fd05cb59b6720eb7a302fd97da586d044b68'
    assert controls==56
    print('SHA256',digest.hexdigest(),'negative controls',controls,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=14:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
