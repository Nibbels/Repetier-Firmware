"""X44 #2995, TX at THIRD before the queued STEP.

Use after progress, step_retry, step_capacity, step_clock, step_terminal
and step_grant_entry. This projection covers the first waiting TX only.
"""
from functools import cache, partial, reduce
from hashlib import sha256
from operator import or_
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_adc_queue as queue
import solo_tx_strain_retry as strain
from joint import grant_clock, ready_grid, step_capacity, step_retry

s,f = ready_grid.s,ready_grid.f
THIRD = s.THIRD
SITES = (0x91e0,0x92aa,0x9338,0x93aa,0xdc9c,0xe436,0xe438,0xef26,0xf08a,0xf08c,
         0x1f414,0x277a0,0x2b4f6,0x2b4f8,0x32fe2)
DMS = {0x9338:(26,28,30,32,34,36,38),0x93aa:(44,45,49,51,53,55,57)}
CLOCK = 1780


def limits():
    """Upper bound on time from the previous selection to THIRD."""
    primary = s.B
    quiet = s.pwmprice.tighten(s.pwmprice.timer.B[1])
    assert primary==(728,837,797,797) and quiet==(582,691,651,651)
    assert (s.A,s.O,s.R)==(231,85,82)
    # A previous B and a B in the first two slots are consecutive.
    # With a warm Timer3 they cannot both consume a synchronization.
    pair = max(a[i]+b[(i+1)%4] for i in range(4)
               for a,b in ((primary,quiet),(quiet,primary)))
    assert pair==1488 and 64*4096+2*(4032+1567)<65536*256
    fixed = 4+3+198+2
    one = fixed+max(primary)+s.A+s.O
    two = fixed+pair+s.O
    assert fixed+max(primary)+s.R+s.O < one==1360 < two==CLOCK
    # At most A and R can compete on the two openings through STEP.
    # B and O are later. The second A cannot occur yet.
    thru = 84+177+s.A+s.R
    assert thru<1532<s.ready.GAP
    assert not ready_grid.COMMON & (s.phase.visible(2,1531)|s.phase.visible(4,1531))
    assert CLOCK+thru+52+4+512<3000 and CLOCK+2560+386+4<32768
    # A before the preceding instruction is the only service that
    # could defer an already eligible B to the first two openings.
    previous = s.ready.GAP-one
    first = 4096-CLOCK
    if_o = 4096+64-s.BO_AGE-(2+s.O+s.R)
    assert (previous,first,if_o)==(1110,2316,2468)
    return dict(clock=CLOCK,withA=previous,withoutA=first,overflow=if_o)


def immediate(code,ins):
    """The one intervening instruction is short and cannot restore I."""
    _,_,rev,_ = s.pwmprice.timer.timer_wait.entry.fg.graph(code)
    for p in SITES:
        assert rev[p] and ins[p][1] in ('cli','in')
        for q in rev[p]:
            assert ins[q][1] in ('in','breq','cpse','ldi','sbrc') and rev[q]
            # A CALL continuation reaches q from RET, without the
            # one-instruction deferral of RETI. No SEI or SREG write.
            assert all(ins[r][1] in ('call','rjmp','sbrs','sts','push','ldi',
                       'cpse','sbrc','brcc','eor','lds','breq') for r in rev[q])


def linked(g,start,ins,irq,archive):
    """Additional checks on the linked graph used by step_retry."""
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    timer = s.pwmprice.timer
    build = timer.builds.inspect(archive)
    assert build.info['archiveSha256']==timer.m.ARCHIVE and build.parts['elf']==timer.m.ELF
    immediate(build.flash[:build.text_size],ins)
    # The separate foreground traversal checks the DMS projection.
    # Recheck both inductive steps on this Timer1 graph.
    assert DMS.keys()<=strain.prior.ORIGINS
    strain.prior.timer(g,start,ins,irq,archive)
    assert strain.timer(g,start,ins,irq,archive)==285
    e = step_capacity.bounds()
    assert [max(e[k][0]) for k in ('zero','marked')]==[219,233]
    return dict(**limits(),sites=list(map(hex,SITES)),dms=[219,233],releaseProof=False)


