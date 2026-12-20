"""Replay a private XY/E burst on the RF2000 linked warm fixture.

Needs the unmodified private input. Neither the file nor the generated frames
are included. Only the declared absolute endpoints, rate and E residue are
carried in. Prepared X travel, idle heaters, homing and timing are synthetic.
"""
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from collections import Counter
from hashlib import sha256
import struct
import json
import sys
import re
import g1_stream_linked as stream
import g1_manifest as gm
from planner_foreground import initialize_planner, fput
from usart_tx import replay_store_orders

SAMPLE='c01ce83a51090674146ebf474d54bdb9867490f546144a82e45d7a74fdcebeb3'
SOURCE='67dfd05ec956c7ec7939debe17346897646fde0e'
DIGEST='7ed778c405b22d910d14942b8dd51c26f961fa066162a5cfdee9d37c0e33de52'
WINDOW={'v2':(40591,40601,40623,22),'v1':(304240,304373,304391,19)}
f32=stream.f32


def advance(e,previous,carry):
    request=f32(f32(e-previous)*280)
    amount=int(stream.round_away(request))
    residue=f32(f32(request-amount)+carry)
    if residue>=.5:amount,residue=amount+1,f32(residue-1)
    if residue<-.5:amount,residue=amount-1,f32(residue+1)
    assert -.5<=residue<.5
    return request,amount,residue


def point(row):
    ok=re.fullmatch(r'G1 X(\d+\.\d+) Y(\d+\.\d+) E(\d+\.\d+)(?: F3600)?',row)
    assert ok
    return tuple(f32(float(v)) for v in ok.groups())


def steps(x):
    return int(stream.round_away(f32(f32(152.38)*x)))


def setup(c,mod,**kw):
    assert kw==dict(prefix_x_steps=432,prefix_e_steps=0,append_e_steps=4)
    x,y,e=before
    pos=[steps(x)-432,steps(y),1000]
    kw.update(initial_xyz=pos,prefix_e_steps=e*280)
    init=initialize_planner(c,mod,**kw)
    assert init['stepsPerMm'][:2]==[f32(152.38)]*2 and init['stepsPerMm'][3]==280
    for i,v in enumerate(pos[:2]):
        for offset in (0,8):
            c.symput('Printer::xyMotion',v,4,offset+4*i)
        fput(c,'Printer::moveTarget',before[i],i)
        init['moveTargetFloats'][i]=before[i]
    assert init['extrusionPlannerFloats']==[e,0.,0.]
    init['extrusionPlannerFloats'][2]=residue
    fput(c,'Printer::extrusionPlanner',residue,2)
    fput(c,'Printer::feedrate',f32(3600*100*f32(.00016666666)))
    return init


def make(initial,case):
    prev=before
    carry=residue
    xyz=initial['prefixEndpointXYZ']
    target=initial['moveTargetFloats'][:]
    rows,expected=[],[]
    for i,coords in enumerate(points,1):
        x,y,e=coords
        new=[steps(x),steps(y),xyz[2]]
        request,ne,carry=advance(e,prev[2],carry)
        delta=[a-b for a,b in zip(new,xyz)]+[ne]
        axis=max((3,2,0,1),key=lambda j:abs(delta[j]))
        length=abs(delta[axis])
        denominator=length
        if axis<2 and request<=1 and not delta[1-axis] and coords[1-axis]==prev[1-axis]:
            raw=f32(abs(f32(coords[axis]-prev[axis]))*f32(152.38))
            diff=abs(f32(raw-length))
            if raw>=1 and diff<1 and diff<=f32(.125*raw) and diff>f32(f32(.01)*raw):
                denominator=raw
        gain=int(f32(f32(request/denominator)*f32(20.*f32(65.536)))) if length and any(delta[:3]) and request>0 else 0
        target[0],target[1],target[3]=coords
        expected.append(dict(line=i,deltaSigned=delta,endpointXYZ=new,primaryAxis=axis,
             primarySteps=length,leadGain=gain,requestedESteps=request,
             ePlannerHex=struct.pack('<fff',e,0.,carry).hex(),
             moveTargetHex=struct.pack('<11f4B',*target,0,0,0,0).hex(),maximumRateUpper=31250))
        rows.append(dict(line=i,fields=dict(x=x,y=y,e=e)))
        xyz,prev=new,coords
    return gm.G1Manifest(rows),expected


def v1(line,fields):
    payload=struct.pack('<HHBfff',0xdd,line,1,fields['x'],fields['y'],fields['e'])
    a=b=0
    for v in payload:
        a=(a+v)%255
        b=(b+a)%255
    return payload+bytes([a,b])


class V1FrameSet(gm.G1Manifest):
    def __init__(self,result):
        entries=tuple(gm.G1Entry(e.line,e.fields,v1(e.line,e.fields)) for e in result.entries)
        object.__setattr__(self,'entries',entries)
        object.__setattr__(self,'lines',result.lines)
        object.__setattr__(self,'frames',tuple(e.frame for e in entries))


