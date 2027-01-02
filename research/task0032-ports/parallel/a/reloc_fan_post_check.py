"""X44 fan cases to shutdown. Inputs objdump, 3006 1442 3007 1443,
two validated sweep directories and two fresh continuation directories.
"""
from bisect import bisect_right
from hashlib import sha256
from itertools import pairwise
import json
from pathlib import Path
import struct
import sys

import reloc_fan_check as fan
import reloc_fan_post as post
import reloc_cover as cov
import reloc_endings as ends

base=fan.base
R=183302821


def owners(d):
    # N192 is being dispatched at R. Acks refer to the end of LF on
    # the return link. Never assume that LF precedes dispatch.
    assert d['commands'][184]==182902887 and len(d['commands'])==225
    marks=d['marks']
    entered=[s for s in marks if s['pc']==0x1f410]
    assert [s['n'] for s in entered]==list(range(193,233))
    assert [s['t'] for s in entered]==d['commands'][185:]
    assert all(not s['loss'] for s in marks)
    queued=40;lines=1;adds={};pops={};planned={};retired=[];feed=[]
    previous=R
    for t,pc,address,old,new,number,depth,n,top in d['changes']:
        assert previous<t and bisect_right(d['commands'],t)==number
        previous=t
        command=number+7
        if address==0x1697:
            assert old==queued
            if pc==0x151ba:
                assert new==queued+1 and lines and command not in planned
                planned[command]=t
            else:
                assert pc==0x31eaa and new==queued-1
                retired.append([t,new])
            queued=new
        elif address==0x16f4:
            assert old==lines
            if pc==0x2cc58:
                assert new==lines-1 and command not in pops
                pops[command]=t
            else:
                assert pc==0x2db14 and new==lines+1 and command+1 not in adds
                adds[command+1]=t
            lines=new
        else:
            assert address==0x128 and pc==0x2c846
            assert top&255==new
            feed.append((t,top))
        assert (lines,queued)==(n,depth) and 0<=queued<=40 and 0<=lines<=1
    assert lines==queued==0
    assert retired==[row[:2] for row in d['retired'] if row[0]>R]
    assert [n for t,n in retired if not n]==[0]
    assert list(adds)==list(range(193,233)) and list(pops)==list(range(192,233))
    assert list(planned)==[n for n in range(192,229) if n not in (194,211,221)]
    for n in range(193,233):
        start,end=d['packets'][n-15][1:]
        dispatch=d['commands'][n-8]
        assert pops[n-1]<adds[n]<dispatch<pops[n]
        assert start<end<adds[n]<d['acks'][n-15][1]
        if n in planned:assert dispatch<planned[n]<pops[n]
    m=next(s for s in marks if s['pc']==0x20c5c)
    z=next(s for s in marks if s['pc']==0x20910 and s['n']==229)
    assert m['n']==229 and m['motion']==40 and not z['motion']
    assert z['e'].startswith('00000000') and z['net']==842 and z['z']==[2560,2560,0,0,0]
    retire=retired[-1][0]
    assert m['t']<retire<d['extruder'][-1][0]<z['t']<d['commands'][-3]
    assert d['retired'][-1][5:8]==[843,-1,0]
    sample=[d['packets'][182][2],adds[197],d['commands'][189],d['acks'][182][1],planned[197]]
    assert sample[0]==d['start']+12160 and entered[4]['motion']==40
    return sample,feed,[retire,d['extruder'][-2][0]-retire,z['t']-retire,d['commands'][-3]-retire]


