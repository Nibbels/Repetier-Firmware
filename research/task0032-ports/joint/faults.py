"""X44 #2995, foreground costs and exact thresholds for twelve broad pairs.

Use the reviewed solo_auto checkpoint. No conditions on fault origin, duties,
or a shorter Timer1 tail are applied to the unconditional RX frontier.
"""
from contextlib import redirect_stdout
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_run as run

entry, heat = run.entry, run.heat
fault, revoke = entry.fault, entry.revoke
SET, MOTION, BEFORE, STOP, PRESSURE = 0x1168a,0x246d0,0x27810,0x27812,0x33072
TAIL = {0xe7f6:505, 0xe802:499, 0xec26:625, 0x28454:550, 0x2d216:386}
PAIRS = ({(pc,p) for pc in TAIL for p in (SET,STOP) if pc!=0x2d216 or p==STOP}
         | {(0xec26,p) for p in (MOTION,BEFORE,PRESSURE)})
CALLERS = {0x711a:0,0x115f0:0,0x363fa:1,0xbf26:2,0xbfac:2}
CATEGORIES = ('transport','diagnostic','heatWait')


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert op(0x33086)==('sts','0x06cc, r1')
    for p,x in CALLERS.items():
        assert op(p-2)==('ldi',f'r24, 0x{x:02x}') and op(p)==('call','0x2780a')
    assert [op(p) for p in (0x2780a,0x2780c,0x2780e,BEFORE,STOP,0x27814,0x27816,
                             0x27818,0x2781c,0x2781e,0x27820,0x27822)]==[
        ('push','r28'),('push','r29'),('mov','r29, r24'),('in','r28, 0x3f'),
        ('cli',''),('cpi','r24, 0x02'),('breq','.+56'),('lds','r25, 0x0aa2'),
        ('cpi','r29, 0x01'),('breq','.+80'),('cpi','r29, 0x02'),('breq','.+90')]
    assert [op(p) for p in (0xdbd2,0xdbd6,0xdbd8,0xdbf4,0xdbf8,0xdbfa)]==[
        ('lds','r25, 0x07ec'),('and','r25, r25'),('breq','.+26'),
        ('lds','r25, 0x07ed'),('and','r25, r25'),('breq','.+32')]
    assert [op(p) for p in (0xdb5c,0xdb5e,0xdb60,0xdb62)]==[
        ('ldi','r30, 0xec'),('ldi','r31, 0x07'),('st','z, r1'),('std','z+1, r1')]
    assert [op(p) for p in (PRESSURE,0x33078,0x33082,0x3308c,0x33120,0x33122,0x3312e)]==[
        ('cli',''),('cpse','r24, r1'),('call','0xdc98'),('call','0x1ec84'),
        ('out','0x3f, r17'),('ldi','r21, 0x00'),('call','0x20cea')]