class V1Commands(gm.ManifestCommandForeground):
    def command(self,ptr):
        with patch.object(gm,'BASE_PARAMS',0x85):
            return super().command(ptr)

    def report(self,tx_report):
        row=super().report(tx_report)
        row['mode']='binary-v1'
        return row


def manifest(init,case):
    result,expected=make(init,case)
    if kind=='v1':
        # Keep the V2 manifest's checked binary32 fields and independent
        # line-index observer. Only the incoming frames and decoded mask differ.
        result=V1FrameSet(result)
    return result,expected


def held():
    # Keep the canonical zero-debt trial. This additional negative witness
    # accepts only the one known counterstep at this exact external pause.
    import inspect
    assert sha256(Path(stream.__file__).read_bytes()).hexdigest()=='23bf38173b083dcddce0db5470788582c81e22403b122750e86a5b9bb26c243a'
    src=inspect.getsource(stream.trial)
    end='    assert issued==nominal_e+extra_e==physical_e and not c.symget(OUTPUT,2,signed=True)'
    fields='finalPending=0,finalLead=0'
    assert src.count(end)==src.count(fields)==1
    opposite="""
    assert issued==nominal_e==goal and extra_e==lead==0 and physical_e==goal+1
    assert pending==c.symget(OUTPUT,2,signed=True)==-1
    assert c.symget(OUTPUT,1,13,signed=True)==1
    assert not c.mem[0x6e]&2 and clock.due is None
    assert e_publications[-1]['kind']=='lead' and e_publications[-1]['delta']==-1
    assert e_pulses[-1]['cycle']<e_publications[-1]['cycle']<now
"""
    g=dict(vars(stream),goal=(5 if more and kind=='v2' else 4))
    exec(compile(src.replace(end,opposite).replace(fields,'finalPending=pending,finalLead=lead'),'<sample>', 'exec'),g)
    return g['trial']


class Paused(stream.CreditHost):
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw,tail_release=(last-first+1,370*16000))