def timers(d,feed):
    masks=d['leaseMask'];stop=d['finish']['t']
    assert not d['timer5'] and d['epoch5']==10332090 and d['timer3']==10324339
    posts=[[s for s in d['marks'] if s['pc']==pc] for pc in (0x2c846,0x2c876,0x35440)]
    assert len(feed)==20
    limits=[184908800-5*256]
    margins=[]
    for (t,top),pre,wdr,back in zip(feed,*posts,strict=True):
        assert pre['t']+2==t<wdr['t']<back['t']
        assert top==((t-22)//256-d['epoch5']//256+12500)%65536
        margins.append(limits[-1]-t)
        limits.append(((t-22)//256+12496)*256)
    margins.append(limits[-1]-stop)
    assert min(margins)>0
    thermal=[]
    for bit,grants in [(2,d['grants']),(4,d['bedGrants'])]:
        assert len(grants)==62
        revoked=next(t for t,mask in masks if t>grants[-1][0] and not mask&bit)
        assert not any(mask&bit for t,mask in masks if t>=revoked)
        spans=[base.deadline(d['timer3'],a)-b[0] for a,b in pairwise(grants)]
        spans.append(base.deadline(d['timer3'],grants[-1])-revoked)
        assert min(spans)>0
        thermal.append(min(spans))
    return thermal+[min(margins)]


def wire(d):
    packets=list(base.window.frames.make('buffer')[1])
    packets[145]=fan.FAN
    packets.append(base.window.frames.encoded(struct.pack('<HHBi',0x483,232,140,0)))
    acks=d['acks']
    assert [n for n,t in acks]==[n for n,x,y in d['packets']]==list(range(15,233))
    assert 'Fanspeed:128' in d['tx'] and 'Resend' not in d['tx']
    wire=[]
    for i,((n,x,y),packet) in enumerate(zip(d['packets'],packets,strict=True)):
        if i:assert x>=d['packets'][i-1][-1] and acks[i][1]>acks[i-1][1]
        if i>=5:assert x>=acks[i-5][1]+640
        assert y==x+len(packet)*640 and y<acks[i][1]
        wire.extend([x+j*640,v] for j,v in enumerate(packet,1))
    assert d['received'][72:]==wire and len(wire)==3984
    assert d['received']==[[a,v] for a,b,v in d['reads']]
    for (a,b,_),(f,u,v) in zip(d['reads'],d['rows']['25'],strict=True):
        assert f==a and b==u+33 and v==u+82 and 0<=b-a<1280
    return max(b-a for a,b,c in d['reads'])


def motion(d):
    # Verify PA5 and PA3 before passing only the motor bits to the
    # original validator (which assumes PA5 stays off).
    pwm=d['pwm']
    assert len(pwm)>=9
    for j,(t,site,value) in enumerate(pwm):
        assert (site,value)==((0x2b816,0) if j%2 else (0x2b85c,32))
        assert any(u<t<e for f,u,a,e in d['rows']['22'])
    times=[t for t,site,v in pwm]
    assert times==sorted(set(times))
    for t,v,_ in d['controls']:
        assert not v&8 and (v&32)==32*(bisect_right(times,t)%2)
    job=dict(d,controls=[[t,v&~32,pc] for t,v,pc in d['controls']])
    origin=job['states'][4]['at']
    assert origin==120466718
    full=cov.cc.motion(job,origin,{0x2d454:0x36e7e,0x2d4f4:0x36f22},False)
    power=cov.cc.heaters(job,job['reads'][72:],origin)
    assert power['grants']==[62,62] and power['minToEquality']>0
    pulses=cov.pulses(job)
    cover=cov.cover(job)[1]
    end=ends.trace(job,origin)
    assert full['end']==[5054,194,2560,842] and full['extrusion']['endDifference']==0
    assert end['tails']==16 and end['corners']==64 and len(end['drains'])==1
    return [pulses[k] for k in ('pulses','spacing','setup','hold')]+[cover[k] for k in
            ('coveredAtBooking','waiting','maxDelay','minSlack')]


def match(d,prefix,trial):
    q,tail=trial
    assert q==d['cut'] and q['start']==d['start']
    assert tail['stop']==q['stop'] and not tail['reads']
    assert (d['ap'],d['bp'],d['fanbyte'])==(tail['ap'],tail['bp'],tail['fan'])
    aliases={'e_edges':'extruder','eBook':'book','acked':'acks','bedgrants':'bedGrants','sent':'packets'}
    for k in ('received','reads','commands','acked','sent','eBook','retired','e_edges','pulses',
              'grants','bedgrants','txevents','published','pwm','fan_writes'):
        rows=prefix[k][:-1] if k=='sent' else prefix[k]
        combined=rows+q.get(k,[])
        assert combined==d[aliases.get(k,k)][:len(combined)],k
    for k,events in prefix['rows'].items():
        both=events+q['rows'][k]
        assert d['rows'][k][:len(both)]==both
    final=d['finish']
    assert final['xyz']==[5054,194,2560] and final['net']==842 and final['n']==232
    assert final['z']==[2560,2560,0,0,0] and final['e'].startswith('00000000')
    assert all(not final[k] for k in ('loss','rx','tx','fifo','irq','lines','motion'))
    assert not d['adcLost'] and final['t']>d['acks'][-1][1]
    assert 'TargetExtr0:0' in d['tx'] and 'TargetBed:0' in d['tx']


def suffix(a,b):
    # The closest completed two-byte groups (end pair and interior pair).
    # Equal observations do not imply identity of every byte of SRAM.
    meet=183355050
    for k in ('reads','received','pulses','book','retired','extruder','controls','pwm',
              'txevents','changes','grants','bedGrants','commands','acks','packets',
              'marks','controllers','published'):
        i={'packets':1,'acks':1,'published':1}.get(k,0)
        def after(trace):
            return [r for r in trace[k] if
                    (r if k=='commands' else r['t'] if k=='marks' else r[i])>=meet]
        assert after(a)==after(b),k
    for k in a['rows']:
        rows=[[r for r in trace['rows'][k] if r[1]>=meet] for trace in (a,b)]
        if k=='17':
            assert rows[0][0]==[183354965,meet,183357510]
            assert rows[1][0]==[183354984,meet,183357510]
            assert rows[0][1:]==rows[1][1:]
        else:assert rows[0]==rows[1],k
    assert a['finish']==b['finish'] and a['tx']==b['tx']


def negatives(d):
    renewal=next(i for i,row in enumerate(d['changes']) if row[2]==0x128)
    cases=[(owners,('changes',0,1)),(owners,('marks',3,'n')),(owners,('retired',-1,6)),
           (wire,('reads',3444,1)),(wire,('packets',182,2)),(wire,('acks',182,1)),
           (motion,('pwm',0,2)),(motion,('controls',-1,1)),(motion,('book',-1,1)),
           (lambda a:timers(a,owners(a)[1]),('changes',renewal,8))]
    for fn,path in cases:
        row=d
        for key in path[:-1]:row=row[key]
        old=row[path[-1]]
        row[path[-1]]=0 if path==('acks',182,1) else old^(32 if path[0]=='controls' else 256 if path[-1]==8 else 1)
        try:fn(d)
        except AssertionError:pass
        else:raise AssertionError(path)
        row[path[-1]]=old
    print('mutations rejected',len(cases))


def run(dump,oa,on,fa,fn,pa,pn,sa,sn):
    assert sha256(Path(base.cap.__file__).read_bytes()).hexdigest()==fan.test.phase.C_PIN
    fan.test.stream.bind_pair((oa,on),(fa,fn))
    assert base.cc.verify_map(dump,oa,oa,sa)==base.cc.verify_map(dump,oa,on,sn)
    data=fan.checked_pair(pa,pn,'prefix.json')
    assert sha256(data).hexdigest()=='08283d0ba32d0c476421bb8e9b3c3136bdd667887ca96654c4303a0a2452022a'
    prefix=json.loads(data);assert fan.before(prefix)['t']==R
    h=sha256()
    for pos in fan.ORDER:h.update(fan.checked_pair(pa,pn,'position-%02d.jsonl'%pos))
    assert h.hexdigest()=='961a774bb8ec443317c66eb15d50941acf4e38a686d026bbf9ffac429f7b1a52'
    digest=sha256()
    for i,start in enumerate(post.STARTS):
        slots,phase=divmod(start-fan.B,640)
        trial=json.loads((pa/('position-%02d.jsonl'%-slots)).read_bytes().splitlines()[phase])
        raw=fan.checked_pair(sa,sn,str(start))
        digest.update(raw)
        d=json.loads(raw)
        assert d['start']==start
        match(d,prefix,trial)
        sample,feed,ret=owners(d)
        print('start',start,'sample',sample,'end',ret,'rx',wire(d),
              'timers',timers(d,feed),'motion',motion(d),'stop',d['finish']['t'])
        if i==0:
            negatives(d)
            first=d
        if i==1:
            suffix(first,d)
            del first
    assert digest.hexdigest()=='05b1d43a37b8153a2cce3f6978a685566c17c4790c3e340d4ab5bd30fbb66589'
    print('SHA256',digest.hexdigest(),'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
