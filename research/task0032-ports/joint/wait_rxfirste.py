"""X44 #2995. E accounting on N15, conditional Timer0A service and phase."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwakesuccess as s, wait_rxwakez as z

wake,job,batch = s.origin,z.job,z.batch
E = bytes.fromhex('0000000046240000002400000000000104')
START = 0x2ee72
# Start of TCNT0 IN from vector acceptance, new OCR0A distance, cycles through RETI.
A = {'wait':(109,37,156),'dir':(132,41,180),'pulse':(183,37,231),'off':(None,None,145)}


def checked(check,meta,mem,regs):
    row = s.checked_sample(check,meta,mem,regs)
    if (mem[0xa35:0xa46]!=E or mem[0x6e]!=5 or mem[0x809] or any(mem[0x7da:0x7e2])
            or any(mem[0xa66:0xa6a]) or any(mem[0x466:0x46a])):
        raise ValueError('Different E state or queued overtravel')
    return dict(**row,extrusion=E.hex(),ecmp=0,mask=5)


def replay(*args):
    with patch.object(wake,'sample',side_effect=partial(checked,wake.sample)):
        return wake.replay(*args)


def profile(files):
    order = partial(job.mesh.ordered,files)
    for token,counts in (('.drain()',{'Commands.cpp':1,'PrintJob.cpp':1,'Printer.cpp':1,'PrintPause.cpp':2}),
            ('.setStepInterval(',{'Extruder.cpp':1}),('.setAdvanceEnabled(',{'Extruder.cpp':1,'Printer.cpp':1}),
            ('.resetDirection(',{'Extruder.cpp':1}),('.trackLead(',{'StepExecutor.cpp':1}),
            ('.addSteps(',{'StepExecutor.cpp':2}),
            ('extrusionCompensation.publishRatio(',{'Printer.h':1,'BedMesh.cpp':1})):
        assert {k:v.count(token) for k,v in files.items() if token in v}==counts,token
    order('Commands.cpp','!PrintLine::hasLines() && !Printer::needsCMPwait()',
          'if (queueAndZSettled && !paused && !PrintLine::directMoveActive())','settled = advance.drain();')
    order('BedMesh.cpp','BedCompensation::Result result{0, 0.0f};','0, // only relative shape fades',
          'getZMeshShape(x,y);','prepareRatio(result.extraExtrusionPerStep)','publishRatio(ratio);')
    order('BedCompensation.h','riseSteps > 0 && spanSteps','rise > 0 && fadeSpan && layerSpan',
          'geometry.meshTopSteps - readMeshDepth()','const int32_t bedDepth = readMeshDepth();',
          'const int32_t rise = geometry.meshTopSteps - bedDepth;')
    order('ExtrusionCompensation.h','if (!(ratio > 0.0f))','return 0;','if (ratio == 0)','return false;')
    order('StepExecutor.h','value[3] = 0;', 'int32_t next = value[axis] - delta;',
          'const bool pulse = next < 0;','if (pulse)','next += primarySteps;','value[axis] = next;')
    order('StepExecutor.cpp','!ensureMotorsReady(requested)','Inhibit::MotorsDisabled',
          'uint32_t(speed) * uint16_t(move.stepProfile.advanceL)','trackLead(lead);',
          'clock.peak=nextRoot;', 'stepErrors[FOR_QUEUE].start(queuedPrimarySteps);',
          'const fast8_t max_loops = 1;', 'errors.advanceQueued(E_AXIS','hasQueuedOvertravel()',
          'extrusionOutput.addSteps(dir);','extrusionCompensation.addBaseStep(forward)',
          'const uint16_t completedRate=clock.peak;', 'updateAdvanceSteps(*move,completedRate);')
    order('PreparedQueuedProfile.h','if(target>cap)target=cap;', 'if(target>=before)',
          'return diff<=drop?target:before+drop;', 'diff<=drop?target:before-drop;')
    order('ExtrusionOutput.h','steps=int16_t(q >> 16);','steps<leadSteps_ && pendingSteps_<=0',
          'if (difference)', 'addSteps(difference);',
          'return !advanceEnabled_ || pending >= 2 || pending <= -2 || draining_;')
    assert set(job.heights(job.profile(),job.moves()[:2]))=={0}
    assert int.from_bytes(s.SLOT[58:60],'little')==3 and s.period()==47338
    assert 14939*3==44817<65536


class CPU(batch.Piece):
    def read(self,addr):
        if addr==0x46:
            # linked_motion advances PC and the first clock before read().
            assert self.pc-2 in (0x2ee12,0xd990,0xdae8,0xda80)
            assert self.cy==self.times[self.pc-2]+1
        return super().read(addr)

    def boundary(self,pc):
        if pc in (0x2ee12,START,0xd990,0xdae8,0xda80):
            self.times[pc] = self.cy
        super().boundary(pc)

    def slot(self):
        self.cy,self.times = 0,{}
        self.word(28,s.B,2)
        self.part(0x2d244,0x2d352)
        return START in self.steps

    def service(self,kind):
        self.cy,self.times = 8,{}
        self.part(0xd8cc,0xda16)
        sample,d,cycles = A[kind]
        assert self.cy+5==cycles and self.get(0x6e)==(5 if kind=='off' else 7)
        assert self.steps.count(0xda44)==self.steps.count(0xda52)==int(kind=='pulse')
        if sample is not None:
            assert list(self.times.values())==[sample]
            assert (self.get(0x47)-self.get(0x46))%256==d
        assert self.get(0xa3e,4)==0


def ready(img):
    cpu = CPU(img)
    cpu.times = {}
    cpu.mem[s.B:s.B+65] = s.SLOT
    cpu.mem[0xa35:0xa46] = E
    for a,v,n in ((0x6e,5,1),(0x672,7,1),(0x673,7,1),(0x89a,0x2a1,2),(0x2a1,0,1),
                  (0x798,1402,4),(0x439,3,1)):
        cpu.put(a,v,n)
    for age in (0,26,27):
        cpu.put(0x4a9,7556+age,4)
        cpu.word(24,s.B,2)
        cpu.pushreturn(0x31478)
        cpu.part(0x31354,0x31478)
        assert (0x313c0 in cpu.steps)==(age==27)
        assert cpu.get(0xa45)==(0 if age==27 else 4) and cpu.r[24]==(age==27)
    assert cpu.mem[0xa35:0xa45]==E[:-1] and cpu.get(0x6e)==5
    return cpu


def flag(sample,d):
    if type(sample) is not int or type(d) is not int or d not in (0,1,2,37,41):
        raise ValueError('Expected TCNT0 sample and a supported offset')
    return wake.v.OP+64*((sample-wake.v.OP)//64+1+d)


def next_flag(start,kind):
    """The timer advances through the last clock of IN, including tick ties."""
    if type(start) is not int or kind not in ('wait','dir','pulse'):
        raise ValueError('Expected COMPA selection and a rearming service')
    offset,d,_ = A[kind]
    return flag(start+offset+1,d)


def chain(first,distance):
    if type(first) is not bool or type(distance) is not int or not 0<=distance<256:
        raise ValueError('Expected first arm flag and unsigned OCR0A minus TCNT0')
    old = distance<2
    d = distance if old else (37 if first else 2)
    jobs = (['wait']*old+['dir','pulse'] if first else [])+['pulse','off']
    return d,jobs


def linked(img):
    cpu = ready(img)
    charges = []
    for i in range(1,1403):
        cpu.put(s.B+60,1403-i,4)
        arm = cpu.slot()
        assert cpu.get(0x694,4)==(-4*i)%1402 and not cpu.get(0xa37,2)
        if 0x2d450 not in cpu.steps:
            assert not arm and cpu.cy==137
            continue
        charges.append(i)
        assert cpu.get(0xa35,2)==len(charges) and arm==(i==351)
        if i==1:
            assert cpu.cy==251 and 0x2ee0c in cpu.steps and 0x2ee10 not in cpu.steps
    # Deliberately withhold A above. The E accumulator and admission have the
    # same non-credit path for balances 0..4, including every lower balance.
    assert charges==[1,351,702,1052]
    for addr,val,n in ((0xa42,1,1),(0xa43,1,1),(0xa44,0,1),(0x7da,1<<23,4)):
        cpu = ready(img)
        cpu.put(addr,val,n)
        assert cpu.slot()
    for first in (True,False):
        cpu = ready(img)
        for distance in range(256):
            counter = (-distance)%256
            for addr,val,n in ((0x46,counter,1),(0x47,0,1),(0xa42,int(not first),1),
                               (0xa35,int(first),2),(0xa3e,36*first,4),(0x694,2*first,4)):
                cpu.put(addr,val,n)
            assert cpu.slot()
            d,jobs = chain(first,distance)
            assert (cpu.get(0x47)-counter)%256==d and cpu.get(0x6e)==7
            assert cpu.times[START]+2-cpu.times[0x2ee12]==(9 if distance<2 else 47 if first else 27)
            assert cpu.get(0xa35,2)==1+first and cpu.get(0xa3e,4)==36*('wait' in jobs)
            for kind in jobs:
                cpu.service(kind)
            assert cpu.get(0xa42)==1 and not cpu.get(0xa35,4)
    return charges


def separation(delay):
    if type(delay) is not int or delay<0:
        raise ValueError('Expected nonnegative selection delay')
    bound = 9+5*(delay+231+42*64)
    if bound>=349*137:
        raise ValueError('Disjoint chains not established')
    return bound


def observed(traces):
    actual = wake.v.host.actual
    C = wake.C
    for ms,(pin,_) in actual.PINS.items():
        data = actual.load(traces/f'pause-{ms}.json',pin)
        xs = [t-C for t,axis,_,high,*_ in data['pulses'] if t>C and axis==0 and high]
        assert [xs[i-1] for i in (1,2,351,352,702,1052,1402)]==[
            949415,969727,2037420,2039307,2682292,3325389,4389658]
        rows = [(f-C,t-C,e-C) for f,t,e in data['rows']['21'] if C<=t<C+xs[1401]]
        assert len(rows)==8 and rows[0][0]==2039642
        for start,first in ((0,True),(4,False),(6,False)):
            for j,kind in enumerate(chain(first,2)[1],start):
                f,t,end = rows[j]
                _,_,cycles = A[kind]
                assert f<=t and end-t==cycles
                if kind!='off':
                    assert rows[j+1][0]==next_flag(t,kind)
        assert [t-C for t,_,rise,_ in data['extruder'] if rise and C<=t<C+xs[1401]]==[
            t+115 for _,t,e in rows if e-t==231]
    return len(actual.PINS)


def run(archive,sources,raw,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    wake.run(archive,sources,raw)
    profile(job.sense.sources(sources))
    img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    return dict(build=2995,credits=linked(img),cycles=A,latest=separation(3963),
                profiles=observed(traces),conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    args = [Path(p).resolve() for p in sys.argv[1:]]
    if sys.argv[1]=='replay':
        result = replay(*args[1:])
    else:
        result = run(args[0],args[1],args[2].read_bytes(),args[3])
    print('WAIT_RXFIRSTE',json.dumps(result,sort_keys=True))
