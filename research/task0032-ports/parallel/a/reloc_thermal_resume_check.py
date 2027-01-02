"""Reconcile seven thermal windows to the first two successors and next heater pass.
Arguments: objdump, 3006 1442 3007 1443 ZIPs, thermal A N, resume A N.
"""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
import json
import sys
import reloc_thermal_check as heat
from reloc_thermal_resume import STARTS
from reloc_seam_tail_check import chk,decode,seam

def repeat_source(archive):
    with ZipFile(archive) as z:
        def body(name):
            return z.read('RF2000-X44/build/sketch/'+name+'.cpp').decode()
        assert '(!ordinaryHost || !queue.storeRepeat()) && !queue.publish(true)' in body('Motion')
        queue=body('MoveQueue').split('bool MoveQueue::storeRepeat() {',1)[1].split('bool MoveQueue::sameGrid',1)[0]
        assert queue.count('count_<3')==2 and 'memcmp(a.delta,b.delta' in queue
        assert 'a.flags=FLAG_REPEAT;' in queue
        exe=body('StepExecutor').split('uint32_t StepExecutor::finishQueuedSegment',1)[1]
        for op in ('==FLAG_REPEAT','move.flags |= FLAG_REPEAT_DONE;',
                   'move.stepsRemaining=move.delta[move.primaryAxis];','initializeQueuedPath(move);'):
            exe=exe.split(op,1)[1]

def ledger(d,placed):
    frames=chk.log.transport.profile()
    assert frames[15]==seam.plan.FIRST
    frames[15]=seam.plan.FAN
    data=chk.log.bind(d,placed)
    with patch.object(chk.log.transport,'profile',lambda:frames):
        depth,pubs,tx,rx,at,marks=chk.log.ledger(data)
    win=chk.send_window(data,rx,tx,marks)
    order=d['start']==146472320
    assert win['prefetched']==order and win['statusBytes']==(0 if order else 84)
    assert len(win['after59'])==(84 if order else 0)
    assert seam.plan.plan(data,pubs,marks)['decision']=='warmup'
    end=d['samples'][-1]
    assert end['event']=='end' and end['t']==d['stop'] and not end['irq'] and not end['loss']
    assert end['motion']==depth(end['t']) and d['releaseProof'] is False
    chk.state.match(dict(d,samples=d['samples'][:-1]),placed,chk.linked.reloc_bound.cc.bookings,depth,tx,at)
    numbered=[n for t,n in sorted((t,n) for n,slots in pubs.items() for t,q in slots)]
    assert numbered[45:52]==[59]*5+[60,61]
    assert all(len(pubs[i])==1 for i in [60,61,63]) and 62 not in pubs
    assert pubs[61][0][0]<d['commands'][62-8]<pubs[63][0][0]
    assert all(v[3]>=3 for v in d['guards'] if v[1]==62)
    assert [v[1] for v in d['guards'] if v[1]==62]==[62]*5
    assert [v[1] for v in pubs[59][:4]]==[1,2,3,4]
    assert pubs[59][3][0]<d['retired'][45][0]
    assert d['commands'][62-8]<d['commands'][63-8]<d['retired'][49][0]
    assert 'Resend' not in d['tx'] and 'Error:' not in d['tx']
    for (x,y,c),(f,u,v) in zip(rx['reads'],rx['irq'],strict=True):
        assert f==x<=u and y==u+33 and v==u+82 and y-x<1280
    return max(y-x for x,y,v in rx['reads']),pubs[59][-1][0]

