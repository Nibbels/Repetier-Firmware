"""X44. Can a new nonzero Z target follow a late cadence reset during the controller?"""
from itertools import product
from pathlib import Path
import json
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_chain as chain, wait_singleline as line, wait_mesh_gate as gate, wait_pulse

pair = line.pair
SPLIT,OWN = 760869,574
GAP = line.TOTAL-SPLIT
RETURN = line.MATCH[15]-70
TARGET,APPLIED = 0x46a,0x46e
RATIO = 419430


def budget(before,end,own,*,waits=(),after=RETURN):
    """Give every cycle outside the productive call and specified waits to foreground."""
    if any(type(t) is not int for t in (before,end,own,after,*waits)) or (
            before<0 or own<1 or after>end or any(t<1 for t in waits) or sum(waits)>end-after):
        raise ValueError('Bad foreground interval or service charges')
    available = before+end-after-sum(waits)
    return dict(available=available,missing=own-available)


def bounds():
    if not __debug__:
        raise ValueError('Use active assertions')
    assert line.first_period(42,228570)==761906 and (GAP,GAP-OWN)==(1037,463)
    assert (RETURN,chain.prior.START)==(-6032,-3090)
    assert min(row["own"] for row in wait_pulse.bounds().values())==888
    rows = {}
    for before in (GAP,GAP-OWN):
        prefix = budget(before,-3090,5051)
        full = budget(before,0,5757,waits=(888,888))
        assert prefix['missing']>0 and full['missing']>0
        rows[before] = dict(prefix=prefix,full=full)
    return rows


def sources(root):
    files = gate.sense.sources(root)
    gate.sense.writes(files)
    gate.sense.anchors(files)
    gate.anchors(files)
    order = gate.mesh.ordered
    order(files,'BedMesh.cpp','void recalculateZCompensation(void)',
          'ExtrusionCompensation::prepareRatio(', 'InterruptProtectedBlock lock;',
          'if (!Printer::zMotion.compensationEnabled()) return;',
          'Printer::zMotion.requestCorrection(result.zCorrectionSteps);',
          'Printer::extrusionCompensation.publishRatio(ratio);',
          'Printer::senseOffsetControl.targetPublishedLocked(offsetSteps);')
    order(files,'GCodeMotion.cpp','void finishMotion()', 'Commands::MotionWait::AllOutputs',
          'recalculateZCompensation();')
    order(files,'Commands.cpp','static void serviceDiagnosticUnit(', 'Commands::serviceTemperatureTick();',
          'if (HAL::takeCompensationTick()) recalculateZCompensation();',
          'if (HAL::takeCompensationTick()) {', 'recalculateZCompensation();',
          'const bool regulated = serviceTemperatureTick();')
    order(files,'EepromZoneAvr.cpp','void AvrDevice::service()', 'Commands::serviceTemperatureTick();',
          'if(HAL::takeCompensationTick()) recalculateZCompensation();')
    order(files,'ZMotion.cpp','int32_t ZMotion::stepCorrection()', 'if (!pending)',
          'correctionCadence_.reset();')
    return gate.sense.DIGEST


def writers(img):
    rec = img.find('recalculateZCompensation(')
    assert rec==0x7442 and img.addr('Printer::zMotion')+12==TARGET
    sites,calls = {},[]
    for p,(n,op,args,_) in sorted(img.code.items()):
        if op=='sts' and TARGET<=int(args[0],0)<APPLIED:
            sites[p] = int(args[0],0),args[1]
        if op in ('call','jmp','rcall','rjmp'):
            dest = p+n+int(args[0][1:]) if op.startswith('r') else int(args[0],0)
            if dest==rec:
                assert op=='call'
                calls.append(p)
    assert calls==[0x9ec8,0xb372,0x1f60c,0x3637e]
    stores = [0x7900,0x7d98,0xd888,0x23c26]
    assert sites=={base+4*i:(TARGET+i,'r1' if base!=0x7900 else f'r{12+i}')
                   for base,i in product(stores,range(4))}
    # Fetch these even when only reviewing a direct writer, comparing the
    # bytes with the reference through the four-image instruction wrapper.
    for p in [rec,*calls,*sites]:
        assert img.code[p]
    return dict(calls=calls,stores=stores)


class Guard:
    def write(self,a,v):
        assert not TARGET<=a<APPLIED+4
        super().write(a,v)


class Hotend(Guard,chain.prior.Hotend):
    pass


class Both(Guard,chain.ack.Controller):
    pass


def controllers(img,cost):
    assert img.find('Extruder::manageTemperatures()')==chain.ack.START==0x2b740
    lengths = []
    for cls,history in product((Hotend,Both),('first','steady','slope')):
        c = cls(img)
        trace = c.profile(history)
        assert trace[0][:2]==(chain.ack.START,0)
        assert not {p for p,t,f in trace} & {0x7442,0x7900}
        for (p,t,_),(q,u,_) in zip(trace,trace[1:]):
            assert u-t==cost(p,q)
        if not lengths:
            assert (0x3ba38,5051,1) in trace and c.starts[0]-40-5051==706
        for cli in c.starts:
            assert (chain.g.BEGIN,cli-40,1) in trace
            lengths.append(cli-40)
    assert len(lengths)==9 and min(lengths)==5757
    return lengths


class Last(line.hand.Cpu):
    def boundary(self,pc):
        if pc==4*17:
            self.cy = 5
        return super().boundary(pc)

    def read(self,a):
        if a==0x84:
            self.put(a,self.cy,2)
        return super().read(a)


