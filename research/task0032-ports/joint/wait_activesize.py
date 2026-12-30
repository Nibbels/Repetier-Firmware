"""X44 #2995. From a V2 X target to the published primary length."""
from collections import Counter
from functools import partial
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_preheat as pre, wait_activeack as ack, wait_activeascii as ascii_input

job = pre.job.job
f32 = job.sense.f32
BASE,READ,WRITE,COUNT = 0xc63,0x168d,0x168e,0x168f
PREP,GEOMETRY,PUBLISH,REPEAT = 0x22586,0x22df6,0x23292,0x234d6


def sources(files):
    job.anchors(files)
    order = partial(job.mesh.ordered,files)
    order('GCodeCommands.cpp','case 1: queueLinearMove(com);')
    order('GCodeMotion.cpp','void queueLinearMove(', 'Printer::queueGCodeCoordinates(com)')
    order('MoveTarget.h','void setMachineMM(', 'clearJogReference(axis);',
          'Coordinate previewGCodeMM(', 'Coordinate{mm - workOffsetMM_[axis], 0.0f}')
    order('Printer.cpp','if (!correction.enabled())','correction.clear();',
          'bool Printer::prepareDestinationSteps(','const bool clamped = translated >= limit;',
          'clamped || bits(correction.offsetMM(axis)) != 0','if (target.hasJogReference(axis))',
          'return roundStep(targetMM * axisStepsPerMM_[axis], result);',
          'draft.previewGCodeMM(axis,value,relative);','if (!relative) draft.setMachineMM(',
          'PrintLine::prepareQueueMove(draft,QueueMoveMode::Ordinary,true,feedrate,isXYZMove,0,true)',
          'const bool relative = gcodeModes.relativeXYZ();','stageModalCoordinate(draft,X_AXIS,com->X,relative)',
          'publishGCodeMove(draft,xyz,e,proposedFeedrate)')
    order('MotionNumericDomain.h','input * float(multiplier) * 0.00016666666f','inline bool delta(', 'const bool negative=target<origin;',
          'result=negative ? -int32_t(magnitude) : int32_t(magnitude);')
    order('ExtrusionPlanner.h','const float requestedMM = (target.mm - queued_.mm)',
          'requestedMM * flow * stepsPerMm','roundStep(requestedSteps, steps)',
          '++steps;', '--steps;', 'stepRemainder_ = prepared.remainder;')
    order('Motion.cpp','void PrintLine::setAxisSteps(', 'steps = -steps;', 'delta[axis] = steps;',
          'delta[X_AXIS] > delta[Z_AXIS] && delta[X_AXIS] > delta[E_AXIS]',
          'primaryAxis = X_AXIS;', 'stepsRemaining = delta[primaryAxis];',
          'QueueMoveResult PrintLine::prepareQueueMove(', 'if (updateWobble) Printer::updateWobbleFixOffsets(correction);',
          'Printer::prepareDestinationSteps(axis,draft,correction,targetSteps[axis])',
          'MotionNumericDomain::delta(Printer::cartesianPlanner.lastQueuedSteps(axis),',
          'targetSteps[axis],steps)','p->setAxisSteps(axis, steps);','p->setSegmentGeometry(',
          'MotionPlanner::prepareCheckedMove(', 'Printer::cartesianPlanner.setAxisSteps(axis,targetSteps[axis]);',
          'if (warmup) PrintLine::publishWarmup();','MotionPlanner::updateLookahead(queue);',
          '!queue.storeRepeat()) && !queue.publish(true)','void PrintLine::publishWarmup()',
          'p->flags = FLAG_WARMUP;', 'p->dir = 0;')
    order('MoveQueue.cpp','bool MoveQueue::storeRepeat()', 'if (a.flags || b.flags',
          'a.dir!=b.dir', 'memcmp(a.delta,b.delta,sizeof(a.delta))',
          'if (count_<3 || Printer::printJob.machineFaulted()) return false;',
          'a.flags=FLAG_REPEAT;', 'return true;')
    order('StepExecutor.cpp','if (move->isWarmUp())', 'queue.retireFront();',
          'move.flags |= FLAG_REPEAT_DONE;', 'move.stepsRemaining=move.delta[move.primaryAxis];')
    order('FastRoot98.h','uint8_t outE=(e>>1)+63+(e&1);', 'if (r>=32768U) { r=16384U; ++outE; }')
    order('RFx000Defaults.h','#define MOVE_CACHE_LOW 10','#define LOW_TICKS_PER_MOVE 250000')
    order('MotionPlanner.cpp','return value-value/8;', 'RMath::max(rate,uint16_t(n*8U))',
          'return withReserve(limit);','ticks = LOW_TICKS_PER_MOVE - ((LOW_TICKS_PER_MOVE - ticks)',
          'paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);',
          'timerTicks(timeForMove / primarySteps, requestedInterval)',
          'timerTicks(distance * toTicks / maxFeed, axisInterval)',
          'stepProfile.vMax = F_CPU / limitInterval;', 'stepProfile.vMax=refill;')