def match(d,pre,s,io):
    stamps,marks=io
    assert len(stamps)==16 and stamps[:8]==s['samples']
    assert d['start']==pre['start']==s['start'] and d['stop']>pre['stop']
    assert len(pre['retired'])==50 and pre['retired'][-1][0]==pre['stop']
    for k,v in pre.items():
        if isinstance(v,list):assert d[k][:len(v)]==v,k
    for vector,calls in pre['rows'].items():
        assert len(d['rows'][vector])>=len(calls)
        for old,new in zip(calls,d['rows'][vector]):assert new[:len(old)]==old
    assert d['tx'].startswith(pre['tx'])
    assert [r['pc'] for r in marks]==heat.PINS[-3:]*2
    for p,w in zip(s['points'][4:],marks[:3],strict=True):
        assert dict(w,event='tap')==p
    for x,y in zip(s['points'][:3],[r for r in d['samples'] if r['event'] in
                  ('regulator','heater') and r['t']>=s['points'][0]['t']][:3],strict=True):
        assert dict(y,event='tap')==x

def motion(d,first):
    rows=d['retired']
    assert len(rows)==52 and rows[44][1]==0 and all(r[1]>0 for r in rows[45:])
    assert rows[44][0]<d['start']<first<rows[46][0]
    assert (first>rows[45][0])==(d['start']==146449093)
    assert rows[45][1]==(3 if first>rows[45][0] else 4)
    assert all(r[2:8]==[5134,194,717,163,0,0] for r in rows[45:49])
    assert all(r[8:]==[717,717,0,0,0] for r in rows[44:52])
    out=[]
    for j,(axis,steps,base,quantity,xyz) in enumerate([
          (0,79,4,167,[5213,194,717]),(0,79,5,172,[5292,194,717]),(1,124,8,180,[5292,318,717])],49):
        a,b=rows[j-1],rows[j]
        pulses=[(t,k,r) for t,k,r,rise,*_ in d['pulses'] if a[0]<t<b[0] and rise]
        assert len(pulses)==steps and all(k==axis and pos for t,k,pos in pulses)
        assert b[2:5]==xyz and b[5]+b[6]-b[7]==quantity
        book=[t for t,*_ in d['book'] if a[0]<t<b[0]]
        assert len(book)==base
        if j==51:
            assert book[3]<pulses[61][0]<book[4]<pulses[62][0]
            assert b[1:8]==[24,5292,318,717,188,0,8]
        edges=[k for t,k,hi,n in d['extruder'] if hi and a[0]<t<b[0]]
        assert a[5]+sum(edges)==b[5]
        out.append((b[0],b[1],b[5:8],book[0],pulses[0][0]))
    return out

def timeline(d,pre,io,clock):
    stamps,marks=io
    assert len(marks)==6
    end=d['stop']
    r=d['rows']
    assert all(len(v)==3 for group in ('17','21','23','25','26') for v in r[group])
    j=len(pre['rows']['17'])-1
    assert r['17'][j][1]<pre['stop']<r['17'][j][-1]
    timer=seam.sites.report(seam.sites.clocks(r['17'][j-1],r['17'][j:]))
    seam.age.batches(dict(d,adcLost=0))
    assert all(v[-1]-v[0]<2816 for v in r['22'][len(pre['rows']['22']):])
    assert len(d['controllers'])==len(pre['controllers'])+1
    R=d['controllers'][-1][0]
    assert pre['stop']<R<marks[3]['t']<marks[4]['t']<marks[5]['t']<=end
    limits=[clock[2]-5*256-end]
    age=[]
    counts=[]
    for ch,k in enumerate(('grants','bedGrants')):
        a,b,c,e=stamps[8+ch*4:12+ch*4]
        assert len(d[k])==len(pre[k])+1
        g=d[k][-1]
        h=d['temperatures'][-2+ch][0]
        assert R<a[0]<b[0]<h<c[0]<e[0]<g[0]<marks[3]['t']
        assert [x[1] for x in (a,b,c,e)]==[0x1db26,0x1dbb4,0x2bd14,0x2bd3a]
        assert all(x[2]==ch and x[3]==a[3] for x in (a,b,c,e))
        old=[v for v in d['published'] if v[2]==ch and v[1]<a[0]][-1]
        counts.append(old[0])
        assert old[0]>33248 and old[3]==a[8]==b[9]
        assert a[4:7]==[255,0,3]
        assert b[4:]==[ch,a[7],31,a[7],a[8],a[8],a[7]]
        assert c[4:6]==e[4:6]==[ch,a[7]] and c[9]==e[9]==a[7]
        changed=any(t>old[1] and t<h and k2==ch for n,t,k2,w in d['published'])
        assert (c[6],e[6])==((15,7) if changed else (31,5))
        assert (c[10]-a[7])%65536<=6250
        age.append((c[10]-a[7])%65536)
        limits.append(min(seam.age.deadline(clock[0][1],pre[k][-1])-g[0],
                          seam.age.deadline(clock[0][1],g)-end))
    assert min(limits)>0
    w=marks[3]['t']
    assert not any(R<=v[0]<w for v in d['reads'])
    assert any(R<=t<w and high for t,k,high,n in d['extruder'])
    selected=[v[0] for v in d['published'] if R<=v[1]<w]
    middle=d['start'] not in (146400000,146472320)
    assert selected==([33632] if middle else [])
    assert counts==[33536 if middle else 33632,33568] and stamps[10][6]==(15 if middle else 31)
    assert min(limits)>=1198097 and timer[0]==204 and timer[4]>=2609 and timer[5]>=17
    return [R,counts,age,limits,timer]