def split(img,slot,left,cost):
    """Local initial state. No assumption about earlier target changes or edge history."""
    x = Last(img)
    x.mem[:] = line.before(img,slot,'carry',left)
    for a,v,n in ((0x208,-1071,4),(0x88,43085,2),(0x20d,140,1),(0x10b,0,1),
                  (line.interval.ss.RATIO,RATIO,4),(line.interval.ss.REM,20*RATIO,4)):
        x.put(a,v,n)
    x.symput('stepperWait',GAP,4)
    assert x.get(TARGET,4)==x.get(APPLIED,4)==0 and x.get(line.ACTIVE,2)==line.LINE+65
    x.vector(17)
    assert x.trace[0][:2]==(68,5) and x.trace[-1][:2]==(line.hand.RETURN,OWN)
    for (p,t,_),(q,u,_) in zip(x.trace,x.trace[1:]):
        assert u-t==(5 if q==line.hand.RETURN else cost(p,q))
    assert x.get(0x20d)==15 and x.get(0x208,4)==42015 and not x.edges
    assert x.get(0x88,2)+1==GAP and not x.symget('stepperWait',4)
    assert x.get(TARGET,4)==x.get(APPLIED,4)==0 and x.state()==(1,0,70,0,-1,0,5)
    return x.mem


def publish(img,mem,cost):
    """Enter just before saving SREG, with the shape, offset and ratio already prepared."""
    assert gate.mesh.shape(-340,1000,640,340)==-322
    assert (gate.mesh.offset(252,-10),gate.mesh.offset(0,-10))==(322,0)
    assert int(gate.sense.f32(340/6800)*line.interval.UNIT+.5)==RATIO
    times = []
    for enabled,stage,expected in ((0,1,0),(1,0,0),(1,1,1),(1,1,0)):
        x = line.hand.Cpu(img)
        x.mem[:] = mem
        x.put(0x488,enabled)
        x.put(0x43c,stage)
        x.put(0x43d,expected,4)
        if not (enabled and stage and expected==0):
            x.put(line.interval.ss.RATIO,0,4)  # distinguish a skipped ratio store in the controls
        for reg,value in ((4,-322),(8,0),(22,RATIO)):
            x.r[reg:reg+4] = value.to_bytes(4,'little',signed=True)
        x.execute(0x78e8,stop=(0x794a,))
        assert x.trace[0]==(0x78e8,0,1) and x.trace[-1]==(0x794a,x.cy,1)
        for (p,t,_),(q,u,_) in zip(x.trace,x.trace[1:]):
            assert u-t==cost(p,q)
        assert x.get(TARGET,4,True)==-322*enabled and x.get(APPLIED,4)==0
        assert x.get(line.interval.ss.RATIO,4)==RATIO*enabled
        if enabled:
            assert (0x7910,20,0) in x.trace and (0x7920,28,0) in x.trace
            assert not any(f for p,t,f in x.trace if 0x78ec<=p<=0x7948)
        times.append(x.cy)
    assert times==[8,34,47,49] and max(times)<GAP-OWN and x.get(0x43c)==2
    return times,x.mem


def productive(img,mem,left,delta,device):
    """Isolate the productive call and two subsequent no-pulse waits."""
    c = line.Productive(img)
    c.mem[:] = mem
    c.selection,c.defer = None,True
    own = line.own('carry',left,delta)
    start = RETURN-own-180
    old = (213+(start+581)//64+delta)%256
    c.put(0x47,old)
    c.put(0x48,128)
    c.timer = device(8,64,start%64,(213+start//64)%256,(old,128))
    c.timer.flags = 2
    c.timer.pending[2] = 0
    c.vector(17)
    assert start+c.cy==RETURN and start+c.get(0x88,2)+1==line.MATCH[15]
    assert c.selection+start==(-7079 if left else -7157)
    assert c.state()==(3,0,70,0,1,0,7) and c.get(line.COUNT)==left
    assert c.get(0x208,4)==42015+GAP and c.get(0x20d)==15
    assert [(a,v) for a,v,t in c.edges]==[('X',1),('X',0)]
    z = Last(img)
    z.mem[:] = c.mem
    for at in (15,16):
        z.vector(17)
        assert not z.edges and z.get(0x20d)==15 and z.get(0x88,2)==3000
        assert z.get(TARGET,4,True)==-322 and z.get(APPLIED,4)==0
        assert z.cy==1040 and any(p==0xecda for p,t,f in z.trace)
    return start


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    def cost(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    review = writers(img)
    lengths = controllers(img,cost)
    path = root/'tools/task0032/avr_peripherals.py'
    pair.base.verify(path,line.prior.g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    slot = line.planned(img)
    origins = []
    for left in (0,1):
        times,mem = publish(img,split(img,slot,left,cost),cost)
        origins.extend(productive(img,mem,left,d,device) for d in (0,2))
    assert origins==[-7907,-7925,-7829,-7847]
    return dict(**review,controllers=lengths,publication=times,origins=origins,waits=[1040,1040])


def check(root,*paths,jobs=4):
    proof = bounds()
    digest = sources(Path(root).resolve())
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    assert {0x7442,0x7900,0x7910,0x3ba38,0x2d65e,0xecda,0xe438}<=set(pcs)
    return dict(builds=list(pair.ORDER),proof=proof,source=digest,perImage=per,
                distinctFetchedAddresses=len(pcs),conditional=True,prepared=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
