"""Check linked RF2000-X44 #2995 Solo ramp grouping limits. No candidate firmware.

Use a clean #2995 checkout, official Arduino ZIP, booking.json and the three
solo_ramp.py traces. See solo_group_floor.md for all conditional assumptions.
"""
from collections import Counter
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

import edge_floor as edge
import solo_ramp_check as ramp

N, P = 2070, 1072
Q, M, L, X = 0x313ca, 0x2d1f8, 0x2d212, 0x2d660
RATE, ADD, BACK, TOP = 0x2d9c0, 0x2dc54, 0xe8d0, 0xe916


def graph(root, archive):
    ramp.linked(archive)
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root).strip()
    assert git('rev-parse', 'HEAD').decode() == ramp.entry.COMMIT
    assert not git('status', '--porcelain', '--', 'Repetier', 'tools')
    sys.path[:0] = [str(root/'tools'/d) for d in ('task0034', 'task0032')]
    irq = runpy.run_path(str(root/'tools/task0034/irq-mask-cfg.py'))
    sizes = {38254:17, 224:21, 17013:22, 45:23}
    board = ramp.entry.BOARD
    result = {}

    def inspect(g, ins):
        v = sizes.get(len(g))
        if v is None or v in result:
            return irq['admission_blocked_states'](g, ins)
        start, = (u for u in g if not g.in_degree(u))
        vector = ins[4*v]
        assert vector[1] == 'jmp' and irq['target'](vector[2]) == start[0]

        def at(pc):
            return [u for u in g if u[0] == pc]

        def shortest(a, b, force=None):
            # Minima on separate pieces may use incompatible contexts.
            # This relaxation only decreases the sum.
            d = edge.distances(g, ins, at(a), force or {})
            if b is None:
                return min(t+5 for u,t in d.items() if ins[u[0]][1]=='reti')
            return min(t for u,t in d.items() if u[0]==b)

        if v == 17:
            sites = {}
            plain, wet, post = edge.check(z, board, irq, g, start, ins,
                                          landmarks=sites, triple=True)
            assert sites['rise']+2 == X
            # SEI at L is after the fixed prologue. Follow the active
            # queued tail jump. There is only one entry to performMove<1>.
            assert [ins[L+i][1] for i in (0,2,4)] == ['sei','nop','cli']
            assert {a[0] for n in at(M) for a in g.pred[n]} == {0x31510}
            # Exact cost for every successful dispatch to L. Walk
            # predecessors back to Q. Disallow alternate entries or loops.
            def costs(node, seen):
                if node[0] == Q:
                    return {0}
                assert node not in seen and g.in_degree(node)
                return {t+edge.clocks(ins, a[0],node[0])
                        for a in g.pred[node] for t in costs(a,seen|{node})}
            assert all(costs(node,set())=={73} for node in at(L))
            legs = [shortest(a,b) for a,b in
                    ((Q,M),(M,L),(RATE,ADD),(ADD,BACK),(BACK,TOP),(TOP,None))]
            result[v] = [legs, plain[0], wet[0], post[0],
                         shortest(L,X), shortest(L,X,sites['direction'])]
        else:
            # Model selection takes five cycles followed by JMP (three).
            def through(pc):
                return 8 + shortest(start[0],pc) + shortest(pc,None)
            if v == 21:
                assert ins[0xda44][1]=='sbi'
                result[v] = through(0xda44)
            elif v == 22:
                result[v] = [8+shortest(start[0],None), through(0xe14a)]
            else:
                result[v] = 8+shortest(start[0],None)
        return irq['admission_blocked_states'](g, ins)

    with ZipFile(archive) as z, patch.dict(irq['inventory'].__globals__,
                                           admission_blocked_states=inspect):
        audit = irq['inventory'](z, board, constant_pwm=True)
        assert all(audit[v]['states']==size for size,v in sizes.items())
        pwm = audit[22]['eventCostDiagnostic']
        assert pwm['eventSites']['keyScan']=='0xe14a'
        assert pwm['phaseAndRearmDiagnostic']['counterKeyTest']=='0xe146'
    assert result == {17:[[48,25,11,35,27,78],383,471,27,124,212],
                      21:195, 22:[232,301], 23:80}, result
    return result


