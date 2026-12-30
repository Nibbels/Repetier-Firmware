"""X44 #2995. Every reserved exit energy on the first braking interval of N15."""
from functools import partial
from math import isqrt
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxcruisex as c

s,w,x,p = c.s,c.w,c.x,c.p
FIRST,LAST = 913,1051
MAX,D = c.MAX,c.D


def period(k):
    if type(k) is not int or not FIRST<=k<=LAST:
        raise ValueError('Expected N15 steps 913 through 1051')
    return c.tail_period(k,MAX),c.tail_period(k,0)


def gates(long):
    if type(long) is not bool:
        raise ValueError('Expected a long or short Timer1 path')
    rules = x.gates(False,long)
    # OCIE0A and the advance gate are left open. The first brake selection
    # may hit either side of the reuse and equality tests.
    for pc in (0xe7ae,0x2dcea,0x2cd66,0x2ce20):
        del rules[pc]
    rules.update({0x2dcfa:0x2dcfe,0x2dd1e:0x2dd20,0x2dd50:0x2dd54,0x2dd68:0x2dd6c,
                  0x2dd70:0x2dd74,0x2dd94:0x2dd98,0x2cd8a:0x2ce08,0x2cdb2:0x2cdb4,
                  0x2cdde:0x2cde0,0x2ab3a:0x2ab3c,0x2ab5a:0x2ab5c,0x2ab8a:0x2abc6,
                  0x2ac00:0x2ac0e,0x2ac84:0x2ac92,0x2ac9a:0x2ac9c,0x2ac2e:0x2ac30,
                  0x2ac3a:0x2ac3c})
    return rules


def restrict(graph,long,cuts):
    rules = gates(long)
    view = nx.subgraph_view(graph,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in h if not h[u]}=={w.END}
    h = x.unfold(h,cuts)
    view = nx.subgraph_view(h,filter_node=lambda u:u[0] not in (0x2ca5c,0xddca))
    g = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in g if not g[u]}=={w.END}
    points = {u[0] for u in g}
    assert not points&{0x2d450,0x2ee72,0x2ee88,0x311e8,0x3127a,0x31480,0x2d972,
                       0xe818,0x2d236,0x2ab8c,0x2abb6,0x2ac9e,0x2ca5c,0xddca,0xddf8}
    assert {0xe7b0,0xe7b4,0xe7ba,0x2dd98,0x2cd68,0x2aad0,0x2ac3e,0x2ce22,0x2ca5e,0xd2c0}<=points
    for pc in (0x31490,0x2d244,0x2d2cc,0x2d32c,0x2d65e,0x2d694,0x2d960,0x2dcde,0x2d9c0,0xe8f4):
        p.one(g,pc)
    return g


def prepare(root,archive,sources):
    if not __debug__:
        raise ValueError('Assertions required')
    files = w.job.sense.sources(sources)
    x.profile(files)
    c.e.profile(files)
    writers(files)
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    def cost(u,z):
        return edge_cycles(ins,irq['cost'],irq['target'],u[:2],z[:2])
    w.anchors(ins)
    s.z.anchors(ins)
    s.anchors(ins)
    x.ax.anchors(ins,irq)
    x.anchors(ins)
    p.anchors(ins)
    c.anchors(ins)
    anchors(ins)
    w.fault.reject_changes(anchors,ins,{0x2cd60:"r24, 0x078e",0x2ac84:".+10"})
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = w.batch.a.tx.w.cold_boot.linked.Image(archive,w.batch.a.tx.w.image.BOARD)
    graph,_ = w.work.phase.irq_graph(code,17)
    assert w.batch.timer(code,ins,irq)['prefix']==1943
    return img,graph,w.work.witnesses(archive),op,cost


def linked(root,archive,sources):
    img,graph,cuts,op,cost = prepare(root,archive,sources)
    groups = {}
    for long in (True,False):
        g = restrict(graph,long,cuts)
        groups[p.key('plain',long)] = g,p.measure(g,op,cost,long,'plain')
    validate(img,groups,cost)
    return {k:curve for k,(_,curve) in groups.items()}


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xddaa,'movw r16, r22','movw r18, r24','dec r19','cp r16, r1','cpc r17, r1',
        'cpc r18, r1','sbci r19, 0x3f','brcc .+16')
    row(0xddc6,'jmp 0xd2c0')
    row(0x2dd40,'cp r24, r20','cpc r25, r21','cpc r26, r22','cpc r27, r23',
        'brcc .+2','rjmp .-914')
    row(0x2cd60,'lds r24, 0x078f','and r24, r24','breq .+38')
    row(0x2cd78,'sub r12, r24','sbc r13, r25','sbc r14, r26','sbc r15, r27')
    row(0x2ce74,'movw r22, r6','movw r20, r4','movw r24, r28','call 0x2aad0')
    row(0x2ab44,'subi r18, 0x01','sbc r19, r1','sbc r20, r1','sbc r21, r1')
    row(0x2ab52,'cp r18, r4','cpc r19, r5','cpc r20, r6','cpc r21, r7','brcc .+36',
        'movw r24, r10','movw r22, r8','call 0x3c1f0',
        *(f'lds r{16+i}, 0x{0x792+i:04x}' for i in range(4)))
    row(0x2ac3c,'ldi r24, 0x01','sts 0x078f, r24')
    row(0x2ac7c,'cp r8, r16','cpc r9, r17','cpc r10, r18','cpc r11, r19','brcc .+12')
    def writes(a):
        return {pc for pc in ins if op(pc)[0]=='sts' and op(pc)[1].startswith(f'0x{a:04x},')}
    assert writes(0x78f)=={0x2ac3e,0x2cec2}
    for i in range(4):
        assert writes(0x792+i)=={pc+4*i for pc in (0x2ceda,0x2cf82,0x2d08c,0x2d0ba,0x2d1da)}


