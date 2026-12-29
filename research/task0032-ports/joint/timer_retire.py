"""X44 #2995, one queue retirement before the two heater reversals.

Run linked alongside the earlier joint checks on the solo_tx_phase graph.
"""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_null as retire
from joint import timer_warm

CALL = 0x2ca4e
CLI = {0xf08c:447,0x2b4f8:451}


def foreground(ins,irq):
    """Check all direct accesses until the first opening, including callees."""
    op = partial(retire.axes.op,ins)
    for pc in CLI:
        assert [op(pc+i) for i in (0,12,16,18)]==[
            ('cli',''),('call','0x2b444'),('out','0x3f, '+('r29' if pc==0xf08c else 'r14')),
            ('call','0x2b4ca')]
        seen,todo = set(),[(pc,())]
        while todo:
            p,s = todo.pop()
            if (p,s) in seen:
                continue
            seen.add((p,s))
            if p==pc+18:
                assert not s
                continue
            size,code,arg = ins[p]
            assert code not in ('sei','reti','ijmp','eijmp','icall','eicall','rcall')
            if code=='sts':
                assert int(op(p)[1].split(',')[0],16) not in {
                    0x20c,0x6f,0x36,0x84,0x85,0x88,0x89,*range(0x4ff,0x503)}
            if code in ('out','sbi','cbi'):
                assert not op(p)[1].startswith('0x16,')
            q=p+size
            if code=='call':
                todo.append((irq['target'](arg),s+(q,)))
            elif code=='ret':
                todo.append((s[-1],s[:-1]))
            elif code in ('rjmp','jmp'):
                todo.append((irq['target'](arg),s))
            else:
                todo.append((q,s))
                if code.startswith('br'):
                    todo.append((irq['target'](arg),s))
                elif code in irq['SKIP']:
                    todo.append((q+ins[q][0],s))
        assert (pc+18,()) in seen