def replay(tx):
    name='sample-xy'
    stream.CASES[name]=dict(count=len(points),eQuantum=1,prefixSlots=144,start=85*16000,
        finishMs=750 if more else 350,scopeMs=790 if more else 390,thermalPasses=7 if more else 3)
    with patch.multiple(stream,initialize_planner=setup,make_manifest=manifest,CreditHost=Paused if more else stream.CreditHost):
        run=held()
        r=run(mod,image,irq,transport,name,tx)
    c,h,p,e=[r[k] for k in ('actualCommands','hostCredit','actualPlanner','extrusion')]
    size=width*len(points)
    assert r['actualRx']['udrReads']==r['actualRx']['softwareRingConsumedBytes']==size
    assert len(c['executions'])==len(h['commands'])==len(h['acknowledgements'])==len(points)
    assert h['minimumFrameStartPeriodCycles']==800*width and h['limit']==127
    assert e['finalLead']==p['countEvents'][-1]['count']==0 and e['finalPending']==-1
    assert e['signedPhysicalSteps']+e['finalPending']==e['nominalSteps']==p['nominalESteps']
    assert p['signedPhysicalXYZ']==p['signedNominalXYZ']
    all_edges=p['physicalXYZEdges']
    edges=[v for v in all_edges if v['value'] and v['generation']>0]
    assert len(edges)>1
    # Reconcile both the charged first window and the optional real
    # successor. Queue warmups have no XYZ step generation of their own.
    count=last-first+1
    assert len(points)==count+more
    assert c['mode']=='binary-'+kind and h['peakReservedBytes']==(127//width)*width
    assert c['lines']==list(range(1,len(points)+1))
    assert r['inputFrameSha256']=={
        ('v1',0):'0fc5395aef9c6cb78d73e5213f451438a813b38f24a241948d73a54876b237a3',
        ('v1',1):'75f905da25250ffc069922023bbd79b70360edbcae4f04db1988bf4e14400da1',
        ('v2',0):'45b1a6c0a1d1d0d3342841606c6d86e0e5ede50f57264011ef5a6a761829f9b5',
        ('v2',1):'3de4cb795db5624a03db76860117648599b6053c37324fd6cb8dbad9c62ae5e4',
    }[kind,more]
    commands,acks=h['commands'],h['acknowledgements']
    for i,cmd in enumerate(commands):
        assert cmd['line']==acks[i]['line']==i+1 and cmd['bytes']==width
        assert cmd['lastFrameComplete']==cmd['wireStart']+640*width-24
        assert cmd['lastFrameComplete']<acks[i]['receivedAt']
        if i>=127//width:assert cmd['wireStart']>acks[i-127//width]['receivedAt']
    start=commands[0]['wireStart']
    assert start==85*16000
    prefix=[x for x in edges if x['generation']<=count]
    assert all(v['axis'] in ('X','Y') for v in edges)
    assert Counter(v['axis'] for v in prefix)==({'X':88,'Y':104} if kind=='v1' else {'X':142,'Y':115})
    assert p['signedPhysicalXYZ']==[432+steps(points[-1][0])-steps(before[0]),
                                    steps(points[-1][1])-steps(before[1]),0]
    assert e['maximumObservedPending']==2
    assert e['nominalSteps']==round(points[-1][2]*280)-round(before[2]*280)
    assert all(x['sign']==1 for x in e['pulses'])
    split=370*16000
    assert prefix[-1]['cycle']<split
    early=[x for x in e['publications'] if x['cycle']<split]
    assert early[-1]['kind']=='lead' and early[-1]['delta']==-1
    assert sum(x['delta'] for x in early)==4 and sum(x['cycle']<split for x in e['pulses'])==5
    later=[(x['kind'],x['delta']) for x in e['publications'] if x['cycle']>=split]
    if more:
        assert commands[-1]['wireStart']==split
        successor=[x for x in edges if x['generation']>count]
        assert successor and successor[0]['cycle']>split
        if kind=='v1':
            assert not later and e['pulses'][-1]['cycle']<split
        else:
            assert later==[('base',1),('lead',1),('lead',-1)]
            a,b,d=[x['cycle'] for x in e['publications'][-3:]]
            assert e['pulses'][-2]['cycle']<split<a<b<e['pulses'][-1]['cycle']<d
            print('RESUME_BASE',a,'advance',b,'pulse',e['pulses'][-1]['cycle'],'held',d)
    gaps=[b['wireStart']-a['wireStart'] for a,b in zip(commands[:count-1],commands[1:count])]
    assert min(gaps)>=width*800
    assert (commands[count-1]['lastFrameComplete']-start,acks[count-1]['receivedAt']-start,
            r['commandExecutionCosts'][count-1]['end']-start,sum(x>width*800 for x in gaps))==(
            (766313,1070464,1100246,11) if kind=='v1' else (1061737,1254784,1279992,16))
    print('WINDOW',kind,'first',count,'RX',commands[count-1]['lastFrameComplete']-start,
          'ACK',acks[count-1]['receivedAt']-start,'dispatch',r['commandExecutionCosts'][count-1]['end']-start,
          'credit delays',sum(x>width*800 for x in gaps),'held from',early[-1]['cycle'])
    print('SAMPLE',json.dumps(dict(kind=kind,first=first,last=last,count=len(points),size=size,
        width=width,sha=r['inputFrameSha256'],peak=h['peakReservedBytes'],
        rx=h['commands'][-1]['lastFrameComplete']-start,ack=h['acknowledgements'][-1]['receivedAt']-start,
        offered=size*800,dispatch=r['commandExecutionCosts'][-1]['end']-start,
        x=sum(v['axis']=='X' for v in edges),y=sum(v['axis']=='Y' for v in edges),
        more=more,pending=e['finalPending'],physical=e['signedPhysicalSteps'],net=p['signedPhysicalXYZ'],netE=e['nominalSteps'],peakE=e['maximumObservedPending'],
        firstEdge=edges[0]['cycle']-start,lastEdge=edges[-1]['cycle']-start,releaseProof=False)),flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:raise SystemExit('evidence/ archive.zip sample.gcode v1+0|v1+1|v2+0|v2+1')
    evidence,archive,sample,kind=sys.argv[1:]
    kind,more=kind.split('+')
    more=int(more)
    assert more in (0,1)
    raw=Path(sample).read_bytes()
    assert sha256(raw).hexdigest()==SAMPLE
    lines=raw.decode('latin1').splitlines()
    reset,first,last,width=WINDOW[kind]
    assert lines[reset-1]=='G92 E0.0000' and lines[reset].endswith(' F3600')
    prior, residue=0.,0.
    for row in lines[reset:first-1]:
        before=point(row)
        _,_,residue=advance(before[2],prior,residue)
        prior=before[2]
    points=list(map(point,lines[first-1:last+more]))
    assert all(' F' not in row for row in lines[first-1:last+more])
    assert sha256(Path(archive).read_bytes()).hexdigest()==DIGEST
    board='RF2000'
    with ZipFile(archive) as z:
        for path in ('summary.json','task0032/irq-cpu.json','task0032/linked-transport.json',
                     board+'/symbols.txt',board+'/disassembly.txt'):
            assert (Path(evidence)/path).read_bytes()==z.read(path)
    mod,image,summary,irq,transport,_=stream.load_inputs(Path(evidence),Path(archive),board)
    assert summary['sha']==SOURCE
    observer=V1Commands if kind=='v1' else gm.ManifestCommandForeground
    from warmup_observer import observe_warmups
    with patch.object(stream,'ManifestCommandForeground',observer),observe_warmups():
        replay_store_orders(replay)