def prices(ins,irq,g,r,c):
    """Price closed callees and count through the instruction following OUT."""
    from pwm_sample_state import edge_cycles
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x7118:'r24, 0x02',0x363f8:'r24, 0x02',
        0xbf24:'r24, 0x00',0x2780e:'r29, r25',0x27814:'r24, 0x01',0x2781e:'.+2',
        0x27820:'r28, 0x02',0xdbd8:'.+24',0xdbf4:'r25, 0x07ec',0xdb60:'z, r24',
        0x33082:'0x1ec84',0x33120:'0x3f, r18'})
    # The two shorter classes do not execute either of the helper calls
    # at 27858 and 27860. Keep all later alternatives for HeatWait.
    assert r[0x2780a]==set(CALLERS)
    assert all(c[p]==0x2780a and r[p]=={p-2} for p in CALLERS)
    for p in range(0x2780c,0x27818,2):
        assert r[p]=={p-2}
    assert r[0x27818]=={0x27816,0x27866}
    assert r[0x2781c]=={0x27818} and all(r[p]=={p-2} for p in range(0x2781e,0x27824,2))
    assert g[0x27816]=={0x27818,0x27850}
    assert g[0x2781e]=={0x27820,0x27870} and g[0x27822]=={0x27824,0x2787e}
    assert g[0xdbd8]=={0xdbda,0xdbf4} and g[0xdbfa]=={0xdbfc,0xdc1c}
    assert r[0xdbd8]=={0xdbd6} and r[0xdbd6]=={0xdbd2}
    assert r[0xdbfa]=={0xdbf8} and r[0xdbf8]=={0xdbf4}

    # The pressure stop is also outside the whole reservation lifetime.
    # solo_tx_fg_inhibit proves OCIE0A clear here, including the old T1.
    graph = (None,g,r,c)
    assert not {PRESSURE-2,PRESSURE} & revoke.live(graph)
    assert g[0x33078]=={0x3307a,0x3307c} and g[0x33120]=={0x33122}
    assert all(g[p]=={p+2} for p in range(0x33122,0x3312e,2))
    assert g[0x33082]=={0x33086} and g[0x33086]=={0x3308a} and g[0x3308a]=={0x3308c}
    op = partial(fault.dms.axes.op,ins)
    path = fault.ticket.reachable(graph,0xdc98,set())
    # No re-arm or nonzero duty publication in the paired revocations.
    assert {p for p in path if op(p)[0] in ('st','std')}=={0xdb60,0xdb62,0xdc56,0xdc5c,0xdc7c}
    assert not any(op(p)[0]=='sts' and op(p)[1].split(',')[0] in ('0x07ec','0x07ed','0x006e')
                   for p in path)
    cost = irq['cost']

    def charge(start,gates=None,sub=None,end=None):
        gates,sub = gates or {},sub or {}
        @cache
        def walk(p):
            if p==end:
                return cost(ins[p][1])
            if p in sub:
                return sub[p]
            if not g[p]:
                assert end is None and op(p)==('ret','')
                return cost('ret')
            body = charge(c[p],gates,sub) if p in c else 0
            return body+max(edge_cycles(ins,cost,irq['target'],(p,),(q,))+walk(q)
                            for q in g[p] if q==gates.get(p,q))
        return walk(start)

    # Same sensor invariant and second reset condition as solo_auto_fault.
    dms = max(charge(0x1ebce,{0x1ebd4:0x1ebdc}),charge(0x1ebce,{0x1ebf2:0x1ebfa}))
    off = charge(0x1ec1e,{0x1ec5c:0x1ec5e})
    assert (dms,off)==(25,52)

    def pressure(h,d,e):
        sub = {0xdc98:h,0x1ebce:d,0x1ec1e:e}
        return charge(PRESSURE,{0x33078:0x3307c},sub,0x33122)

    assert pressure(304,27,55)==610
    assert [cost(ins[p][1]) for p in range(0x33124,0x33130,2)]==[1,1,1,1,1,5]

    def by_reason(h):
        sub = {0xdc98:h,0x1ebce:dms}
        calls = {0x2b444:charge(0x2b444,sub=sub),
                 0x246ba:charge(0x246ba,sub=sub|{0x1ec1e:off}),
                 0x27732:charge(0x27732,sub=sub),
                 0x1e684:charge(0x1e684),0x7146:charge(0x7146),0x27868:0}
        settings=charge(SET,{0x11694:0x11696,0x1169c:0x1169e},calls,0x116b2)
        motion=charge(MOTION,{0x246da:0x246dc,0x246e2:0x246f0},calls,0x246ec)
        def stop(gates):
            return charge(STOP,gates|{0x27836:0x27838},calls,0x27846)
        stops = [stop({0x27816:0x27818,0x2781e:0x27820,0x27822:0x27824}),
                 stop({0x27816:0x27818,0x2781e:0x27870}),stop({0x27816:0x27850})]
        assert max(stops)==stop({})
        return dict(settings=settings,motion=motion,pressure=pressure(h,dms,off),
                    **dict(zip(CATEGORIES,stops,strict=True)))

    def heater(gates):
        body = revoke.solve(ins,irq,g|gates,c,0xdc9c,tight=True,recent=False)
        return charge(0xdc98,sub={0xdc9c:body+cost('ret')})

    hot,bed = {0xdbd8:{0xdbf4}},{0xdbfa:{0xdc1c}}
    heaters = {k:heater(gates) for k,gates in [('any',{}),('hotendZero',hot),
                                             ('bedZero',bed),('bothZero',hot|bed)]}
    assert list(heaters.values())==[296,284,255,231]
    result = {k:by_reason(h) for k,h in heaters.items()}
    assert list(result['any'].values())==[712,589,597,718,719,795],result
    return result


