"""Compare a single fixed RF2000 V2 phase, then exercise a linked M400.

This is a counterexample test. The original positive late-frontier and
the two earlier negative cases stay unchanged. These 49 frames are
identical across all modes, including the last fixed completion. Earlier
commands are credit-paced, so their times depend on the linked image.
The ACK-before-STEP assertion is specific to the measured RF2000 case.


The G1 manifest still owns only the 49 motion commands. Check the M400
wire, admission, linked dispatch, and timer output separately. No RAM
patches, simulated drain request, reset of time, or forced STEP edges.
"""
import json
import os
from zipfile import ZipFile
import sys
import struct
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import g1_stream_linked as stream
from command_foreground import CommandForeground, GCODE_SLOT_BYTES, acknowledgements
import late_frontier as lf
import held_reverse as hr
from late_frontier import TailFade, OFFSET, CreditHost, replay_store_orders
from warmup_observer import observe_warmups, WarmQueue
from nested_e_linked import OUTPUT

KEY=('RF2000',48,6684453)
EXPECTED={KEY:(114,4,119)}
FRAMES='5943e69f00a07ccebaee1de7d5509a99fc127ce8793134d7a530c2fda26b3bf3'
BASE='6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880'
START=8000000
MASK=0x1083
DRAIN='ExtrusionOutput::drain()'


def m400():
    p=struct.pack('<HHHH',MASK,0,50,400)
    a=b=0
    for v in p:
        a=(a+v)%255
        b=(b+a)%255
    return p+bytes([a,b])


def manifest(*args,**kw):
    moves, expected=stream_manifest(*args,**kw)
    assert len(moves.frames)==49 and all(len(f)==18 for f in moves.frames)
    # First let the common scheduler derive its 18*800 period from G1.
    # Parser expects all 50 before the first CPU instruction. The host
    # queues the ten-byte M400 only after all 49 G1 ACKs were received.
    return SimpleNamespace(moves=moves,frames=moves.frames,entries=moves.entries+(m400(),)),expected


stream_manifest=stream.make_manifest


class DrainPeripherals(stream.WarmPeripherals):
    """Route only the linked locked M400 timer arm to the existing timer."""
    drain=False

    def write(self,addr,value,now,pc=None):
        if not (self.foreground_active and self.drain and addr in (0x35,0x47,0x6e)):
            return super().write(addr,value,now,pc)
        assert not self.c.flag(7) and self.current is None and now>START
        assert self.c.mem[0x6e]==5 and self.c.symget(OUTPUT,2,signed=True)==-1
        assert self.c.symget(OUTPUT,1,14)==1
        assert addr==0x47 or value=={0x35:2,0x6e:7}[addr]
        fn,=(a for name,a in self.c.img.symbols.items()
             if name.startswith('ExtrusionOutput::startTimer('))
        assert {0x64:0x35,0xbe:0x47,0xc2:0x35,0xc6:0x6e}[pc-fn]==addr
        # The shared adapter accepts COMPA MMIO only in motion contexts.
        # Select that owner for this one locked write, keeping t0, CPU,
        # ADC, pending flags, OCR tie policy and modeled time unchanged.
        self.foreground_active=False
        try:
            return super().write(addr,value,now,pc)
        finally:
            self.foreground_active=True


