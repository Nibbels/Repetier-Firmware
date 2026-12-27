#!/usr/bin/env python3
"""RF2000-X44 #2994. Conditional M400 advance from dispatch to first CLI.

Run python3 -B solo_handoff_timing.py CURRENT ZIP alongside solo_handoff.py.
Only the idle Timer1 case with zero remaining slot wait. Fresh phases, no
preexisting IRQ flags or unserved work. Full assumptions in the companion note.
"""
import hashlib
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
import solo_handoff as handoff

BOARD = handoff.BOARD
# Byte addresses and required successors when reached. Paths are intersected
# with the existing graph through onIdleTick. No bound for other Timer1 paths.
COMMON = {
    # No lease failure, machine fault or stepperWait. COMPA remains masked.
    0x93be:0x93c4, 0x93f4:0x93f6, 0x94d2:0x953c, 0x956a:0x956c,
    # No fault, braking, direct, pause or active queue entry.
    0x9640:0x966a, 0x966e:0x9672, 0x9672:0x9676, 0x967c:0x967e, 0x99a6:0x99ca,
    # Healthy and no scan, queue empty, relaxation done and no lead.
    0x1a4de:0x1a4e2, 0x1a4e6:0x1a4ea, 0x99e8:0x99ec, 0x99f0:0x99f4,
    0x99ac:0x99b0, 0x99ba:0x99bc, 0x9ac0:0x9a96,
    # Nominal TOP 3000, no earlier correction retry.
    0x95d2:0x95de, 0x95e8:0x95f6,
}
READY = {0x1a4ee:0x1a4f2, 0x99f8:0x99fa}
FINISHED = {0x1a3b8:0x1a3ba, 0x9a40:0x9a42}
CASES = {
    # Z homed. Either awake with zero pending, or asleep with no wake request.
    'settled': FINISHED | {0x1a51a:0x1a51c, 0x1a52a:0x1a52c, 0x1a532:0x1a53e},
    # Only the first T1 performs one last eligible physical correction.
    'last': READY | FINISHED | {0x1a51a:0x1a552},
    # Stable travel limit, awake. Every reached limit query answers true.
    'limited': READY | {0x1a51a:0x1a552, 0x1a5da:0x1a5dc, 0x9a92:0x9a94, 0x1a42e:0x1a430},
}


def timer_prices(z, cfgdir, irq):
    assert hashlib.sha256(b''.join(p.name.encode()+bytes(1)+hashlib.sha256(p.read_bytes()).digest()
                                   for p in sorted(cfgdir.glob('*.py')))).hexdigest() == (
        '51f78cca77d70ab3104e75bf91e96f40e9532a3599cf2909e1db2932b7356e3d')
    sys.path.insert(0,str(cfgdir))
    cfg = runpy.run_path(str(cfgdir/'irq-mask-cfg.py'))
    from pwm_sample_state import edge_cycles
    original = cfg['admission_blocked_states']
    result = {}

    def inspect_timer(g, ins):
        root = next(iter(g))
        if not result and root[0] == 0x9376:
            assert len(g)==38254
            idle, = [v for v in g if v[0]==0x99b4]
            t = g.subgraph(nx.ancestors(g,idle) | nx.descendants(g,idle) | {idle})
            assert len(t)==1519 and nx.is_directed_acyclic_graph(t)
            end, = [v for v in t if v[0]==0x945e]
            assert ins[end[0]][1]=='reti'
            for name, local in CASES.items():
                required = COMMON | local
                sub = nx.subgraph_view(t,filter_edge=lambda u,v: required.get(u[0],v[0])==v[0])
                graph = sub.subgraph((nx.descendants(sub,root)|{root}) & (nx.ancestors(sub,end)|{end}))
                assert required.keys() <= {v[0] for v in graph}
                assert {v[0] for v in graph if graph.in_degree(v)==0}=={root[0]}
                # Separate entry and tail walks. Do not subtract upper bounds.
                before, after = {root:10}, {end:5}
                def cost(u,v):
                    return edge_cycles(ins,cfg['cost'],cfg['target'],u,v)
                order = list(nx.topological_sort(graph))
                for v in order[1:]:
                    before[v] = max(before[u]+cost(u,v) for u in graph.pred[v])
                for u in reversed(order[:-1]):
                    after[u] = max(after[v]+cost(u,v) for v in graph.succ[u])
                assert before[end]+5 == after[root]+10
                temp, = [v for v in graph if v[0]==0x954e]
                sample, = [v for v in graph if v[0]==0x95f8]
                assert all(not v[-1] for v in nx.ancestors(graph,temp) | nx.descendants(graph,sample))
                assert after[sample] == 115 < 128 and before[temp]+2 == 165
                for point in (temp, sample):
                    assert not nx.has_path(nx.subgraph_view(graph,filter_node=lambda u:u!=point),root,end)
                result[name] = dict(own=before[end]+5, temporaryTop=before[temp]+2,
                                    sampleThroughReti=after[sample], states=len(graph))
        return original(g,ins)

    with patch.dict(original.__globals__, admission_blocked_states=inspect_timer):
        fresh = cfg['inventory'](z, BOARD, constant_pwm=True)
    for k in ('selfMask','states'):
        assert fresh[17][k] == irq['17'][k]
    assert fresh[22]['eventCostDiagnostic']==irq['22']['eventCostDiagnostic']
    assert [result[k]['own'] for k in CASES] == [757,989,1098]
    return result