def controls(d,pre,s,io,clock,first):
    for seq,index,f in [
          (d['retired'][51],3,lambda:motion(d,first)),
          (d['retired'][50],6,lambda:motion(d,first)),
          (d['retired'][45],1,lambda:motion(d,first)),
          (io[0][1],5,lambda:match(d,pre,s,io)),
          (io[1][1],'t',lambda:match(d,pre,s,io)),
          (io[0][11],6,lambda:timeline(d,pre,io,clock)),
          (io[0][13],9,lambda:timeline(d,pre,io,clock)),
          (d['published'][-1],3,lambda:timeline(d,pre,io,clock))]:
        old=seq[index]
        try:
            seq[index]+=1
            try:f()
            except AssertionError:continue
            raise RuntimeError('invalid continuation accepted',index)
        finally:seq[index]=old
    print('negative controls rejected',8)

def run(dump,oa,on,fa,fn,la,ln,pa,pn):
    seam.stream.bind_pair((oa,on),(fa,fn))
    for ar in (oa,fa):repeat_source(ar)
    placed=chk.verify_map(dump,oa,oa,pa)
    assert chk.verify_map(dump,oa,on,pn)==placed
    for long,short in ((pa,la),(pn,ln)):
        for f in ('map.json','loader.hex'):
            seam.checked_pair(short,long,f)
    i=json.loads(seam.checked_pair(la,ln,'initial.json'))
    starts={}
    h=sha256()
    for name in ('grid.jsonl','dense.jsonl'):
        for line in seam.checked_pair(la,ln,name).splitlines():
            d=json.loads(line)
            if d['start'] in STARTS:starts[d['start']]=d
    for start in STARTS:
        files=[]
        for ext in ('.prefix','.prefix.clock','.prefix.pwm','','.details','.pwm'):
            raw=seam.checked_pair(pa,pn,str(start)+ext)
            h.update(raw)
            files.append(json.loads(raw))
        pre,clock,pwm,d,io,fan=files
        print('start',start,flush=True)
        s=starts[start]
        heat.verify(i,s,chk.log.transport.profile())
        heat.overlap(i,s,pre,clock,pwm)
        seam.clocks(pre,clock,pwm)
        assert fan==pwm
        assert all(not x['port']&40 for x in d['samples'] if x['t']>=pre['stop'])
        match(d,pre,s,io)
        peak,first=ledger(d,placed)
        m=motion(d,first)
        t=timeline(d,pre,io,clock)
        if start==146449280:controls(d,pre,s,io,clock,first)
        print('result',peak,first,m,t,'stop',d['stop'],len(d['retired']),flush=True)
    assert h.hexdigest()=='f750ac83afdff23f37f56c4ab264515d461418103c70ff4f1332dfbc839a85a0'
    print(h.hexdigest(),'releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=10:raise SystemExit(__doc__)
    run(*[Path(x).resolve() for x in sys.argv[1:]])
