"""X44 N197 with N160 M106 S128. Arguments as reloc_x_adc_check without
steady/steady.t5. Use --prefix only for an incomplete paired run.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
import reloc_x_adc_check as test
from reloc_fan import FAN,LATE
from reloc_fan_body import B,ORDER

base=test.base
pc=test.pc


def before(d):
    packets=list(base.window.frames.make('buffer')[1])
    packets[145]=FAN
    assert bytes.fromhex(d['packet160'])==FAN==bytes.fromhex('8304a0006a80000000133a')
    sent=d['sent'];acks=d['acked']
    assert [n for n,_,_ in sent]==list(range(15,198))
    assert [n for n,_ in acks]==list(range(15,193))
    assert acks[-1]==[192,182906880] and sent[-1]==[197,LATE,LATE+12160]
    wire=[]
    for i,(n,x,y) in enumerate(sent):
        assert y-x==640*len(packets[i])
        if i:assert x>=sent[i-1][2]
        if i>=5:assert x>=acks[i-5][1]+640
        if n<197:wire.extend([x+j*640,v] for j,v in enumerate(packets[i],1))
        if n<=192:assert y<acks[i][1]
    assert len(wire)==3354 and d['received'][72:]==wire
    assert d['received']==[[a,v] for a,t,v in d['reads']]
    for (a,b,_),(f,u,v) in zip(d['reads'],d['rows']['25'],strict=True):
        assert f==a and b==u+33 and v==u+82 and 0<=b-a<=828
    assert len(d['commands'])==185 and len(d['pwm'])==9
    assert d['fan_writes'][-1]==[169597622,62676,80]
    assert d['commands'][152]<169597622<d['commands'][153]
    assert [v for _,_,v in d['fan_writes']]==[0,0,0,80]
    assert (d['demand'],d['kick'],d['divisor'])==(80,0,3)
    prev=169597622
    for j,(t,site,value) in enumerate(d['pwm']):
        assert (site,value)==((0x2b816,0) if j%2 else (0x2b85c,32))
        assert prev<t<d['cut'] and any(u<t<v for f,u,a,v in d['rows']['22'])
        prev=t
    assert d['epoch3']==10324339 and d['epoch5']==10332090 and d['grant5']==184908800
    assert d['grants'][-1]==[181700630,26578] and d['bedgrants'][-1]==[181708127,26608]
    a=d['port']
    assert d['cut']==a['t']==183302821 and a['pc']==0x3516a
    assert a['xyz']==[5125,194,1792] and a['z']==[1792,1792,0,0,0]
    assert (a['motion'],a['lines'],a['net'],a['adc'])==(40,1,537,1319)
    assert a['e'].startswith('00000600') and a['n']==192
    assert bytes.fromhex(a['rx'])==b''.join(packets[178:182])
    assert not a['fifo'] and not a['irq'] and not a['loss'] and not a['tx']
    assert d['rows']['22'][-1][0]+4096==a['b']
    assert d['rows']['23'][-1][0]+16384==a['o']
    tick=d['rows']['22'][391*108-1]
    assert tick[0]==183291392 and tick[-1]<a['t']
    pc.schedule(d,d['wrap'])
    return a


def checked_pair(pa,pn,name):
    a=pa/name;n=pn/name
    assert not a.samefile(n)
    data=a.read_bytes()
    assert data==n.read_bytes(),name
    return data


def run(tree,dump,oa,on,fa,fn,pa,pn,prefix=False):
    assert sha256(Path(base.cap.__file__).read_bytes()).hexdigest()==test.phase.C_PIN
    test.stream.bind_pair((oa,on),(fa,fn))
    assert base.cc.verify_map(dump,oa,oa,pa)==base.cc.verify_map(dump,oa,on,pn)
    early=checked_pair(pa,pn,'prefix.json')
    assert sha256(early).hexdigest()=='08283d0ba32d0c476421bb8e9b3c3136bdd667887ca96654c4303a0a2452022a'
    d=json.loads(early);anchor=before(d);fan=d['demand']
    for path in [('sent',145,2),('pwm',1,1),('fan_writes',3,2),('kick',),('reads',350,2),('grant5',)]:
        obj=d
        for k in path[:-1]:obj=obj[k]
        obj[path[-1]]+=1
        try:before(d)
        except AssertionError:pass
        else:raise AssertionError(path)
        obj[path[-1]]-=1
    print('prefix mutations rejected',6)
    limits=[base.deadline(d['epoch3'],d[k][-1]) for k in ('grants','bedgrants')]+[d['grant5']-5*256]
    print('cut and guarded limits',anchor['t'],limits)
    checked=pc.prices(tree,fa,fn,fan=fan)
    def join(pair):
        q,tail=pair
        assert tail['fan']==[80]
        whole,result=test.join(q,tail,anchor,limits,checked,fan=fan,late=LATE)
        assert checked(tuple(tail['bp']))==525
        assert [r-s for f,s,r in whole['rows']['21']]==[231,145]
        return whole,result
    control=checked_pair(pa,pn,'control.json')
    assert sha256(control).hexdigest()=='50c8985396d04a353a74a8c106ba924399f24bf4133aeaf189f73bc589ae1bef'
    pair=json.loads(control)
    assert pair[0]['start']==LATE
    print('control',join(pair)[1])
    stats={};h=sha256()
    for pos in ORDER:
        name='position-%02d.jsonl'%pos
        if prefix and not all((p/name).exists() for p in (pa,pn)):continue
        raw=checked_pair(pa,pn,name)
        h.update(raw)
        assert raw.endswith(b'\n')
        rows=raw.splitlines()
        assert len(rows)==640
        batch=[]
        for i,line in enumerate(rows):
            q,tail=json.loads(line)
            start=B-640*pos+i
            assert q['start']==start and start not in stats
            assert B<=start+pos*640<B+640
            whole,v=join((q,tail))
            assert v['inside']+v['last']==v['both']
            if start==183328959:
                assert whole['rows']['25'][17:]==[[183340479,183341401,183341483],
                                                  [183341119,183341656,183341738]]
                assert [v[k] for k in ('age','group','bound','peak')]==[955,1259,1273,345]
            if start==183330879:
                assert whole['rows']['25'][14:17]==[[183340479,183341400,183341482],
                                                     [183341119,183341655,183341737],
                                                     [183341759,183341794,183341876]]
                assert v['insideMax']==1258 and v['insideBound']==1272
            if not stats:
                test.controls(whole,anchor,limits,fan=fan)
                test.path_controls(whole,tail,checked,fan=fan)
            stats[start]=v
            batch.append(v)
        print('byte',pos,'pairs',sum(v['both'] for v in batch),
              'max age/group/bound',*[max(v[k] for v in batch) for k in ('age','group','bound')])
    print('prefix',prefix,'starts',len(stats),'SHA256',h.hexdigest())
    if not prefix:
        assert sorted(stats)==list(range(B-12160,B))
        assert h.hexdigest()=='961a774bb8ec443317c66eb15d50941acf4e38a686d026bbf9ffac429f7b1a52'
        def by(func,keys):
            return [func(v[k] for v in stats.values()) for k in keys.split()]
        assert by(sum,'count bounded both wide UDR2 ties open cut')==[231040,225475,5565,1411,4033,25,0,0]
        assert by(sum,'inside last adcRX eRX pulseRX pubEarly readLater')==[5250,315,11023,4336,2806,3566,0]
        assert by(max,'age reti group bound peak insideMax insideBound')==[955,1004,1259,1273,345,1258,1272]
        assert by(max,'B O Aage T1 T1end pubLag')==[383,927,640,521,5222,744]
        assert by(min,'margin1 margin2 margin5 pubLag')==[1575218,1549943,1547436,412]
        assert by(max,'lateT1 tail delay end')==[0,0,57263,57263]
        assert by(max,'book pulses A fg WDRbytes')==by(min,'book pulses A fg WDRbytes')==[1,1,2,6698,19]
    assert stats
    for k in next(iter(stats.values())):
        values=[(v[k],s) for s,v in stats.items()]
        high=max(val for val,_ in values)
        print(k,'min',min(values)[0],'max',high,'first',min(i for v,i in values if v==high),
              'sum',sum(v for v,i in values),'nonzero',sum(v>0 for v,i in values))
    print('releaseProof=False')


if __name__=='__main__':
    args=sys.argv[1:];prefix='--prefix' in args
    if prefix:args.remove('--prefix')
    if not __debug__ or len(args)!=8:raise SystemExit(__doc__)
    run(*map(Path,args),prefix=prefix)