class Commands(stream.ManifestCommandForeground):
    in_m400=False

    def __init__(self,fg,plan,expected):
        super().__init__(fg,plan.moves,expected)
        self.lines+=(50,)
        self.input_frames+= (m400(),)
        plan.frames=self.input_frames
        stream.register_calls(fg,(DRAIN,))
        self.drain,=[pc for pc,r in fg.calls.items() if DRAIN in r['name']]
        self.observed=[]

    def command(self,ptr):
        c=self.c
        assert ptr in (self.queue,self.queue+GCODE_SLOT_BYTES)
        if c.get(ptr+4,2)!=50:
            return super().command(ptr)
        assert tuple(c.get(ptr+i,2) for i in (0,2,4,6))==(MASK,0,50,400)
        return dict(address=hex(ptr),origin='host-fifo',fifoSlot=(ptr-self.queue)//GCODE_SLOT_BYTES,
                    params=MASK,params2=0,line=50,m=400)

    def state(self):
        c=self.c
        return (c.symget(OUTPUT,2,signed=True),c.symget(OUTPUT,2,2,signed=True),
            c.symget(OUTPUT,1,13,signed=True),c.symget(OUTPUT,1,14))

    def enter(self,row):
        if self.kinds.get(row['function'])=='execute' and len(self.executed)==49:
            self.in_m400=True
            assert self.state()==(-1,0,1,0) and self.clock.due is None
            assert self.fg.planner.can_finish() and not self.c.mem[0x6e]&2
        if not self.in_m400:
            return super().enter(row)
        CommandForeground.enter(self,row)
        if row['function']==self.drain:
            row['drainBefore']=self.state()
            self.fg.peripherals.drain=True

    def returned(self,row):
        if not self.in_m400:
            return super().returned(row)
        if row['function']==self.drain:
            self.fg.peripherals.drain=False
            self.observed.append(dict(start=row['start'],end=row['end'],before=row['drainBefore'],
                after=self.state(),result=self.c.r[24]))
        if row.get('command',{}).get('kind')!='execute':
            return CommandForeground.returned(self,row)
        frames,sp=row.pop('_commandContext')
        assert self.c.return_stack==frames and self.c.sp==sp
        d=row['command']
        assert d['decoded']['m']==400 and self.modal()==d['modal']==self.initial_modal
        assert self.state()==(0,0,-1,0)
        d['callerRestored']=True
        self.executed.append(dict(start=row['start'],end=row['end'],**d))
        self.in_m400=False

    def store(self,addr,value):
        if self.in_m400:
            return CommandForeground.store(self,addr,value)
        return super().store(addr,value)

    def report(self,tx_report):
        r=super().report(tx_report)
        assert not self.in_m400 and self.state()==(0,0,-1,0)
        assert self.clock.due is None and not self.c.mem[0x6e]&2
        r['drains']=self.observed
        return r


normal_line=WarmQueue.current_line


def motion_line(self):
    if self.fg.commands.in_m400:
        assert not self.fifo
        return None
    return normal_line(self)


def check(source,archive,board,mode):
    (key,)=[k for k in EXPECTED if k[0]==board]
    _,n,at=key
    mod,img,summary,irq,transport,_=stream.load_inputs(source,archive,board)
    assert n==48 and summary['sha']==lf.SHA and irq['17']['pendingAdvanceGate']['idleCorrectionAdmissionGate']
    name='late-frontier'
    stream.CASES[name]=dict(count=49,xQuantum=256/n,eQuantum=112/n,prefixSlots=144,
        start=85*16000,finishMs=750,scopeMs=790,thermalPasses=7)

    class Late(CreditHost):
        def __init__(self,*args,**kw):
            super().__init__(*args,**kw,tail_release=(n,at-OFFSET))

        def _fill(self,now):
            if mode=='m400' and len(self.received)==49 and len(self.frames)==49:
                assert self.next_start<=START and now<START and not self.outstanding
                self.next_start=START
                self.frames+=(m400(),)
                self.ack_frames+=(acknowledgements((50,)),)
            super()._fill(now)

    def replay(tx):
        if mode=='baseline':
            with patch.object(stream,'CreditHost',Late),observe_warmups():
                r=stream.trial(mod,img,irq,transport,name,tx,slope=TailFade(40,7))
            return compare(r,mode)
        assert mode=='m400'
        with patch.multiple(stream,WarmPeripherals=DrainPeripherals,CreditHost=Late,make_manifest=manifest,ManifestCommandForeground=Commands), \
             patch.object(WarmQueue,'current_line',motion_line),observe_warmups():
            r=stream.trial(mod,img,irq,transport,name,tx,slope=TailFade(40,7))
        compare(r,mode)
        return verify(r,key)
    replay_store_orders(replay)