def compare_prices(img, irq):
    # Reuse the linked event classes after a complete recomputation.
    assert set(irq)=={'17','21','22','23','25','26','32'}
    for n,cost in [('22',1567),('23',87),('25',86),('26',90)]:
        row=irq[n]
        assert row['ownCpuBodyCycles']+10==cost
        assert not row['interruptOpenSites'] and not row['unresolvedOwnCpuCycles']
    p = irq['22']['eventCostDiagnostic']
    phase = p['phaseAndRearmDiagnostic']
    assert set(phase['excludedEventCombination'])=={'keyScan','heaterFrame'}
    assert phase['compareSpacingCycles']==4096 and phase['visibleFlagToNextEqualityCycles']==4032
    assert phase['bodyThroughOcr0bWriteUpperCycles']==102
    rows = [r for r in p['pathClasses'] if not set(phase['excludedEventCombination'])<=set(r['events'])]
    assert max(r['bodyCycles'] for r in rows)==phase['phaseRestrictedPeakBodyCycles']==1392
    assert max(r['bodyCycles'] for r in rows if 'adcPublication' not in r['events'])==680
    # ADC count resets on publication and advances by at most one per B.
    assert p['eventSites']['adcPublication']=='0x8ebe'
    assert {pc for pc,(_,op,args,_) in img.code.items() if op=='sts' and args[0]=='0x04CD'} == {
        0x8ebe,0x9106,0x35ea2}
    for pc,op,args in [
        (0x8df2,'lds',('r24','0x04CD')), (0x8df6,'subi',('r24','0xFF')),
        (0x8df8,'cpi',('r24','0x20')), (0x8dfa,'brcc',('.+2',)),
        (0x8dfc,'rjmp',('.+768',)), (0x8ebe,'sts',('0x04CD','r1')), (0x9106,'sts',('0x04CD','r24')),
        (0x8ca4,'in',('r24','0x28')), (0x8ca6,'subi',('r24','0xC0')), (0x8ca8,'out',('0x28','r24')),
        # Temporary TOP 61000, nominal 3000, clamp from TCNT1 + 128.
        (0x9546,'ldi',('r24','0x48')), (0x9548,'ldi',('r25','0xEE')), (0x954e,'sts',('0x0088','r24')),
        (0x9a96,'ldi',('r19','0xB8')), (0x9a9a,'ldi',('r19','0x0B')),
        (0x95f8,'lds',('r24','0x0084')), (0x9600,'subi',('r24','0x80')), (0x9602,'sbci',('r25','0xFF')),
        (0x9608,'brcc',('.+2',)), (0x9610,'sts',('0x0088','r24'))]:
        assert img.code[pc][1:3]==(op,args), hex(pc)
    return dict(pwm=1402,nonPublication=690,throughRearm=112,overflow=87,rx=86,tx=90)


