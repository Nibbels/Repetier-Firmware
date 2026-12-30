"""X44 #2995. Conditional Timer1 epochs following the third Z correction."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwarm as warm, wait_activereturn as cadence

batch,fault = warm.batch,warm.fault
PERIOD,GUARD,BOUND = 3001,128,2667
START,PHASE = 114638895,-12
RISES = (114537351,114585690,114631715)
LF = 27*640
LEVEL,TICK = 0x20d,0x208


def state(count):
    """Minimum subsequent cadence after count actual positive CMP edges."""
    if type(count) is not int or count not in range(13):
        raise ValueError('Expected an open correction at the origin')
    low = 15
    for i in range(count):
        # Stalls preserve the level or reset it to 15. Only a physical
        # edge can lower the stored value, by at most one.
        low = min(max(0,cadence.level_floor(13-i,s)-1) for s in range(low,16))
    return min(cadence.level_floor(13-count,s) for s in range(low,16))


def grid(age,budget=BOUND):
    """At PHASE, age bounds credited ticks after accounting the previous TOP."""
    if (type(age) is not int or not 0<=age<=0xffffff or
            type(budget) is not int or not 0<=budget<PERIOD-GUARD):
        raise ValueError('Unsupported age or flag-to-RETI allowance')
    minimum = cadence.cadence()[state(3)]
    flags = [PHASE]
    while True:
        # To cover the whole invocation, reject even equality with a
        # possible rise. A future retry can lower TOP only below 3000.
        if age+budget>=minimum or minimum-age<PERIOD-1:
            break
        age += PERIOD
        flags.append(flags[-1]+PERIOD)
    return flags


def pinned(traces):
    rows = []
    for ms,(pin,_) in batch.host.actual.PINS.items():
        d = batch.host.actual.load(traces/f'pause-{ms}.json',pin)
        at,line = d['sender'][1]
        assert at==START and line.encode()==batch.host.before_reset()[0].batches[1]
        start = d['states'][2]
        assert start['at']==at-10000 and start['z']==[2,0,0,13,2]
        assert start['cmp']==start['zref']==1 and not start['lines'] and not start['queued']
        old = [p for p in d['pulses'] if p[0]<at+PHASE]
        assert [p for p in old if p[4]==0x311ea]==[[t,2,True,True,0x311ea,1] for t in RISES]
        assert old[-6:]==[p for t in RISES for p in (
            [t,2,True,True,0x311ea,1],[t+84,2,True,False,0x3129a,1])]
        # Do not use any timer selection or completion at or after the seed.
        prefix = [r for r in d['rows']['17'] if r[0]<at+PHASE]
        before = prefix[-3:]
        assert before==[[114631196,114631197,114632307],[114632881,114632884,114633911],
                        [114635882,114635882,114636909]]
        assert before[0][1]<RISES[2]<before[0][-1]
        assert d['rows']['17'][len(prefix)][0]==at+PHASE
        assert all(t<=s<e<u for (t,s,e),u in zip(before,[r[0] for r in before[1:]]+[at+PHASE]))
        assert [r[0]-at for r in before[-2:]]==[PHASE-2*PERIOD,PHASE-PERIOD]
        rows.append(at+PHASE-RISES[2])
    assert rows==[7168]*4
    return rows[0]


def sources(files):
    assert (13,3) in warm.profile(files)
    order = partial(warm.job.mesh.ordered,files)
    order('CmpCadence.h','slow = 15;','idleTicks = 3001;', 'if (brake > current) current = brake;',
          'return uint16_t(level + 2U) * idleTicks;', 'admittedLevel ? admittedLevel - 1U : 0U')
    order('ComparePhaseClock.h','if (skipCompare_)','ageAtEpoch_ + int32_t(previousTop) + 1;',
          'ageAtEpoch_ = -int32_t(phase);','ageAtEpoch_ + int32_t(phase);',
          'int32_t(minimumTicks) - ageAtEpoch_;')
    order('ZMotion.cpp','uint32_t ZMotion::correctionRetryAt() const',
          'correctionCadence_.level(pending, elapsed);','physicalClock_.retryAt(',
          'int32_t ZMotion::stepCorrection()', 'if (elapsed < CmpCadence::ticks(level))',
          'startPulse(direction);','correctionCadence_.emitted(pending, level);')
    order('HAL.cpp','const uint16_t earliest = TCNT1 + 128U + serviceTicks;',
          'if (top < earliest) top = earliest;','OCR1A = top;', 'ZMotion::accountCompare(OCR1A);',
          'OCR1A = 61000;', 'uint32_t delay = 3000U;')
    order('CompareDeadline.h','if (correctionTop && correctionTop < top)',
          'top = uint16_t(correctionTop);','return nominalTop > programmedTop')


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    assert batch.marker.writes(op,ins,LEVEL)=={0x290d0,0x2d86c,0x310f4,0x31294}
    for i in range(4):
        assert batch.marker.writes(op,ins,TICK+i)=={
            p+4*i for p in (0xe6e2,0x292da,0x29812,0x2db76,0x31248,0x37644)}
    for pc in (0x290ce,0x2d86a,0x310f2):
        row(pc,'ldi r24, 0x0f','sts 0x020d, r24')
    row(0x3128a,'mov r24, r11','andi r24, 0x80','cpse r28, r1','subi r28, 0x01',
        'or r28, r24','sts 0x020d, r28','cbi 0x11, 3')
    row(0x3121c,'lds r20, 0x0084','lds r21, 0x0085','in r18, 0x16',
        'mov r19, r18','andi r19, 0x02','sbrs r18, 1','rjmp .+8')
    row(0x31236,'ldi r23, 0x00','ldi r22, 0x00','com r23','com r22','com r21','neg r20',
        'sbci r21, 0xff','sbci r22, 0xff','sbci r23, 0xff',
        *(f'sts 0x{TICK+i:04x}, r{20+i}' for i in range(4)))
    row(0xe61e,'lds r18, 0x0088','lds r19, 0x0089','lds r24, 0x020c','and r24, r24','breq .+118')
    row(0xe6c2,'add r24, r18','adc r25, r19','adc r26, r1','adc r27, r1',
        'adiw r24, 0x01','adc r26, r1','adc r27, r1')
    row(0xe78a,'ldi r24, 0x48','ldi r25, 0xee','sts 0x0089, r25','sts 0x0088, r24')
    row(0x31176,'call 0x283e6','mov r28, r24','ldi r18, 0xb9','ldi r19, 0x0b',
        'mul r28, r18','movw r24, r0','mul r28, r19','add r25, r0','eor r1, r1',
        'subi r24, 0x8e','sbci r25, 0xe8','ldi r27, 0x00','ldi r26, 0x00',
        'cp r12, r24','cpc r13, r25','cpc r14, r26','cpc r15, r27','brcc .+2')
    row(0x31060,'call 0x283e6','ldi r18, 0xb9','ldi r19, 0x0b','mul r24, r18',
        'movw r22, r0','mul r24, r19','add r23, r0','eor r1, r1','subi r22, 0x8e',
        'sbci r23, 0xe8','breq .+24','ldi r25, 0x00','ldi r24, 0x00',
        'sub r22, r8','sbc r23, r9','sbc r24, r10','sbc r25, r11',
        'cp r12, r22','cpc r13, r23','cpc r14, r24','cpc r15, r25','brge .+2')
    row(0xe82c,'breq .+12','cp r22, r8','cpc r23, r9','cpc r24, r10','cpc r25, r11',
        'brcc .+2','movw r18, r22','cli ')
    assert 65536-0xe88e==2*PERIOD and 0x0bb9==PERIOD and 0xee48==61000


def paths(code,ins,irq):
    batch.anchors(ins)
    warm.anchors(ins)
    cadence.anchors(ins,irq)
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x290ce:'r24, 0x0e',0x31290:'r28, 0x02',
        0x3121c:'r20, 0x0085',0x31248:'0x0209, r20',0xe6ca:'r24, 0x00',
        0xe78c:'r25, 0xed',0x3118a:'r24, 0x8f',0x3107c:'r22, r9',0xe836:'.+4'})
    assert batch.timer(code,ins,irq)['prefix']==1943
    h,_ = warm.work.phase.irq_graph(code,17)
    g = warm.restrict(h,warm.ORIGIN,'idle')
    assert len(g)==844
    for pc in (0xe61e,0xe792,0x3109e,0xecda,0xe802,0xe83c,0xe854,0xe92e):
        subset = nx.restricted_view(g,[u for u in g if u[0]==pc],[])
        assert warm.END not in nx.descendants(subset,warm.START)
    assert not {0xe912,0x313ca,0xe76a}&{u[0] for u in g}
    # The third edge can lie in a continuation. In either context the
    # read follows STEP, and the state update cannot occur without STEP.
    for part in (g,warm.restrict(h,warm.ORIGIN,'resume')):
        assert not {0x292da,0x29812,0x2db76,0x37644}&{u[0] for u in part}
        def node(pc):
            u, = (u for u in part if u[0]==pc)
            return u
        def avoids(origin,gate):
            return nx.descendants(nx.restricted_view(part,[node(gate)],[]),origin)
        assert node(0x311e8) not in avoids(warm.START,0x3119a)
        assert node(0x31294) not in avoids(warm.START,0x311e8)
        for pc in (0x3121c,0x31248,0x31294):
            assert warm.END not in avoids(node(0x311e8),pc)


def slice_case(img,age,level,phase,limit=2):
    """Prepared entry with frozen TCNT1 samples. No interrupt scheduling."""
    cpu = batch.Piece(img)
    for a,v in ((0x673,4),(0x488,1),(0x100,limit),(0x109,2),(LEVEL,level),(0x6e,5)):
        cpu.put(a,v)
    for a,v in ((0x46a,13),(0x46e,3),(0x45e,3),(0x47e,256000),(TICK,(age-PERIOD)&0xffffffff)):
        cpu.put(a,v,4)
    for a,v in ((0x484,320),(0x84,phase),(0x88,PERIOD-1)):
        cpu.put(a,v,2)
    cpu.part(0xe61e,0xe666)
    assert cpu.steps.count(0xe854)==1 and not cpu.get(0x20c)
    return cpu.get(0x88,2),cpu.get(batch.WAIT,4),cpu.get(0x46e,4)


def linked(img,age,flags):
    assert img.addr('ZMotion::correctionCadence_')==LEVEL and img.initial[LEVEL]==15
    assert img.addr('ZMotion::physicalClock_')==TICK
    count = 0
    for pending in (13,12,11,10):
        for level in range(16):
            for elapsed in (0,102033,102034):
                cpu = batch.Piece(img)
                cpu.put(LEVEL,level)
                cpu.word(22,pending,4)
                cpu.word(18,elapsed,4)
                cpu.pushreturn(0x3117a)
                cpu.part(0x283e6,0x3117a)
                assert cpu.r[24]==(15 if elapsed>=102034 else cadence.level_floor(pending,level))
                count += 1
    for flag in flags[:-1]:
        for level in range(state(3),16):
            for phase in (0,BOUND):
                for limit in (0,2):
                    assert slice_case(img,age+flag-PHASE,level,phase,limit)==(3000,0,3)
                    count += 1
    latest = age+flags[-1]-PHASE
    assert slice_case(img,latest,12,0)==(1835,1165,3)
    assert slice_case(img,latest,12,1835)==(3000,0,4)
    assert slice_case(img,latest,12,0,0)==(3000,0,3)
    assert slice_case(img,age,12,2873)==(3001,0,3)
    return count+4


def run(root,archive,sources_root,traces):
    if not __debug__:
        raise ValueError('Assertions required')
    sources(warm.job.sense.sources(sources_root))
    age = pinned(traces)
    assert batch.host.before_reset()[0].batches[1].index(b'G1 Z0.2 F300\n')+12==LF//640
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,*_ = fault.prepare(archive,root)
    build = fault.builds.inspect(archive)
    paths(build.flash[:build.text_size],ins,irq)
    img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    flags = grid(age)
    minimum = cadence.cadence()[state(3)]
    assert minimum==42014 and flags==[PHASE+PERIOD*i for i in range(12)]
    assert flags[5]<LF<flags[6] and flags[-2]+BOUND<RISES[-1]-START+minimum
    return dict(archive=fault.m.ARCHIVE,origin=START,runs=4,edge=RISES[-1],ageMax=age,
                minimumLevel=state(3),minimumTicks=minimum,edgeFloor=RISES[-1]-START+minimum,
                responseAssumed=BOUND,firstG1=LF,flags=flags,prePublication=flags[:7],
                cases=linked(img,age,flags),conditional=True,requiresIdleDecisions=True,
                serviceProof=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXEPOCH',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