def verify(r,key):
    from joint_windows import analyze
    from verify_active_load import common
    board,n,at=key
    base,extra,before=EXPECTED[key]
    p,e,c,h=[r[k] for k in ('actualPlanner','extrusion','actualCommands','hostCredit')]
    stats=analyze(json.loads(json.dumps(r)),board,'late-frontier')
    assert common(r)['rx']==49*18+10
    assert len(p['publications'])==49 and p['retirements'][-1]['cycle']<START
    assert c['lines']==list(range(1,51)) and len(c['executions'])==50
    assert h['commands'][48]['wireStart']==at-OFFSET
    assert h['commands'][49]['wireStart']==START and h['acknowledgements'][48]['receivedAt']<START
    assert c['frameCalls'][-1]['rawFrameHex']==m400().hex()
    m=c['executions'][-1]
    drains=c['drains']
    assert m['decoded']['m']==400 and drains[0]['before']==(-1,0,1,0)
    assert drains[0]['after']==(-1,0,1,1) and drains[-1]['after']==(0,0,-1,0)
    assert [d['result'] for d in drains]==[0]*(len(drains)-1)+[1]
    assert e['publications'][-1]['cycle']<START and e['publications'][-1]['delta']==-1
    assert e['nominalSteps']==base and r['slope']['extra']==extra
    assert e['finalPending']==e['finalLead']==0
    assert e['signedPhysicalSteps']==base+extra==before-1
    assert sum(v['sign'] for v in e['pulses'] if v['cycle']<START)==before
    pulse,=[v for v in e['pulses'] if v['cycle']>=START]
    align,=[v for v in e['alignments'] if v['cycle']>=START]
    assert pulse['sign']==align['direction']==-1
    assert START<m['start']<drains[0]['end']<align['cycle']<pulse['cycle']
    assert pulse['cycle']<pulse['fall']<drains[-1]['start']<m['end']
    setup=pulse['cycle']-align['cycle']
    width=pulse['fall']-pulse['cycle']
    assert setup>=40*64 and width>=31
    irqs=[v['vector'] for v in r['irqSpans'] if m['start']<v['start']<m['end']]
    assert irqs.count(21)==3 and set(irqs)=={17,21,22,23,26}
    ack=h['acknowledgements'][-1]
    # Opposite of the ACK-after-STEP observation in the old 33-G1 cases.
    # An admission ACK cannot prove even the last STEP edge has occurred.
    assert align['cycle']<ack['wireComplete']<ack['receivedAt']<pulse['cycle']
    assert ack['receivedAt']-ack['wireComplete']==640 and pulse['cycle']-ack['receivedAt']==316
    assert len(drains)==2 and drains[-1]['before']==(0,0,-1,1)
    assert m400().hex()=='83100000320090015777'
    print('M400',json.dumps(dict(board=board,complete=at,frame=m400().hex(),wireStart=START,
        ackWireEnd=ack['wireComplete'],ackReceived=ack['receivedAt'],ackBeforeRise=pulse['cycle']-ack['receivedAt'],executeStart=m['start'],executeEnd=m['end'],
        drainCalls=len(drains),firstDrain=drains[0]['start'],emptyConfirmed=drains[-1]['end'],
        vectors=irqs,rise=pulse['cycle'],fall=pulse['fall'],directionSetupLowerBound=setup,
        stepHigh=width,priorPhysical=before,priorPending=-1,physical=before-1,finalPending=0,finalLead=0,
        fifoSlack=stats['fifoSlack'],pwm=stats['pwmRearm'],ovf=stats['ovfAck'],
        releaseProof=False),sort_keys=True),flush=True)