def exercise(img, timers):
    class Cpu(handoff.Cpu):
        def read(self, address):
            if address==0x84:
                # Coherent sample, selected timer at counter zero.
                self.put(0x84,self.cy,2)
            return super().read(address)

    template = Cpu(img).command(400).trace[:115]
    assert template[-3:]==[(0x24b08,177,1),(0x24b0c,179,1),(0x24b0e,180,1)]
    assert [pc for pc,_,flag in template if not flag]==[0x5d90,0x5d92]
    assert all(img.code[p][1] not in ('sei','out') for p,_,_ in template[-5:])
    count=0
    # Interrupt the real dispatch at every ordinary, open prefix boundary.
    # Include the IN-to-CLI boundary. Exclude the stack pointer update.
    for name,pending,ready,z in [('settled',0,0,1000),('settled',0,4,1000),
                                ('last',1,4,1000),('last',-1,4,1000),
                                ('limited',-1,4,-1664)]:
        for index,(start,elapsed,flag) in enumerate(template):
            if not index or not flag or 41<=elapsed<=46:
                continue
            c=Cpu(img)
            c.mem[0x673]=ready
            c.mem[0x100]=c.mem[0x26]=255
            c.put(0x88,3000,2)
            c.put(0x208,51017,4)
            c.put(0x46a,pending,4)
            c.put(0x45e,z,4)
            c.setpair(24,0x2000)
            c.put(0x2006,400,2)
            c.execute(0x5d60,stop=(start,))
            assert c.cy==elapsed and c.flag(7)
            saved=bytes(c.r), c.sreg
            c.vector(17)
            assert saved==(bytes(c.r),c.sreg)
            edges=[level for axis,level,_ in c.edges if axis=='Z']
            assert edges==([1,0] if name=='last' else [])
            assert c.get(0x46e,4,True)==(pending if name=='last' else 0)
            assert c.cy<=timers[name]['own'] and c.get(0x88,2)==3000 and not c.get(0x4ff,4)
            assert c.state()==(-1,0,0,0,1,0,5)
            branches=COMMON|CASES[name]
            path=[p for p,_,_ in c.trace]
            assert 0x99b4 in path and all(branches.get(u,v)==v for u,v in zip(path,path[1:]))
            c.trace=[]
            c.cy=elapsed
            c.stop={0x24b3a}
            try:
                c.run(start,6000)
            except handoff.Exit:
                pass
            assert c.trace[114-index]==(0x24b0e,180,1)
            assert c.trace[-1][0]==0x24b3a and c.state()==(-1,0,0,0,1,1,7)
            assert c.cy-180 <= (302 if name=='limited' else 243)
            count+=1
    # A missing or too-early correction does not entitle us to a STEP bound.
    for early in (False,True):
        c=Cpu(img)
        c.mem[0x673]=4
        c.mem[0x100]=c.mem[0x26]=255
        c.put(0x46a,1,4)
        if early:
            c.put(0x88,3000,2)
            c.put(0x208,0,4)
            c.vector(17)
            assert c.get(0x46e,4,True)==0
        c.command(400)
        assert c.state()==(-1,0,0,0,1,0,5) and not any(p==handoff.DRAIN for p,_,_ in c.trace)
    return count