def linked(g,start,ins,irq,*args):
    if not __debug__:
        raise RuntimeError('Assertions required')
    from pwm_sample_state import edge_cycles
    op = partial(retire.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    foreground(ins,irq)
    gates = retire.axes.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    # Replay the repeated test on the full graph, with both outcomes
    # of the queue-empty test still present.
    retire.repeated(h,start,ins,irq)
    retire.previous_wait(h,start,ins)
    retire.slots.slots.z.nested(ins,irq)
    origins = {u for u in h if u[0]==CALL and u[-1]}
    assert {u[1] for u in origins}=={(0xe8d0,p) for p in (0x2d0ae,0x2d194,0x2d23a)}
    failure = retire.node(h,0x2d236)
    last = retire.node(h,0xe6a2)
    for u in origins:
        v, = h[u]
        assert cost(u,v)==5 and v not in blocked and v[0]==0x28454
        if 0x2d23a in u[1]:
            assert not nx.has_path(nx.restricted_view(h,[failure],[]),start,u)
        if 0x2d194 in u[1]:
            assert nx.shortest_path_length(h,v,last,weight=lambda a,b,d:int(b not in blocked))>=7

    point, = [u for u in origins if 0x2d0ae in u[1]]
    branch = nx.subgraph_view(h,filter_edge=lambda u,v:u[0]!=0xe8f4 or v[0]==0xe8f8)
    tail = branch.subgraph(nx.descendants(branch,point)|{point})
    assert nx.is_directed_acyclic_graph(tail)
    assert {u for u in tail if not tail[u]}=={last}
    assert {u[0] for u in tail if u not in blocked}=={CALL,0x28454}
    assert [op(0x2d108+2*i) for i in range(4)]==[
        ('ldi',f'r{i+22}, 0x{v:02x}') for i,v in enumerate((1000).to_bytes(4,'little'))]
    assert [op(p) for p in (0xe8e4,0xe8e6,0xe8fa,0xe8fe,0xe902,0xe904,0xe906,0xe908,
                             0xe90c,0xe90e,0xe912,0xe916,0xe91a,0xe91c,0xe920)]==[
        ('movw','r12, r22'),('movw','r14, r24'),('lds','r24, 0x0084'),('lds','r25, 0x0085'),
        ('subi','r24, 0x60'),('sbci','r25, 0xff'),('cp','r24, r12'),('cpc','r25, r13'),
        ('movw','r24, r12'),('sts','0x0089, r25'),('sts','0x0088, r24'),('sbis','0x16, 1'),
        ('ldi','r24, 0x01'),('sts','0x020c, r24'),('sbis','0x16, 1')]
    assert ins[0xe90a][1]=='brcc' and irq['target'](ins[0xe90a][2])==0xe90e
    assert [op(p) for p in (0xe626,0xe62a)]==[('lds','r24, 0x020c'),('and','r24, r24')]
    assert ins[0xe62c][1]=='breq' and irq['target'](ins[0xe62c][2])==0xe6a4
    totals = {}
    for line in nx.all_simple_paths(tail,point,last):
        pcs = [u[0] for u in line]
        assert pcs[:2]==[CALL,0x28454]
        first = pcs.index(0x2d108)
        # 1000 < 3000 forces e8f8. No other instruction changes the
        # returned literal between the four LDI and the MOVW pair.
        assert pcs[first:pcs.index(0xe8e4)]==[
            *range(0x2d108,0x2d112,2),*range(0x2d04e,0x2d062,2),0xe8d0]
        assert all(ins[p][1]=='pop' and op(p)[1] not in ('r22','r23','r24','r25')
                   for p in range(0x2d04e,0x2d060,2))
        assert pcs.index(0xe8f4)<pcs.index(0xe8f8)<pcs.index(0xe916)<pcs.index(0xe920)
        mark,positive = 0xe91c in pcs,0xe924 in pcs
        assert mark==(0xe91a in pcs) and positive==(0xe92e in pcs)
        assert all(op(p)[0]!='sts' or not op(p)[1].startswith('0x020c,')
                   for p in pcs[pcs.index(0xe920):])
        clocks = sum(cost(a,b) for a,b in zip(line,line[1:]))+5
        totals[mark,positive] = max(totals.get((mark,positive),0),clocks)
    assert totals=={(False,False):268,(True,False):270,(False,True):280,(True,True):282}
    early = retire.fresh(h,start,ins,irq,blocked,cost,skip=True)
    assert early==tuple(x-42 for x in retire.PENDING)
    # A late flag implies a reset after the first flag sample, up to
    # clock skew. Charge even the entire old return after that event.
    # No peer between RETI and the first new T1 in this order.
    assert 4+282+max(CLI.values())+204<1000
    assert max(270+204,280+202,282+162)==286+204-8
    print('T1_RETIRE',totals,'releaseProof=False',flush=True)


class Proof(timer_warm.Proof):
    def timelines(self,case,key,split):
        pc,p = key
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            i,t = when
            if (pc==CALL and p in CLI and case[10][pc]=={1:286} and
                    i==1 and times[1]-t==202):
                assert times[0]==5 and t<=286+CLI[p]
                times = times[:1]+tuple(x-8 for x in times[1:])
            yield prices,times,when,slots,a,o


def compare_cases(case,split,prior,caps):
    """Reconstruct both complete old masks, then recheck the two rows."""
    from joint import recheck
    front = recheck.joint.front
    masks = {(CALL,p):case[3][CALL,p] for p in CLI}
    assert all(v==front.chain.COMMON and v.bit_count()==10196 for v in masks.values())
    assert all(case[4][p][0]==CLI[p] and p not in case[5] for p in CLI)
    assert case[10][CALL]=={1:286}
    data = (*case[:3],masks,*case[4:])
    def run(proof):
        return front.summarize(data,split,verify=True,evaluate=proof.rectangles)
    old,curve = run(timer_warm.Proof(caps))
    expected = [r for r in prior['timerBounds']['byPair']
                if r[0]==hex(CALL) and int(r[1],16) in CLI]
    assert old==masks and len(expected)==2
    assert recheck.cache.encode(curve['byPair'])==recheck.cache.encode(expected)
    after,reduced = run(Proof(caps))
    assert not after and not reduced['byPair']
    left,n = prior['open']
    pairs = [dict(pair=[hex(pc),hex(p)],oldPhases=bits.bit_count(),
                  newPhases=after.get((pc,p),0).bit_count()) for (pc,p),bits in old.items()]
    return dict(priorOpen=[left,n],open=[left-len(pairs),n-sum(x['oldPhases'] for x in pairs)],
                closed=[x['pair'] for x in pairs],pairs=pairs,oldMasksEqual=True)


def check(root,observer,archive,directory,report):
    """Read the exact joint report and RX checkpoint without updating either."""
    from joint import recheck
    import solo_tx_phase
    if not __debug__:
        raise RuntimeError('Assertions required')
    root,observer,archive,directory,report = (
        Path(p).resolve() for p in (root,observer,archive,directory,report))
    joint = recheck.joint
    data = recheck.verify(report.read_bytes(),joint.sources())
    binding = recheck.cache.inputs(root,observer,archive)
    checkpoint = directory/(recheck.cache.builds.fingerprint(binding)+'.rx')
    cases,split = recheck.cache.load(checkpoint)
    key = ('broad',84,1)
    labels = ('regular','conditionalZ15')
    rows = {tuple(r['model']):r for r in data['models']}
    assert set(rows)==set(cases)
    for model,r in rows.items():
        for label in labels:
            found = {int(p,16) for pc,p,*_ in r[label]['timerBounds']['byPair']
                     if pc==hex(CALL) and int(p,16) in CLI}
            assert found==(set(CLI) if model==key else set())
    raw = cases[key]
    assert all(raw[4][p]==(457,458,459,464,466,468,469) for p in CLI)
    old = joint.base.entry.prepare(archive,root)
    case = joint.base.entry.revoke.restrict(old.revocations,raw)
    caps = joint.timer.prepare(archive,root,observer).caps
    solo_tx_phase.run(root,archive,follow=linked)
    result = dict(model=list(key))
    for label,branch in zip(labels,(case,joint.base.z_clocks(case)),strict=True):
        result[label] = compare_cases(branch,split,rows[key][label],caps)
    assert result['regular']['open']==[315,2426066]
    assert result['conditionalZ15']['open']==[311,2394910]
    assert data==recheck.verify(report.read_bytes(),joint.sources())
    assert binding==recheck.cache.inputs(root,observer,archive)
    assert (cases,split)==recheck.cache.load(checkpoint)
    return dict(models=[result],reference=recheck.RESULT,checkpoint=recheck.cache.EXPECTED,
                source=joint.digest(Path(__file__)),jointOrderChecks=True,releaseProof=False,
                runHistory=False,physicalAcceptance=False)


if __name__=='__main__':
    if len(sys.argv)!=6 or not __debug__:
        raise SystemExit('timer_retire.py SOURCE OBSERVER 2995.zip CACHE JOINT_REPORT')
    import json
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
