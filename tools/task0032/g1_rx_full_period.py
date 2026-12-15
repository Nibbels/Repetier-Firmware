#!/usr/bin/env python3
"""RF2000 RX-255. Exercise the first full 39 x 391 PWM coincidence.

Input: a checked, already bound fixed-ADC 255-byte meter with B=64,
its original archive and unpacked evidence including both IRQ ledgers.
Only a temporary meter copy is edited. Work must be outside the meter.
Each invocation uses one fresh output directory and one Advance setting.
The raw trace is retained there. Use --verify-only to check it again.

At 16 MHz, the 15,249th PWM compare is due at 62,459,968 cycles, including
the 64-cycle initial phase. Three X-only travel profiles occupy the warm
lead-in. Four real idle newlines avoid a separate wait reply. Six V2 G1s
start at 3.400 s and 10,000 open-loop comment bytes start at 3.520 s.
The pressure impulse is delayed by 26 conversions to follow the longer
travel prefix. Heater, watchdog, UART, RX, raw X/E, LCD, ADC and DMS
observers stay enabled. Exactly one Processing keepalive is expected
between ACK 1 and ACK 2. A keepalive releases no command credit.
This is a finite diagnostic on a linked image.
"""
import argparse
from bisect import bisect_left
import gc
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import ModuleType
import zipfile
import zlib

MS=16_000
COINCIDENCE=39*391
DUE=4096*COINCIDENCE+64


def edit(path,changes):
    text=path.read_text()
    for before,after in changes:
        assert text.count(before)==1,(path,before)
        text=text.replace(before,after)
    compile(text,str(path),'exec')
    path.write_text(text)
def setup(s):
    edit(s/'g1_combined_sweep.py',[
        ('start=65536+args.offset','start=3400*16000+args.offset'),('finish=940','finish=4340')])
    edit(s/'g1_combined.py',[('prefixSlots=48','prefixSlots=2312'),('=122*16000','=3520*16000')])
    edit(s/'mesh_host_credit.py',[
      ('        self._fill(0)', '''        # Real idle RX, one line ending every 800ms to keep "wait" out of ACKs.
        for n in range(4):
            t=(n+1)*800*16000
            rx.frames.append(dict(id=n,start=t,complete=t+616,value=10,status=0))
            rx.events.extend(((t,'start',n),(t+616,'complete',n)))
        self._fill(0)'''),
      ('+len(tail)==len(self.rx.frames)','+len(tail)+4==len(self.rx.frames)')])
    # Delay the same 3 high pressure samples by 26 conversions, so the
    # force brake acts on G1 motion, not the fixed-velocity warm prefix.
    edit(s/'g1_flow_stops.py', [('2<=len(self.sensor.conversions)<=4','28<=len(self.sensor.conversions)<=30')])
    edit(s/'g1_combined_sweep.py', [("'mesh_host_credit.py','mesh_powered.py'",
        "'mesh_host_credit.py','mesh_powered.py','g1_flow_stops.py'")])
    edit(s/'g1_stream_linked.py',[
      ('all_bytes=wire+','all_bytes=bytes([10])*4+wire+'),
    ])
    assert 'and not any(per.get(flag)' in (s/'g1_stream_linked.py').read_text()
    setup_busy(s)