def envelope(timers, other, name, serial, first=(0,0,0,0,0)):
    # First visibility offsets are independent upper-envelope inputs. 0
    # pessimistically counts a fresh arrival even at the initial boundary.
    assert name in CASES and serial in ('quiet','rx','duplex')
    assert all(0<=n<=p for n,p in zip(first,(3001,4096,16384,640,640),strict=True))
    assert name!='last' or first[0]<=176
    initial = timers[name]['own']
    subsequent = timers['settled']['own'] if name=='last' else initial
    pwm, regular = other['pwm'], other['nonPublication']
    rx = other['rx'] if serial!='quiet' else 0
    tx = other['tx'] if serial=='duplex' else 0
    # Use the sole ADC publication surcharge on the FIRST B even if the
    # publication is later. Every prefix is still dominated. Require a
    # closed bound before a third B can arrive.
    work = 180
    for _ in range(32):
        assert work<8192
        n,b,o,r,t = [max(0,1+(work-f)//p)
                     for f,p in zip(first,(3001,4096,16384,640,640))]
        demand = 180 + (initial if n else 0) + max(0,n-1)*subsequent
        demand += (pwm if b else 0)+max(0,b-1)*regular+o*other['overflow']+r*rx+t*tx
        if work==demand:
            break
        assert work<demand
        work=demand
    else:
        raise AssertionError('no bounded prefix')
    # Independent ordered-arrival scan, including simultaneous arrivals.
    requests=[]
    for f,period,head,tail in [(first[0],3001,initial,subsequent),
                               (first[1],4096,pwm,regular),(first[2],16384,87,87),
                               (first[3],640,rx,rx),(first[4],640,tx,tx)]:
        requests.extend((u, head if u==f else tail) for u in range(f,8192,period))
    elapsed = 180
    for at,cost in sorted(requests):
        if at>elapsed:
            break
        elapsed += cost
    assert elapsed==work
    return dict(toCli=work, t1=n, pwm=b, overflow=o, rx=r if rx else 0, tx=t if tx else 0,
                throughRise=work+(302 if name=='limited' else 243)+11064)


def windows(timers, other):
    # Before CLI, one lower carry plus the entire foreground prefix and
    # the T1 opening prefix suffice to commit the temporary TOP. Prior
    # T1 is already gone by RETI. The 8192-clock bootstrap window is
    # shorter than TOP=61000 and cannot wrap the final +128 clamp.
    early = 180 + other['pwm'] + max(t['temporaryTop'] for t in timers.values())
    assert early==1747 and early+1<3001
    assert 8192+128<61000
    # B can be held by the current T1 and one new T1. The next T1
    # admits it at the first gate. No further lower vectors may start.
    # This applies until CLI; if B is still pending then no second B
    # invocation can have contributed to that prefix.
    rearm=180+max(other[k] for k in ('overflow','rx','tx'))+2*max(t['own'] for t in timers.values())
    rearm+=other['throughRearm']
    assert rearm==2578 and rearm<4032
    table = {k:{load:envelope(timers,other,k,load) for load in ('quiet','rx','duplex')} for k in CASES}
    assert [[v['toCli'] for v in group.values()] for group in table.values()] == [
        [2426,2856,5457], [2658,4017,5689], [2767,5329,7941]]
    assert envelope(timers,other,'settled','quiet',(181,181,181,0,0))['toCli']==180
    assert envelope(timers,other,'settled','quiet',(180,4096,16384,0,0))['toCli']==937
    for first in ((177,0,0,0,0),(-1,0,0,0,0)):
        try:
            envelope(timers,other,'last','quiet',first)
        except AssertionError:
            continue
        raise AssertionError('inadmissible phase accepted')
    return dict(temporaryTopFromFlag=early, ocr0bRearmThroughPrefix=rearm, upper=table)


def main(source,archive):
    if not __debug__:
        raise SystemExit('assertions required')
    with archive.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==handoff.DIGEST
    with ZipFile(archive) as z:
        info=json.loads(z.read('summary.json'))
        assert info['sha']=='92c853c816a87ebafe1fb12def40e025cdf3eb31'
        assert info['host_requested'] and not info['failures']
        assert hashlib.sha256(z.read(BOARD+'/build/Repetier.ino.elf')).hexdigest()==handoff.ELF
        img=handoff.cold_boot.linked.Image(archive,BOARD)
        irq=json.loads(z.read('task0032/irq-cpu.json'))['boards'][BOARD]
        timers=timer_prices(z,source/'tools/task0034',irq)
        other=compare_prices(img,irq)
    counts=exercise(img,timers)
    assert counts==540
    result=windows(timers,other)
    print(json.dumps(dict(board=BOARD, build=2994, archive=handoff.DIGEST, elf=handoff.ELF,
        conditional=True,releaseProof=False,timers=timers,other=other,interruptedPrefixes=counts,
        negative=['missingT1','immatureCorrection','latePhase','invalidPhase'],
        conditions=['solo_handoff held reverse singleton with steady ownership and no terminal faults',
                    'first instruction of dispatchMachine on the specified M400 path, no old enabled flag',
                    'T1 TOP=3000, no slot remainder or queue owner, E compare masked until drain',
                    'homed Z settled, last eligible +/-1 pulse or stable negative travel limit',
                    'last requires awake Z, epoch age >=51017 and first T1 visible by +176',
                    'steady PWM timer and ADC ownership, valid shared timer clocks and AVR ABI',
                    'optional serial streams bounded by one fresh request per 640 cycles each',
                    'throughRise also requires the separate solo_handoff post-CLI assumptions'],
        **result),sort_keys=True,indent=2))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