def lengths(xs):
    if len(xs)!=257 or any(type(v) is not int for v in xs):
        raise ValueError('Expected initial X and 256 packet targets')
    sizes = Counter(abs(a-b) for a,b in zip(xs,xs[1:]))
    if xs[0]!=1432 or xs[47]!=xs[0] or sizes[1402]!=1 or set(sizes)!={30,31,1402}:
        raise ValueError('Outside X profile')
    if min(b-a for a,b in zip(xs[1:],xs[2:]))!=30:
        raise ValueError('Not the increasing packet grid')
    return sizes


def speed(n):
    """Conservative upper interval with the feed and calibration assumptions."""
    if type(n) is not int or n not in (30,31,1402):
        raise ValueError('Unexpected primary length')
    x = f32(n*f32(1/job.XY))
    square = f32(x*x)
    exponent = int.from_bytes(struct.pack('<f',square),'little')>>23
    # Include the possible carry into the next binade of the fast upper root.
    high = 2.0**((exponent>>1)+63+(exponent&1)+1+1-127)
    assert 0<exponent<255 and x<high and square<high*high
    assert max(high,f32(15*f32(1/280)))<=n/32
    assert f32(5880*f32(0.00016666666))>0.95
    ticks = max(f32(f32(16000000*(n/32))/f32(0.95)),750000)
    assert max(f32(ticks/n),f32(f32(16000000/n)*(n/32)))<600000
    return min(16000000//600000,7*n)


def anchors(ins):
    op = partial(ack.fault.dms.axes.op,ins)
    for p,items in (
            (0x34616,('call 0x22586','mov r17, r24','cpi r24, 0x02')),
            (0x229d6,('andi r17, 0xf0','breq .+2','rjmp .+978')),
            (0x23236,('ldi r20, 0x10','ldi r21, 0x00','movw r24, r10','subi r24, 0x99',
                      'sbci r25, 0xf3','call 0x3c5d6','or r24, r25','brne .+72')),
            (0x23282,('cli ','lds r25, 0x168f','cpi r25, 0x03','brcs .+2')),
            (0x234d2,('ldi r25, 0x20','adiw r26, 0x01','st x, r25'))):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p))
            p += ins[p][0]


def paths(g,r,c):
    local = ack.h.local
    assert r[0x17056]=={0x22ed6,0xb930,PUBLISH}
    assert {p for p in local(g,[pre.EXEC]) if c.get(p)==PREP}=={0x34616}
    body = local(g,[PREP])
    assert {p for p in body if c.get(p) in (0x17056,0x20144,pre.X,0x20e7c)}=={
        0x22ed6,PUBLISH,GEOMETRY,0x22d32,0x22e3a}
    assert c[GEOMETRY]==0x20144 and c[0x22d32]==pre.X
    # A nonzero X delta sets a movement bit at the no-motion check.
    for p in (GEOMETRY,0x22e3a,0x23056):
        assert not local(g|{p:set()},[PREP],{0x229d8:0x229da})&{PUBLISH,REPEAT}
    for p in (0x34616,GEOMETRY,0x22e3a,PUBLISH,REPEAT):
        assert p not in local(g,g[p])
    assert REPEAT not in local(g,g[PUBLISH]) and PUBLISH not in local(g,g[REPEAT])
    for gate,edge in ((0x23246,0x23290),(0x2328a,0x2328e)):
        assert local(g,[PREP],{gate:edge})&{REPEAT,PUBLISH}=={PUBLISH}
    assert local(g,[PREP])&{REPEAT,PUBLISH}=={PUBLISH,REPEAT}