def ceiling(p,fees,origin):
    if p in (BEFORE,STOP):
        return max(fees[k] for k in CATEGORIES if k!='heatWait' or origin=='all')
    return fees[{SET:'settings',MOTION:'motion',PRESSURE:'pressure'}[p]]


def thresholds(case,split,charges,z15,evaluate):
    """Check both sides of each integral boundary, including the no-cut path."""
    _,tx,first,pairs,table = case[:5]
    assert first==1 and tx in (74,84)
    front = run.frontier
    ceilings,failures,tail_limits = {},{},{}
    for key in sorted(PAIRS):
        pc,p = key
        phase = pairs[key]
        assert phase.bit_count()==10196 and phase==front.chain.COMMON
        old = TAIL[pc]-7*(z15 and pc==0xec26)
        assert case[10][pc]=={0:old}
        i = int(p==BEFORE)
        full = tuple(table[p])
        if p==PRESSURE:
            assert full==(597,598,599,600,601,602,607)
        else:
            assert full[i]==i+ceiling(p,charges['any'],'all')
        # CLI permits the first RX at tx+old+F1, then 33 to UDR.
        # With one IN first, avoid the first visible B at 1532 at
        # selection two. All later choices are checked separately.
        joint = (1532-1-82-1 if i else 1280-1-33)-tx
        limit = joint-old
        def trial(value,tail=old):
            assert 0<tail<=old and value+i<=full[i]
            row = full[:i]+tuple(x-full[i]+i+value for x in full[i:])
            assert all(x<=y<=z for x,y,z in zip(heat.PROOF['off'][0][p],row,full,strict=True))
            model = (*case[:4],{p:row},*case[5:10],{pc:{0:tail}},*case[11:])
            return independent(evaluate,model,key,split,verify=True)
        for value in (limit,limit+1):
            rect = trial(value)
            if value==limit:
                ceilings[key] = front.sufficient(front.corners(rect))
                assert front.covered(rect,1100,1)
            else:
                assert rect[front.LIMIT,front.LIMIT].bit_count()==(4 if i else 10196)
        # Dual bound: keep the actual F1 and restrict T1 only. Old
        # and foreground are both retained on the no-cut graph.
        original = ceiling(p,charges['any'],'all')
        assert 0<joint-original<old
        assert front.covered(trial(original,joint-original),1100,1)
        assert not front.covered(trial(original,joint-original+1),front.LIMIT,front.LIMIT)
        tail_limits[key] = (old,limit,joint-original)
        failures[key] = trial(original).get((front.LIMIT,front.LIMIT),0).bit_count()
        assert failures[key]>0
    # The longest no-cut or accepted path for each class is checked
    # at F1=limit. Raising it by one already fails in this abstraction
    # even with both extra timers barred. Every smaller F1 is dominated.
    def remaining(duty,origin):
        return [[hex(pc),hex(p)] for (pc,p),(_,limit,_) in tail_limits.items()
                if ceiling(p,charges[duty],origin)>limit]
    classes = {duty:{origin:remaining(duty,origin) for origin in ('all','nonHeatWait')}
               for duty in charges}
    assert len(classes['any']['all'])==12 and len(classes['any']['nonHeatWait'])==10
    assert classes['bothZero']['nonHeatWait']==[
        [hex(pc),hex(p)] for pc in (0xec26,0x28454) for p in (SET,STOP)]
    return dict(tx=tx,conditionalZ15=z15,
                bounds=[[hex(pc),hex(p),*values,failures[pc,p],ceilings[pc,p]]
                        for (pc,p),values in tail_limits.items()],
                unresolved=classes)


def branches(irq,archive):
    """Repeat solo_tx_slots on the same linked Timer1 graph."""
    from zipfile import ZipFile
    import solo_tx_slots as slots
    found = []
    def inspect(g,start,ins):
        original = irq['timer1_exclusion'](g,start,ins)
        assert start[0]==0xe5ba
        choices = slots.bounds(g,start,ins,irq,unrestricted=True)
        caps = {0xe7f6:'settled',0xe802:'settled',0x28454:'after_warmup',
                0xec26:'ordinary',0x2d216:'no_z_retry'}
        ends = {pc:choices[k][pc][1] for pc,k in caps.items()}
        assert all(set(v)=={0} for v in ends.values())
        assert choices['dispatch'][0xec26][1]=={0:522}
        found.append({pc:v[0] for pc,v in ends.items()})
        return original
    with ZipFile(archive) as z, patch.dict(irq['inventory'].__globals__,timer1_exclusion=inspect):
        irq['inventory'](z,slots.axes.phase.BOARD,constant_pwm=True)
    tails, = found
    assert tails=={0xe7f6:230,0xe802:224,0x28454:281,0xec26:364,0x2d216:285}
    return tails