def writers(files):
    order = partial(w.job.mesh.ordered,files)
    order('Motion.h','inline void fixStartAndEndSpeed()',
          'joinFlags |= FLAG_JOIN_END_FIXED | FLAG_JOIN_START_FIXED;')
    order('MotionPlanner.cpp','void MotionPlanner::updateLookahead(',
          'if (queue.count()>=3 && !newest.isEndSpeedFixed())','!tail.isEndSpeedFixed()',
          'const uint16_t exit=limitJunction(', 'InterruptProtectedBlock lock;',
          'if (queue.count()>=3)', 'previous->stepProfile.vEnd=exit;')
    order('MoveQueue.cpp','bool MoveQueue::storeRepeat()', 'a.dir!=b.dir',
          'if (count_<3 || Printer::printJob.machineFaulted()) return false;',
          'a.stepProfile.vEnd=0;', 'void MoveQueue::extendLookahead()', 'if (count_<4) return;',
          'if (!sameGrid(slot(left),tail)) return;', 'InterruptProtectedBlock lock;',
          'if (count_<need) break;','a.lookahead.setGridExit(exit);')
    order('StepExecutor.cpp','uint32_t StepExecutor::reserveQueuedExit(',
          'exit>move.stepProfile.vMax', 'if (!next || !enableSteppers(*next)) return 0;',
          'if (!grid) return uint32_t(exit)*exit;', 'queuedOnRamp=false;',
          'queuedExitEnergy=reserveQueuedExit(move);','const uint32_t left=uint32_t(move.stepsRemaining-1);',
          'left>=clock.steps ? UINT32_MAX : queuedExitEnergy+drop*left;',
          'PreparedQueuedProfile::boundedReducedEnergy(clock.ticks,drop,cap,',
          'if (end==cap && clock.steps && clock.steps!=UINT32_MAX && cap!=UINT32_MAX)',
          'queuedOnRamp=true;', 'if (queuedOnRamp) {',
          'end=clock.ticks-(move.lookahead.accelerationPrim<<1);',
          'void StepExecutor::initializeQueuedPath(', 'move.fixStartAndEndSpeed();')


def trajectory():
    assert c.trajectory()['phase']==558 and c.LAST==FIRST-1
    assert 558-4*(LAST-FIRST+1)==2
    assert isqrt((1402-LAST)*D)+isqrt((1401-LAST)*D)>=8192
    assert 2**24<=(1401-LAST)*D<MAX**2<2**30 and MAX**2+488*D<2**31
    for r in range(MAX+1):
        k = c.first_drop(r)
        if k is None:
            assert r==MAX
        else:
            assert FIRST<=k<=1401 and r*r+D*(1401-k)<MAX**2<=r*r+D*(1402-k)
    assert period(FIRST)==(1072,1072) and period(LAST)==(1072,1265)
    assert all(1072<=period(k)[0]<=period(k)[1]<=1265 for k in range(FIRST,LAST+1))
    return dict(first=FIRST,through=LAST,minPeriod=1072,maxPeriod=1265,exitRates=MAX+1)


RATES = (0,298,299,300,614,987,7948,7949,14938,14939)


def seed(img,r,offset):
    cpu = c.seed(img,x.CASES[r%len(x.CASES)],0,offset,FIRST)
    cpu.put(0x792,r*r,4)
    cpu.put(s.B+56,r,2)
    return cpu


def check(cpu,k,r,offset,groups,cost):
    before = cpu.state()
    cpu.vector(17)
    pcs = {pc:t for pc,t,_ in cpu.trace}
    target = offset+pcs[0x2d694]+1+c.tail_period(k,r)
    long = target>=3000
    g,curve = groups[p.key('plain',long)]
    p.verify(cpu,g,curve,cost)
    limit = offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    cap = r*r+(1401-k)*D
    assert cpu.get(0x6a3,4)==min(MAX**2,cap) and cpu.get(0x6ab,2)==isqrt(min(MAX**2,cap))
    # For e=MAX reuse stays active even when the cap equals MAX squared on X1401.
    assert cpu.get(0x78f)==(r<MAX and cap<=MAX**2) and cpu.get(0x792,4)==r*r
    assert cpu.get(0x221,4)==c.tail_period(k,r)
    assert cpu.get(0x688,4)==701 and cpu.get(0x694,4)==(-4*k)%1402
    assert cpu.get(0xa4e,4)==cpu.get(0xa46,4)==1432-k and cpu.get(s.B+60,4)==1402-k
    assert before==cpu.state() and c.e.START not in pcs
    if r==987 and k==986:
        assert cpu.get(0x6a3,4)==190687269 and cpu.get(0x6ab,2)==13808
        assert cpu.get(0x78c,2)==13825 and cpu.get(0x694,4)==262 and cpu.get(0xa35,4)==0
    return set(pcs)


def validate(img,groups,cost):
    for offset in (0,1400):
        hits = set()
        for r in RATES:
            cpu = seed(img,r,offset)
            for k in range(FIRST,LAST+1):
                hits.update(check(cpu,k,r,offset,groups,cost))
        assert {0x2dd98,0x2cd68,0x2aad0,0x2ac3e,0x2ce22,0x2ca5e,0xd2c0}<=hits


def run(root,archive,sources):
    return dict(build=2995,motion=trajectory(),paths=linked(root,archive,sources),
                cases=len(RATES)*2*(LAST-FIRST+1),conditional=True,releaseProof=False,
                physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXBRAKEX',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