def setup_busy(s):
    # The first Processing visit >2 s emits one keepalive. It is not
    # an ACK and must leave the entire host credit unchanged.
    edit(s/'g1_combined_sweep.py', [
        ("'mesh_powered.py','g1_flow_stops.py'", "'mesh_powered.py','g1_flow_stops.py','command_foreground.py'")])
    edit(s/'command_foreground.py', [
        ('        self.count=self.head=self.pending=0', r'''        self.busyText=b'busy: processing\r\n'
        self.busy=[]
        self.count=self.head=self.pending=0'''),
        ('            assert count and self.pending', '''            if not self.pending:
                i=len(self.busy)
                raw=bytes(c.mem[self.tx+((self.head+j)&63)] for j in range(count))
                if not i:
                    print("TX outside ACK",now,raw,len(self.published),[self.fg.calls[a['function']]['name'] for a in self.fg.active],flush=True)
                assert count==1 and raw==self.busyText[i:i+1] and len(self.published)==1,(now,i,raw)
                assert c.symget('UsbSerial::txPublished_',2)==6+i
                self.busy.append(dict(cycle=now,value=raw[0]))
                self.head=value
                return
            assert count and self.pending'''),
        ('for p in self.published)+count','for p in self.published)+count+len(self.busy)'),
        ('        assert tx_report[\'wireBytes\']==list(acknowledgements(self.lines))', '''        assert tx_report['wireBytes']==list(acknowledgements((1,))+self.busyText+acknowledgements(self.lines[1:]))
        assert bytes(v['value'] for v in self.busy)==self.busyText
        assert self.retired[0]['cycle']<self.busy[0]['cycle']<self.busy[-1]['cycle']<self.published[1]['cycle']
        for rec,wire in zip(self.busy,tx_report['completedFrames'][6:]):
            assert rec['cycle']<wire['accepted']'''),
        ('            cursor+=count','            cursor+=count+(len(self.busy) if published["line"]==1 else 0)'),
        ('            admissions=self.admitted,','            keepAlive=self.busy,admissions=self.admitted,')])
    edit(s/'mesh_host_credit.py', [
        ('            assert self.ack_line<len(self.ack_frames)', r'''            busy=b'busy: processing\r\n'
            if 6<=self.tx_index<6+len(busy):
                assert self.ack_line==1 and self.ack_byte==0
                assert byte['value']==busy[self.tx_index-6]
                self.tx_index+=1
                continue
            assert self.ack_line<len(self.ack_frames)''')])


def configure(s):
    # Reuse the independent consumer with explicit warm-start expectations.
    # Absolute times continue across multiple 16-bit Timer3/5 wraps. Compare
    # every observed counter to its expected low word before unwrapping it.
    file=s/'g1_combined_check.py'
    module=ModuleType('long_duration_check')
    module.__file__=str(file)
    text=file.read_text()
    pairs=[
        ("'mesh_host_credit.py','mesh_powered.py'","'mesh_host_credit.py','mesh_powered.py','g1_flow_stops.py','command_foreground.py'"),
        ("        assert stamp>command['lastFrameComplete']", r"""        assert stamp>command['lastFrameComplete']
        if i==1:
            busy=b'busy: processing\r\n'
            sent=tx[k:k+len(busy)]
            assert bytes(v['value'] for v in sent)==busy
            keep=r['actualCommands']['keepAlive']
            assert bytes(v['value'] for v in keep)==busy
            assert all(p['cycle']<q['accepted']<=q['start']<q['complete'] for p,q in zip(keep,sent))
            assert r['actualCommands']['retirements'][0]['cycle']<keep[0]['cycle']
            assert keep[-1]['cycle']<r['actualCommands']['ackPublications'][1]['cycle']
            k+=len(busy)"""),
        # The physical travel prefix can overlap the comment stream.
        # Require X/Y-independent physical X throughout and real X/E in
        # the last three 100-ms windows, plus the local collision below.
        ('    assert min(x)>0 and min(e)>0', """    all_x=counts([v['cycle'] for v in r['actualPlanner']['physicalXYZEdges']
                  if v['axis']=='X' and v['value']])
    assert len(x)==len(e)==5 and min(all_x)>0 and min(x[2:])>0 and min(e[2:])>0"""),
        ('65536+offset','3400*MS+offset'),
        ('122*MS','3520*MS'),
        ('==(48,2000,2000)','==(2312,2000,2000)'),
        ('==n+len(tail)','==4+n+len(tail)'),
        ('wire[:n]','wire[4:4+n]'),
        ('    j=0\n    tx=','    j=4\n    tx='),
        ('and j==n','and j==4+n'),
        ('enumerate(wire[n:])','enumerate(wire[4+n:])'),
        ("    assert h['limit']==127", """    assert [(b['start'],b['value']) for b in wire[:4]]==[((i+1)*800*MS,10) for i in range(4)]
    assert h['limit']==127"""),
        ("feed['counter']==feed['cycle']//256","feed['counter']==(feed['cycle']//256)&65535"),
        ("limit=feed['counter']+left","limit=feed['cycle']//256+left"),
        ("timing(r,net['binary']+net['comments'])","timing(r,4+net['binary']+net['comments'])"),
        ("len(consumed)>=108","len(consumed)>=112"),
        ("if i<108:", """if i<4:
            assert v['start']==(i+1)*800*MS and v['value']==10
        elif i<112:"""),
        ("+(i//18)*14400+(i%18)*640","+((i-4)//18)*14400+((i-4)%18)*640"),
        ("j=i-108","j=i-112"),
        ('offered=len(wire)-108,consumed=len(consumed)-108','offered=len(wire)-112,consumed=len(consumed)-112'),
        ('wire[:108]','wire[4:112]'),
        ("==p['timer5']==end//256","==p['timer5']==(end//256)&65535"),
        ("assert p['deadline3']-p['timer3']>4 and p['timer5']>=p['deadline5']", """leaseLeft=(p['deadline3']-p['timer3'])&65535
    assert 4<leaseLeft<=12500"""),
        ("deadline=p['deadline5']*256","deadline=(end//256-((p['timer5']-p['deadline5'])&65535))*256"),
        ("heaterLeft=p['deadline3']-p['timer3']","heaterLeft=leaseLeft")]
    for before,after in pairs:
        assert before in text,before
        text=text.replace(before,after)
    exec(compile(text,str(file), 'exec'),module.__dict__)
    return module