class Producer(pre.Probe):
    """Keep the queue and coordinate owners between isolated reader calls."""
    def until(self,pc,end):
        k,prev = self.index,self.previous
        assert pc==pre.ENTRY and end==pre.ack.START
        self.mem[pre.RX+112:pre.RX+134] = self.packet
        for a in (0x20f,0x213):
            self.put(a,k+14,4)
        if prev is None:
            self.put(0x6c0,1432,4)
            self.symput('Printer::moveTarget',ascii_input.X_BITS,4)
            self.symput('Printer::moveTarget',0,4,12)
            self.symput('Printer::extrusionPlanner',0,4)
        else:
            for a,b in ((BASE,COUNT+1),(0x6c0,0x6cc),(0x6ce,0x6fe),(0x6ff,0x70b),(0x4c0,0x4ca)):
                self.mem[a:b] = prev.mem[a:b]
            if self.get(COUNT)==40:
                self.put(COUNT,39)
                self.put(READ,(self.get(READ)+1)%40)
        self.old_count = self.get(COUNT)
        return super().until(pc,end)


def published(img,xs):
    for name,p in (('PrintLine::queue',BASE),('Printer::cartesianPlanner',0x6c0),
                   ('Printer::moveTarget',0x6ce),('Printer::extrusionPlanner',0x6ff),
                   ('(anonymous namespace)::supply',0x4c0)):
        assert img.symbols[name]==0x800000+p
    last = None
    repeats,drains,rates = [],0,[]
    for k,packet in enumerate(pre.binary.packets()[:256]):
        q = Producer(img)
        q.previous,q.index,q.packet = last,k,packet
        pcs = [p for p,t,f in q.run_case('direct',0)]
        q.previous = None
        drains += int(last is not None and last.get(COUNT)==40)
        assert q.line==k+15 and q.get(0x6c0,4)==xs[k+1]
        assert pcs.count(PREP)==pcs.count(GEOMETRY)==pcs.count(pre.ACCEPT)==1 and pcs.count(pre.X)==3
        assert pcs.count(PUBLISH)+pcs.count(REPEAT)==1
        assert q.get(COUNT)==q.old_count+(PUBLISH in pcs)
        a = BASE+65*((q.get(WRITE)-1)%40)
        if REPEAT in pcs:
            repeats.append(k+15)
        assert q.get(a+1)==32*(REPEAT in pcs) and q.get(a+2)==0
        assert q.get(a+4,4)==q.get(a+60,4)==abs(xs[k+1]-xs[k])
        assert q.get(a+8,8)==0 and q.get(a+16,4) in (3,4)
        rates.append(q.get(a+52,2))
        last = q
    assert len(repeats)==4 and min(rates)==1383 and drains==212
    # An off-profile one-step packet really does create a one-step slot.
    q = pre.Probe(img)
    q.run_case('single',1)
    assert q.get(BASE+65+60,4)==1
    return dict(packets=len(rates),repeats=repeats,retiredSlots=drains,minRate=min(rates))


def run(root,archive,sketch=None):
    if not __debug__:
        raise ValueError('Enable assertions')
    sources(job.sense.sources(sketch or root))
    xs = job.moves()
    raw, = struct.unpack('<f',ascii_input.fields(4)[10])
    assert int(job.scaled(raw)+.5)==xs[0]==1432
    sizes = lengths(xs)
    delta = max(f32(f32(i/80)-f32((i-1)/80)) for i in range(1,257))
    assert len(xs)==257 and f32(f32(delta*4)*280)<14.5
    with patch.object(ack.fault,'check_graph',lambda *args:args):
        ins,_,g,r,c = ack.fault.prepare(archive,root)
    anchors(ins)
    ack.fault.reject_changes(anchors,ins,{0x34616:'0x22588',0x229d6:'r17, 0x80',0x23236:'r20, 0x0f',
        0x23246:'.+70',0x23288:'r25, 0x02',0x234d2:'r25, 0x10'})
    paths(g,r,c)
    img = ack.y.tx.w.cold_boot.linked.Image(archive,ack.y.tx.w.image.BOARD)
    return dict(archive=ack.fault.m.ARCHIVE,sizes=sizes,edges=sum(k*v for k,v in sizes.items()),
                minRate=min(map(speed,sizes)),prepared=published(img,xs),conditional=True,
                physicalAcceptance=False,runHistory=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVESIZE',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