def ledger(d, name, timing):
    measured = ramp.examine(d, name, timing)
    clock = ramp.Clock(d['rows'])
    x = [t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    assert all(p==X for t,a,s,r,p,n in d['pulses'] if x[488]<=t<=x[2558] and a==0 and r)
    x = x[488:2559]
    first = clock.irq(x[0])
    rows = [{} for t in x]

    def record(t, key):
        if clock.begin[first] <= t < clock.calls[first+N][-1]:
            row = rows[clock.irq(t)-first]
            assert key not in row
            row[key] = t

    for t,p,value,v,depth in d['sample']:
        if p in (Q, 0x312a8, RATE, 0x2cf98, 0x2cc84):
            record(t,p)
    for t,p,value in d['tops']:
        if p==TOP:
            record(t,p)
    for t,a,s,r,p,n in d['pulses']:
        if a==2 and r:
            record(t,'Z')
    for t,p,*_ in d['eLog']['writes']:
        if p==0x2d454:
            record(t,'E')

    wet = name!='dry'
    for k,(t,row) in enumerate(zip(x,rows,strict=True)):
        due,s,e = clock.calls[first+k]
        assert s<t<e and (not k or due>=x[k-1]+P)
        split = name=='split' and k==1523-488
        assert (RATE in row)==(not split) and (0x2cf98 in row)==split
        q,adv,rate,top = (row[p] for p in (Q, 0x312a8, 0x2cf98 if split else RATE, TOP))
        assert s<q<t<adv<rate<top<e
        assert 'E' not in row or q<row['E']<t
        assert 'Z' not in row or t<row['Z']<adv
        if k==N:
            break
        assert (0x2cc84 in row)==(split or k==0)
        if 0x2cc84 in row:
            assert adv<row[0x2cc84]<rate
        pieces = [(s,q),(q,t),(t,adv),(adv,rate),(rate,top),(top,e)]
        head,pre,z,post,out,tail = (clock.own(a,b) for a,b in pieces)
        assert head in (265,267) and (out,tail)==(73+5*split,78)
        assert pre == 197+128*wet+130*('E' in row)
        assert z in ((982,) if split else (500,512) if 'Z' in row else (217,))
        if k==0:
            assert post==dict(dry=430,wet=510,split=483)[name]
        elif split:
            assert post==1295
        else:
            assert post in (dict(dry=(191,),wet=(271,),split=(271,292))[name])
        row['price'] = (head,pre,z,post,out,tail)

    visits = [row['price'] for row in rows[:-1]]
    assert sum(map(sum, visits))==measured['plateau']['own']
    assert Counter(z for h,p,z,w,o,t in visits)==Counter(
        {217:2066-(name=='split'),500:3,512:1,982:int(name=='split')})
    assert sum(w==292 for h,p,z,w,o,t in visits)==489*(name=='split')
    assert sum('E' in row for row in rows[1:])==153*wet
    assert 'E' not in rows[0] and ('E' in rows[-1])==wet
    if wet:
        leads = [(t,arg) for t,p,arg,i,k in d['eLog']['entries'] if p==0x2ee78 and k==17]
        assert [arg for t,arg in leads if t<=x[0]][-1]==21
        assert {arg for t,arg in leads if x[0]<t<=x[-1]}=={21}
        assert Counter(s for t,s,r,pc in d['extruder'] if x[0]<t<x[-1] and r)=={1:152}
    return [dict(sorted(Counter(col).items())) for col in zip(*visits)]


def bounds(name, proof):
    wet = name!='dry'
    split = int(name=='split')
    legs, dry_in, wet_in, anchor, dry_loop, wet_loop = proof[17]
    enter, inner = (wet_in,wet_loop) if wet else (dry_in,dry_loop)
    # A full split interval is free in the anchor argument, even if it
    # spans a dispatch. This covers either phase at both window edges.
    budget = N*P
    b = budget//4096-2
    o = budget//16384-2
    keys = 2*(b//4)+max(0,b%4-2)
    assert (b,o,keys)==(539,133,269)
    base, key = proof[22]
    service = (b-keys)*base + keys*key + o*proof[23] + wet*150*proof[21]
    # Only ordinary work is charged. Z and the long split path really
    # occur in the ledger but any extra time is free in this test.
    one = (1229 if wet else 1021)
    outer = 265 + sum(legs[-2:])
    edges = [outer, outer+legs[0], outer+sum(legs[:2])+legs[3]]
    assert edges==[370,418,478]
    data = {}
    for g in range(1,5):
        cuts = N//g
        cycles = (N-split)*(P+anchor+inner) + (cuts-split)*(enter-inner)
        slack = [budget-service-(N*(one-edge)+cuts*edge+wet*153*130) for edge in edges]
        data[g] = dict(cuts=cuts, anchored=cycles,
                       speed=round(16000000*N/152.38/cycles,2),
                       slack=slack, gapLoss=cuts*max(0,one-P))
        assert cycles>budget
    assert [v['slack'][-1]>0 for v in data.values()]==[False,not wet,True,True]
    assert [v['slack'][0]>0 for v in data.values()]==[False,not wet,not wet,True]
    return dict(timer0=service, groups=data)


def main(root, archive, booking, folder):
    proof = graph(root, archive)
    ramp.demand.endpoint.terms(booking)
    timing = json.loads(booking.read_text())['timing']
    results = {}
    for name in ('dry','wet','split'):
        d = json.loads((folder/(name+'.json')).read_text())
        results[name] = dict(own=ledger(d,name,timing), **bounds(name, proof))
    print(json.dumps(dict(board=ramp.entry.BOARD, build=2995, costs=proof,
                          cases=results, releaseProof=False), indent=2))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply CURRENT ZIP2995 booking.json folder-with-three-traces')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