def check_sensor(r):
    sensor=r['xeBranches']['sensor']
    assert sensor['initialState']['readyCycle']==80*MS and sensor['initialState']['nextConversionCycles']==100*MS
    conversions=sensor['conversions']
    assert sensor['completions']==[v for v in conversions if v['readyCycle']<=r['elapsedCycles']]
    assert len(conversions)>=31 and conversions[28]['acceptedCycle']>3400*MS
    assert conversions[28]['readyCycle']<DUE and conversions[30]['readyCycle']<r['elapsedCycles']
    for i,c in enumerate(conversions,1):
        assert c['id']==i and c['raw']==(3000 if 29<=i<=31 else 0)
        assert c['readyCycle']-c['acceptedCycle']==(80 if i==1 else 100)*MS
    twi=r['actualPeripherals']['actualTwi']
    assert sensor==twi['sensor'] and not twi['injectedFault']
    assert twi['phase']=='idle' and not twi['pending'] and not twi['statusPending']
    reads=triggers=last=0
    for i,op in enumerate(twi['transactions'],1):
        assert op['id']==i and last<op['startWrite']<op['stopWrite']<op['stopComplete']<=r['elapsedCycles']
        last=op['stopComplete']
        if op['addressByte']==0x92:
            triggers+=1
            assert op['transmitted']==[dict(value=0x9c,cycle=conversions[triggers]['acceptedCycle'])]
            assert not op['received'] and reads==2*triggers
            continue
        assert op['addressByte']==0x93 and not op['transmitted']
        result=conversions[reads//2]
        assert result['readyCycle']<op['startWrite'] and result['id']==triggers+1
        data=op['received']
        assert len(data)==3 and [d['index'] for d in data]==[0,1,2]
        assert all(d['resultId']==result['id'] and not d['busyConversionId'] and
                   d['byteComplete']-d['byteStart']==1440 for d in data)
        assert [d['value'] for d in data]==[result['raw']>>8,result['raw']&255,0x1c]
        reads+=1
    assert triggers+1==len(conversions) and reads in (2*triggers,2*triggers+1,2*triggers+2)
    return dict(conversions=len(conversions),results=len(sensor['completions']),dmsReads=reads,
        firstHighSample=conversions[28]['readyCycle'],thirdHighSample=conversions[30]['readyCycle'])

def count(t,a,b):return bisect_left(t,b)-bisect_left(t,a)
def timing(r,checked):
    per=r['actualPeripherals']
    f=r['actualForeground']
    assert per['initialState']['timer0Ocr']==[0,64]
    assert not r['actualRx']['dorEvents']
    assert r['elapsedCycles']>4*65536*256
    assert all(v['value']==512 for v in per['adc']['completions'])
    assert checked['motion']['x']==3072 and checked['motion']['e']['net']==384 and not checked['motion']['stops']
    assert all(v['remaining']==2312 and v['deltaSigned']==[2312,0,0,0] for v in r['actualPlanner']['activations'][:3])
    assert checked['transport']['binary']==108 and checked['transport']['comments']==10000
    assert checked['heater']['passes']==43
    assert per['watchdogResetInstructions'][38]['cycle']>DUE
    assert DUE==4160+4096*(COINCIDENCE-1) and COINCIDENCE%39==COINCIDENCE%391==0
    pwm=per['actualPwmServices']
    assert [v['due'] for v in pwm]==list(range(4160,r['elapsedCycles']+1,4096))
    hit=pwm[COINCIDENCE-1]
    assert hit['due']==DUE and hit['end']<pwm[COINCIDENCE]['due']
    calls=f['completedCalls']
    heat=calls['Extruder::manageTemperatures()'][38]
    assert hit['end']<heat['start']<heat['end']<pwm[COINCIDENCE+390]['due']
    feature=next(v for v in calls['loopFeatures()'] if v['start']>=hit['end'])
    assert feature['start']<pwm[COINCIDENCE+195]['due']
    X=[v['cycle'] for v in r['actualPlanner']['physicalXYZEdges'] if v['generation']>0 and v['axis']=='X' and v['value']]
    E=[v['cycle'] for v in r['extrusion']['pulses']]
    rx=r['actualRx']['byteReads']
    wire=[v['complete'] for v in rx]
    arrivals=[v['readComplete'] for v in rx]
    served=[v['cycle'] for v in f['rxCommittedReads']]
    assert len(wire)==len(served)==10112
    assert all(b-a>=640 for a,b in zip(wire,wire[1:]))
    assert all(v['id']==i and not v['status'] and v['complete']<=v['readAccess']<v['readComplete']<=served[i] for i,v in enumerate(rx))
    gap,index=min((b-a,i) for i,(a,b) in enumerate(zip(arrivals,wire[2:])))
    assert gap==checked['service']['slack']>0
    peak=max((i+1-bisect_left(served,t),t) for i,t in enumerate(arrivals))
    assert peak[0]==checked['transport']['udrToCommitBacklog']<=255
    assert checked['motion']['first']<DUE<checked['motion']['last']
    extent=5*MS
    local={k:[count(vals,DUE-extent,DUE),count(vals,DUE,DUE+extent)] for k,vals in [('X',X),('E',E),('rx',wire)]}
    assert min(local['X'])>0 and sum(local['E'])>0 and local['rx']==[100,100]
    visits=calls['GCodeInput::readFromSerial()']
    sizes=[count(served,c['start'],c['end']) for c in visits]
    assert sum(sizes)==len(served) and max(sizes)<=127
    # Report the first critical service gaps relative to the shared compare.
    previous = bisect_left(served, heat['start']) - 1
    assert 0 < previous < len(served)-1
    next_free=served[previous+1]
    backlog=bisect_left(arrivals,next_free)-previous-1
    assert next_free>heat['end'] and 0 < backlog <= 255
    return dict(irqDue=DUE,irqStart=hit['start'],irqReturn=hit['end'],
        thermalStart=heat['start'],thermalEnd=heat['end'],featuresStart=feature['start'],
        heatGap=next_free-served[previous],beforeFree=backlog,
        keepAliveFirst=r['actualCommands']['keepAlive'][0]['cycle'],
        keepAliveLast=r['actualCommands']['keepAlive'][-1]['cycle'],
        each5msBeforeAfter=local,slack=gap,slackWireId=index,peak=peak[0],lastPeakCycle=peak[1],
        visitMax=max(sizes),elapsed=r['elapsedCycles'],lcdBytes=len(per['actualPanelLcd']['bytes']),
        wraps=r['elapsedCycles']//(256*65536),pwm=len(pwm),adcSamples=per['adcSamplesConsumed'],
        **check_sensor(r))

def run(args,s):
    sys.path.insert(0,str(s))
    mod=configure(s)
    archive=args.archive
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==mod.DIGEST
    meta=json.loads(zipfile.ZipFile(archive).read('summary.json'))
    assert meta['sha']==mod.SHA and not meta['failures']
    job=('RF2000','sweep',args.advance,75,4340,args.offset)
    path=args.work/'capture.z'
    if not args.verify_only:
        assert not path.exists()
        subprocess.run([sys.executable,'-B',s/'g1_combined_sweep.py','--archive',archive,
           '--evidence',args.evidence,'--advance',args.advance,'--feed','75',
           '--offset',str(args.offset),'--out',path],check=True)
    checked=mod.verify(path,job,meta['targets']['RF2000']['elf_sha256'])
    print(json.dumps(checked),flush=True)
    gc.collect()
    doc=json.loads(zlib.decompress(path.read_bytes()))
    assert doc['work']['transportStart']==3520*MS
    row,=doc['rows']
    assert row['status']==checked['status']
    out=dict(checked=checked,sha=mod.SHA,elf=doc['elf'],archiveSha256=mod.DIGEST,releaseProof=False)
    if row['status']=='completed':
        out['full']=timing(row,checked)
        tests=[]
        def changed(label,run,record,key,value):
            assert mod.reject(run,record,key,value)==1
            tests.append(label)
        periods=row['actualPeripherals']['actualPwmServices']
        wd=row['actualPeripherals']['watchdogResetInstructions']
        changed("missing-before-wire",lambda:mod.transport(row,mod.geometry('sweep'),args.offset),
                row['actualRx']['byteReads'][0],'value',0)
        changed("busy-byte",lambda:mod.transport(row,mod.geometry('sweep'),args.offset),
                row['actualTx']['completedFrames'][6],'value',0)
        changed("timer5-counter",lambda:mod.heating(row,43),wd[38],'counter',wd[38]['counter']^1)
        changed("collision",lambda:timing(row,checked),periods[COINCIDENCE-1],'due',DUE-4096)
        changed("DMS-high",lambda:check_sensor(row),row['xeBranches']['sensor']['conversions'][28],'raw',0)
        out['full']['rejectedExtra']=tests
        print(json.dumps(out['full']),flush=True)
    if row['status']=='rx-loss':
        p=row['loss']
        wire=p['reads']
        gap,idx=min((b['complete']-a['readComplete'],i) for i,(a,b) in enumerate(zip(wire,wire[2:])))
        assert gap>0 and all(b['complete']-a['complete']>=640 for a,b in zip(wire,wire[1:]))
        out['prefix']=dict(slack=gap,slackWireId=idx,beyondDue=p['cycle']>DUE,feeds=len(p['watchdog']),heaterGrants=len(p['grants']))
        print(json.dumps(out['prefix']),flush=True)
    path.with_suffix('.json').write_text(json.dumps(out,indent=2)+'\n')

    return row['status']=='completed'


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg=argparse.ArgumentParser(description=__doc__)
    for key in ('meter','archive','evidence','work'):
        arg.add_argument('--'+key,type=Path,required=True)
    arg.add_argument('--advance',choices=('on','off'),required=True)
    arg.add_argument('--offset',type=int,choices=(0,640,4096,16000),default=0)
    arg.add_argument('--verify-only',action='store_true')
    args=arg.parse_args()
    assert not args.work.resolve().is_relative_to(args.meter.resolve())
    assert not args.work.resolve().is_relative_to(args.evidence.resolve())
    args.work.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=args.work) as temp:
        dest=Path(temp)/'meter'
        shutil.copytree(args.meter,dest,ignore=shutil.ignore_patterns('.git','__pycache__'))
        s=dest/'tools/task0032'
        setup(s)
        if not run(args,s):
            raise SystemExit('Incomplete execution. See the saved prefix.')


if __name__=='__main__':
    main()