def foreground(ins,labels,contexts,closed,sites,cost,target,cumulative):
    """Follow calls, including the wholly masked bodies, as in solo_tx_fg_balance."""
    op = partial(strain.dms.axes.op,ins)
    revoked = strain.prior.foreground(ins,labels,contexts,closed,sites,cost,target,cumulative)
    assert DMS.items()<=revoked.items()
    todo,seen = [strain.dms.moving.sense.SERVICE],set()
    while todo:
        key = todo.pop()
        if key not in seen:
            seen.add(key)
            todo.extend(contexts[key]['calls'].values())
    dms = {u[0][0] for key in seen for u in contexts[key]['graph']}
    assert not strain.prior.stores(ins,dms,strain.DIR|{0x168d})
    nodes = [(u[0][0],c['calls'].get(u),u[1]) for c in contexts.values() for u in c['graph']]
    result = []
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        @cache
        def body(key):
            if key not in closed:
                return set()
            c = contexts[key]
            assert all(not u[1] for u in c['graph'])
            return {u[0][0] for u in c['graph']}.union(*(body(k) for k in c['calls'].values()))
        @cache
        def walk(i,k):
            if not k and not blocked[i]:
                return set()
            p,child,_ = nodes[i]
            return {p}.union(body(child),*(walk(j,k-int(not blocked[i])) for j in edges[i]))
        paths = {q:set() for q in SITES}
        for i,(p,child,on) in enumerate(nodes):
            if on and p in SITES:
                paths[p].update(walk(i,7))
        result.append(paths)
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    paths, = result
    assert all(paths.values())
    pcs = set().union(*paths.values())
    assert len(pcs)==2084 and len(dms)==3277
    protected = {0x36,0x6f,0x80,0x81,0x82,0x84,0x85,0x88,0x89,*range(0x208,0x20d),*range(0x4ff,0x503)}
    for pc in sorted(pcs):
        name,args = op(pc)
        if name in ('out','sbi','cbi','sts'):
            address = int(args.split(',')[0],16)+(0 if name=='sts' else 32)
            assert address not in protected
    indirect = {p:op(p) for p in sorted(pcs) if ins[p][1] in ('st','std','las','lac','lat','xch')}
    assert len(indirect)==96 and sha256(str(indirect).encode()).hexdigest()==(
        '2029de394df81b05f00c419c9258d41a5abccd02efa45e20f092cb44b7c93244')
    return dict(pcs=len(pcs),indirect=len(indirect),dms=len(dms))


def crosscheck(root,archive):
    """Independently replay DMS and the first seven foreground opportunities."""
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    rows,saved = [],sys.path[:]
    def collect(*args):
        rows.append(foreground(*args))
    try:
        with patch.object(queue,'fresh',lambda *args:None),patch.object(queue,'refine',collect):
            queue.run(root,archive)
    finally:
        sys.path[:] = saved
    row, = rows
    return row


def periods(proof,case,key,split,*,clear=False):
    """Keep the possible extra A at e7ba distinct from STEP itself."""
    assert key[0]==THIRD and key[1] in SITES
    assert case[10][THIRD]=={1:561,2:563} and case[11][THIRD]==(175,177)
    assert case[8][THIRD][:2]==(619,789) and (not clear or key[1] in DMS)
    for prices,times,(i,t),slots,a,o in proof.timelines(case,key,split):
        j = 2 if times[1]==177 else 1
        assert times[0]==175 and j<=i<=7 and a==231 and o==85
        prefix = (9,177) if j==2 else (175,)
        # timer.Proof includes the four-clock joint saving. Restore
        # it exactly once from the first new Timer1 onward.
        d = times[i]-t if i<7 else 0
        assert d in (166,198) if i<7 else t==0
        if d==198:
            choices = (('marked',233,42),) if clear else (('marked',255,42),('flag',209,42))
        else:
            choices = (('zero',219,0),) if clear else (
                ('zero',271,0),('age',212,3),('long',386 if i==7 else 382,5))
            # Without another Timer1 a marked E can still take the
            # entire old tail. The long row above already covers 255.
            if clear and i==7:
                choices = (('marked',233,0),)
        for kind,old,saving in choices:
            drop = 386-old
            when = (i,t-drop if i<7 else 0)
            curve = prefix+tuple(x-drop+(4-saving if k>=i else 0)
                                 for k,x in enumerate(times) if k>=j)
            yield kind,(prices,curve,when,slots,a,o)


def requirements(proof,case,key,split,*,clock=CLOCK,verify=True):
    """Bad (A,T1) rectangles before intersecting the previous-service cases."""
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    assert 0<=clock and clock+84+177+s.A+s.R+52+4+512<3000
    p = key[1]
    result = {}
    if p in DMS:
        # Revoked at entry or before the next test. Keep the original
        # Timer1 prices in this case, even with a nominal Z step due.
        assert tuple(case[5][p])==DMS[p]
        revoked = (*case[:4],case[4]|{p:DMS[p]},*case[5:])
        result['revoked'] = proof.rectangles(revoked,key,split,verify=verify)
    for kind,(prices,times,when,slots,a,o) in periods(proof,case,key,split,clear=p in DMS):
        row = result.setdefault(kind,{})
        for region,b in zip(f.cost.geometry(),prices,strict=True):
            mask = case[3][key]&region
            if not mask:
                continue
            args = times,when,b,case[1],case[2],mask,slots,a,o
            bad = f.failures(*args)
            if verify:
                brute = f.independent(*args)
                assert f.dominates(bad,brute) and f.dominates(brute,bad)
            for (x,y),bits in bad.items():
                if kind=='long' and y!=f.LIMIT and clock+y+4<3000:
                    continue
                row[x,y] = row.get((x,y),0)|bits
    return result


def qualify(case,split,caps,*,verify=True,age=s.BO_AGE):
    """Per-pair remaining masks at THIRD, for no earlier A inside this T1."""
    assert case[2]==1 and case[1] in (74,84) and case[12]==13
    proof = s.pwmprice.Proof(s.pwmprice.timer.Proof(caps))
    case = grant_clock.restrict(case)
    bound = limits()
    allowed = ready_grid.possible(THIRD,age)
    later_b = allowed & ~s.phase.visible(2,bound['withoutA']-1)
    result = {}
    for p in SITES:
        key = THIRD,p
        if key not in case[3]:
            continue
        data = requirements(proof,case,key,split,verify=verify)
        result[key] = reduce(or_,(bits & (allowed if x>=bound['withA'] else later_b)
                                  for row in data.values() for (x,y),bits in row.items()),0)
    return result