def compare(row,mode):
    board,n,at=KEY
    host,planner,e=(row[k] for k in ('hostCredit','actualPlanner','extrusion'))
    count=49+int(mode=='m400')
    assert row['board']==board
    assert len(host['acknowledgements'])==len(row['actualCommands']['executions'])==count
    assert host['limit']==127 and host['peakReservedBytes']==126
    assert host['minimumFrameStartPeriodCycles']==18*800
    assert host['commands'][n]['wireStart']==at-OFFSET
    reads=row['actualRx']['byteReads']
    assert [r['complete'] for r in reads[n*18:49*18]]==[at+640*i for i in range(18)]
    wire=bytes(r['value'] for r in reads)
    assert sha256(wire[:882]).hexdigest()==FRAMES
    assert wire[882:]==(m400() if mode=='m400' else b'')
    assert sha256(wire).hexdigest()==row['inputFrameSha256']
    assert len(planner['publications'])==49 and planner['countEvents'][-1]['count']==0
    assert planner['signedNominalXYZ']==[693,0,0]
    slope=row['slope']
    assert planner['signedPhysicalXYZ']==[693,0,slope['finalTarget']-slope['initialTarget']]
    heat=lf.common(row)
    assert heat['rx']==len(wire) and heat['grants']==7
    assert e['nominalSteps']==114 and slope['extra']==4 and e['finalLead']==0
    assert e['finalPending']==(-1 if mode=='frontier' else 0)
    assert e['signedPhysicalSteps']==118-e['finalPending']
    last=e['publications'][-1]
    assert last['kind']=='lead' and last['delta']==(-2 if mode=='baseline' else -1)
    stats=lf.analyze(json.loads(json.dumps(row)),board,'late-frontier')
    print('COMPARE49',json.dumps(dict(board=board,mode=mode,n=n,complete=at,read=reads[n*18]['readComplete'],
        framesSha256=FRAMES,bytes=len(wire),peak=e['maximumObservedPending'],physical=e['signedPhysicalSteps'],
        pending=e['finalPending'],last=last,udr=stats['udr'],fifoSlack=stats['fifoSlack'],
        pwm=stats['pwmRearm'],ovf=stats['ovfAck'],retired=planner['generations'][-1]['retirementCycle'],
        lastAck=host['acknowledgements'][-1]['receivedAt'],releaseProof=False),sort_keys=True),flush=True)


def negative_trial(key):
    assert key==KEY
    trial=hr.negative_trial(key)

    def verify_held(*args,**kwargs):
        row=trial(*args,**kwargs)
        compare(row,'frontier')
        return row
    return verify_held


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,zipname,mode=sys.argv[1:]
    evidence,archive=Path(source),Path(zipname)
    board,n,_=KEY
    assert mode in ('baseline','frontier','m400')
    assert sha256(Path(stream.__file__).read_bytes()).hexdigest()=='23bf38173b083dcddce0db5470788582c81e22403b122750e86a5b9bb26c243a'
    SHA,DIGEST=os.environ['TARGET_SHA'],os.environ['ZIP_SHA']
    if mode=='baseline':
        assert SHA==BASE and DIGEST=='a7d6488d5dd2bdac00bffd73adefd21d5c228613525b31022f20a1b4dd65d400'
    assert sha256(archive.read_bytes()).hexdigest()==DIGEST
    with ZipFile(archive) as z:
        for path in ('summary.json','task0032/irq-cpu.json','task0032/linked-transport.json',
                     board+'/symbols.txt',board+'/disassembly.txt'):
            assert (evidence/path).read_bytes()==z.read(path)
    with patch.multiple(lf,SHA=SHA,DIGEST=DIGEST):
        if mode=='frontier':
            lf.self_test()
            with patch.multiple(lf,EXPECTED=EXPECTED,negative_trial=negative_trial),patch.object(hr,'EXPECTED',EXPECTED):
                lf.run(evidence,archive,board,n)
        else:
            check(evidence,archive,board,mode)