def independent(evaluate,case,key,split,*,verify=False):
    # Replacing a tail by an independent smaller bound need not retain
    # a *joint* old/new timer saving. Drop that saving for this test.
    with patch.object(run.frontier.cost,'transition',lambda pc,p:None):
        return evaluate(case,key,split,verify=verify)


class Proof:
    def __init__(self,fees,tails,baseline):
        self.fees,self.tails,self.baseline = fees,tails,baseline

    def restrict(self,case):
        # The previous pressure bound contains both optional matches,
        # a 27-clock sensor revoke and a possible E restart.
        if PRESSURE not in case[4]:
            assert all(p!=PRESSURE for pc,p in case[3])
            return case
        assert case[0]=='broad' and PRESSURE not in case[5]
        table = case[4].copy()
        row = tuple(table[PRESSURE])
        assert row==(610,611,612,613,614,615,620)
        table[PRESSURE] = tuple(x-row[0]+self.fees['any']['pressure'] for x in row)
        return (*case[:4],table,*case[5:])

    def operating(self,case):
        # Narrow only the twelve pairs, never reuse their shorter tails
        # on other pairs without checking the shared transition saving.
        pairs = {k:v for k,v in case[3].items() if k in PAIRS}
        ends = {pc:{0:self.tails[pc]} for pc,p in pairs}
        for pc in ends:
            assert set(case[10][pc])=={0} and ends[pc][0]<=case[10][pc][0]
        return (*case[:3],pairs,*case[4:10],ends,*case[11:])

    def operating_rectangles(self,case,key,split,*,verify=False,evaluate=heat.rectangles):
        pc,p = key
        assert key in PAIRS and case[10][pc]=={0:self.tails[pc]}
        return independent(evaluate,case,key,split,verify=verify)

    def check(self,case,split,evaluate=heat.rectangles):
        assert case[0]=='broad' and case[2]==1
        z15 = case[10][0xec26]=={0:618}
        result = thresholds(case,split,self.fees,z15,evaluate)
        branch = self.operating(case)
        assert set(branch[3])==PAIRS
        selections = {}
        for key in sorted(PAIRS):
            data = self.operating_rectangles(branch,key,split,verify=True,evaluate=evaluate)
            assert run.frontier.covered(data,case[1]+366,1)
            if data:
                selections[key] = run.frontier.sufficient(run.frontier.corners(data))
        result['operating'] = [[hex(pc),hex(p),v] for (pc,p),v in selections.items()]
        return result


def prepare(archive,root):
    if not __debug__:
        raise RuntimeError('Assertions required')
    # Re-run the predecessor and extend the same linked graph.
    original = fault.check_graph
    extra = []
    def combined(*args):
        proof = original(*args)
        extra.append((prices(*args),args[1]))
        return proof
    with patch.object(fault,'check_graph',combined):
        base = entry.prepare(archive,root)
    (fees,irq), = extra
    with redirect_stdout(sys.stderr):
        tails = branches(irq,archive)
    return Proof(fees,tails,base.fault)


def verify(cases,split,archive,root):
    proof = prepare(archive,root)
    models = []
    for tx in (84,74):
        case = proof.restrict(proof.baseline.restrict(cases['broad',tx,1]))
        for z15 in (False,True):
            result = proof.check(run.z_clocks(case) if z15 else case,split)
            assert result['operating']==[['0xec26','0x27810',((366+tx,1),)]]
            models.append(result)
    return dict(conditional=True,releaseProof=False,prices=proof.fees,models=models)


def main(root,observer,archive,directory):
    if not __debug__:
        raise RuntimeError('Assertions required')
    with redirect_stdout(sys.stderr):
        cases,split,_,_ = run.cache.prepare(root,observer,archive,directory)
    print(json.dumps(verify(cases,split,archive,root),sort_keys=True))


if __name__=='__main__':
    main(*(Path(s).resolve() for s in sys.argv[1:]))
