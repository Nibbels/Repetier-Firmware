"""X44 #2995. Time each old STEP retry through the first new Timer1.

The caller supplies the linked foreground, clock and E bounds. The extra
two clocks on the first new selection require the first waiting TX with
three earlier services. See step_retry.md for the precise entry history.
"""
from functools import partial
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_phase
import solo_tx_reentry_clock as joint
from joint import booking, pwmprice, zpath_retry

retry = joint.retry
front = pwmprice.timer.frontier
STEP,GRANT = KEY = retry.STEP,0xe438
CLOCK = 1612
GENERAL = 20134
NOP = 0xe7a4


def anchors(ins,irq):
    joint.anchors(ins,irq)
    zpath_retry.anchors(ins,irq)
    op = partial(retry.slots.axes.op,ins)
    assert [op(p) for p in (0xe604,0xe632,0xe436,GRANT,STEP,0xe8fa,0xe8fe)]==[
        ('call','0xdb4e'),('lds','r24, 0x0aa2'),('in','r10, 0x3f'),('cli',''),
        ('cli',''),('lds','r24, 0x0084'),('lds','r25, 0x0085')]
    for p,m,dest in ((0xe602,'breq',0xe608),(0xe638,'brne',0xe63c),
                     (0xe716,'breq',0xe780),(0xe8f4,'brcs',0xe8f8),
                     (0xe944,'rjmp',0xe618),(0xe456,'rjmp',0xe414)):
        assert op(p)[0]==m and irq['target'](ins[p][2])==dest
    assert [op(p) for p in (0xe8e8,0xe8ea,0xe8ec,0xe8ee,0xe8f0,0xe8f2)]==[
        ('ldi','r20, 0xb8'),('cp','r12, r20'),('ldi','r20, 0x0b'),
        ('cpc','r13, r20'),('cpc','r14, r1'),('cpc','r15, r1')]
    assert 0x0bb8==3000
    assert [op(p) for p in (0xe902,0xe904,0xe906,0xe908,0xe90c,0xe90e,0xe912)]==[
        ('subi','r24, 0x60'),('sbci','r25, 0xff'),('cp','r24, r12'),
        ('cpc','r25, r13'),('movw','r24, r12'),('sts','0x0089, r25'),
        ('sts','0x0088, r24')]
    assert op(0xe90a)[0]=='brcc' and irq['target'](ins[0xe90a][2])==0xe90e
    assert 65536-0xff60==160
    assert [op(p) for p in (0x2d278,0xe916,0xe920)]==[('sbis','0x16, 1')]*3
    assert [op(p) for p in (0xe93e,0xe942,0xe618,0xe454)]==[
        ('lds','r24, 0x006f'),('ori','r24, 0x02'),('sts','0x006f, r24'),('out','0x3f, r10')]
    assert all(op(p)[0]=='pop' for p in range(0xe414,0xe420,2))


def ownership(ins,irq):
    """No other timer owner in the heater and its first six POPs or the peers."""
    op = partial(retry.slots.axes.op,ins)
    protected = {0x36,0x6f,0x80,0x81,0x82,0x84,0x85,0x88,0x89,
                 *range(0x208,0x20d),*range(0x4ff,0x503)}
    def trace(begin,stop=None):
        work,seen = [(begin,())],set()
        while work:
            pc,stack = work.pop()
            if (pc,stack) in seen:
                continue
            seen.add((pc,stack))
            if pc==stop:
                assert not stack
                continue
            width,name,args = ins[pc]
            assert len(stack)<20 and name not in (
                'sei','icall','eicall','ijmp','eijmp','rcall','xch','las','lac','lat')
            if name in ('out','sbi','cbi','sts'):
                address = int(op(pc)[1].split(',')[0],16)+(0 if name=='sts' else 32)
                assert address not in protected
            q = pc+width
            if name=='reti':
                assert stop is None and not stack
            elif name=='call':
                work.append((irq['target'](args),stack+(q,)))
            elif name=='ret':
                work.append((stack[-1],stack[:-1]))
            elif name in ('jmp','rjmp'):
                work.append((irq['target'](args),stack))
            else:
                work.append((q,stack))
                if name.startswith('br'):
                    work.append((irq['target'](args),stack))
                elif name in irq['SKIP']:
                    work.append((q+ins[q][0],stack))
        return {p for p,stack in seen}
    foreground = trace(GRANT,0xe420)
    peers = set.union(*(trace(4*v) for v in (21,22,23,25,26,32)))
    assert (len(foreground),len(peers))==(401,1218)
    assert {p for p in foreground if op(p)[0] in ('st','std')}=={
        0xdb60,0xdb62,0xde62,0xde64,0xde80,0xde82,0xe4b0,0xe4c0,0xe56a}
    # Peer indirect stores are checked by solo_adc_z.nested in retry.bounds.
    # All indirect stores require the established ownership of their objects.
    assert {p for p in foreground if op(p)[0]=='out'}=={0xe454,0xd1fa,0xe52c}


def linked(g,start,ins,irq,*_):
    """Run on the same verified graph as progress.clocks and zpath_retry."""
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    from pwm_sample_state import edge_cycles
    anchors(ins,irq)
    ownership(ins,irq)
    zpath_retry.timer_phase.uart.reject_changes(partial(anchors,irq=irq),ins,{
        0xe604:'0xdb50',0xe8e8:'r20, 0xb7',0xe904:'r25, 0xfe',
        0xe90c:'r24, r14',0xe912:'0x0089, r24',0xe920:'0x16, 0'})
    data,marked = retry.bounds(g,start,ins,irq)
    assert data['E']==(271,283,285) and data['no_split'][0]==382 and data['sticky'][0]==386
    assert retry.retire.pending_entry(g,start,ins,irq)==retry.retire.PENDING
    assert marked==tuple(t-42 for t in retry.retire.PENDING)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    node = partial(retry.retire.node,g)

    def cut(source,stop,rules):
        view = nx.subgraph_view(g,filter_edge=lambda u,v:
                                u[0]!=stop and rules.get(u[0],v[0])==v[0])
        h = nx.DiGraph(view.subgraph(nx.descendants(view,source)|{source}))
        end, = (u for u in h if not h[u])
        assert end[0]==stop and nx.is_directed_acyclic_graph(h)
        for u,v in h.edges:
            h[u][v]['ticks'] = cost(u,v)
        return h,end

    def entry(extra):
        rules = joint.chain.fresh.solo_adc_idle.FRESH | {0xe610:0xe61e,0xe716:0xe780}
        h,end = cut(start,NOP,rules|extra)
        assert set(h)-blocked=={end}
        assert nx.shortest_path_length(h,start,end,weight='ticks')>=118
        return 10+nx.dag_longest_path_length(h,weight='ticks')

    starts = [entry(rule) for rule in ({},{0xe602:0xe604},{0xe6d8:0xe6e2},
                                       {0xe796:0xe798},{0xe6d8:0xe6e2,0xe796:0xe798})]
    assert starts==[172,198,169,170,167]
    step = node(STEP)
    assert nx.shortest_path_length(g,node(NOP),step,weight=lambda u,v,d:cost(u,v))==143
    assert not nx.has_path(nx.restricted_view(g,[node(0xe792)],[]),start,step)
    gates = retry.slots.axes.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    prefix = nx.DiGraph(view.subgraph(
        nx.descendants(view,start)&nx.ancestors(view,step)|{start,step}))
    for u,v in prefix.edges:
        prefix[u][v]['ticks'] = cost(u,v)
    openings = {u for u in prefix if u!=step and u[-1] and
                any(ins[v[0]][1]!='sei' for v in prefix.pred[u])}
    assert nx.dag_longest_path_length(prefix,weight='ticks')==1315 and len(openings)==11
    # Full entry through every possible TX, even with other earlier TX.
    # zpath_retry.prior and .current bound one preceding service by
    # 1567 clocks with a zero old wait at STEP and one intervening IN.
    assert 4+1567+1+10+1315+len(openings)*1567==GENERAL
    assert GENERAL+2560+4 < 32768
    end, = (u for u in view if ins[u[0]][1]=='reti')
    no_retry = nx.restricted_view(view,[node(p) for p in (retry.AGE,retry.FLAG,retry.E)],[])
    assert nx.shortest_path_length(no_retry,step,end,weight=lambda u,v,d:int(v not in blocked))>=7
    assert booking.flag_tail(g,start,ins,irq)==364
    heads = {}
    tails = {}
    for p in (retry.AGE,retry.FLAG,retry.E):
        at = node(p)
        h = nx.DiGraph(g.subgraph(
            (nx.descendants(g,step)&nx.ancestors(g,at))|{step,at}))
        assert set(h)-blocked=={step} and nx.is_directed_acyclic_graph(h)
        for u,v in h.edges:
            h[u][v]['ticks'] = cost(u,v)
        heads[p] = [nx.shortest_path_length(h,step,at,weight='ticks'),
                    nx.dag_longest_path_length(h,weight='ticks')]
        if p==retry.E:
            no_z = nx.restricted_view(h,[node(0x2d278)],[])
            assert nx.dag_longest_path_length(no_z,weight='ticks')==101
        # A visible old match stays set through the final two tests.
        # A clear Z test cannot be followed by a match under TOP 61000.
        tails[p] = []
        for sticky in (False,True):
            delta = 4 if sticky else 2
            rules = {0xe8f4:0xe8f8,0xe916:0xe916+delta,0xe920:0xe920+delta}
            h,end = cut(at,0xe6a2,rules)
            assert set(h)<=blocked and ins[end[0]][1]=='reti'
            sample, = (u for u in h if u[0]==0xe8fa)
            assert nx.shortest_path_length(h,at,sample,weight='ticks')>=38
            assert nx.dag_longest_path_length(
                h.subgraph(nx.descendants(h,sample)|{sample}),weight='ticks')+5<=115
            for path in nx.all_simple_paths(h,at,end):
                pcs = [u[0] for u in path]
                assert {0xe8fa,0xe912,0xe916,0xe920,0xe93e,0xe942,0xe944,0xe618}<=set(pcs)
                assert (0xe91c in pcs)==(0xe924 in pcs)==(0xe92e in pcs)==sticky
                # The actual TOP is at least sample+160. An earlier
                # flag cannot disappear. No new flag can separate the
                # two tests, even allowing four clocks for visibility.
                a,b = pcs.index(0xe8fa),pcs.index(0xe920)
                assert sum(map(cost,path[a:b],path[a+1:b+1]))+4 < 160
                assert all(ins[p][1]!='sts' or p==0xe618 for p in pcs[pcs.index(0xe93e):])
            tails[p].append(heads[p][1]+nx.dag_longest_path_length(h,weight='ticks')+5)
    assert heads=={retry.AGE:[76,76],retry.FLAG:[52,52],retry.E:[64,131]}
    assert tails=={retry.AGE:[212,226],retry.FLAG:[195,209],retry.E:[271,285]}
    assert tails[retry.E][1]-131+101==255
    # Immediately after a short regular retry, the new Timer1 can win
    # the first opportunity before any other service. Then no second
    # match is possible through e796. Include sample skew on both sides.
    top = 118+143+3*66+61+64+38+160-4
    assert top==778 and 115+537+172+4-160 < top
    assert 512+65536 < 1<<24 and 2560+204<3000
    return dict(entry=starts,age=tails[retry.AGE][0],flag=tails[retry.FLAG][1],general=GENERAL,
                capacity=tails[retry.E],markedCapacity=255,top=top,releaseProof=False)


def periods(proof,case,split,fg,*,zero=271,marked=285,mark_credit=0,ready=True,clock=CLOCK):
    """Keep the original foreground/heater split and replace the old joint credit."""
    assert case[10][STEP]=={0:386} and GRANT not in case[5] and GRANT not in split
    assert 1<=fg<=537 and 1<=zero<=271 and 1<=marked<=285 and mark_credit in (0,2)
    assert case[1] in (74,84) and case[2]>=1
    assert 0<=clock<=GENERAL and (ready or not mark_credit)
    flag = 209 if clock+case[1]+52+4+512<3000 else 364
    row = tuple(min(t,fg+2*i) for i,t in enumerate(case[4][GRANT]))
    table = (*case[:4],case[4]|{GRANT:row},*case[5:])
    for prices,times,(i,t),slots,a,o in proof.timelines(table,KEY,split):
        assert len(times)==7 and 0<=i<=7 and a<=231 and o==85 and slots==7
        # The base profiles already deduct four joint clocks and the
        # two-clock dispatch reserve from the new T1. Restore the four
        # before assigning branch-specific prices.
        d = times[i]-t if i<7 else 0
        assert d in (166,198) if i<7 else t==0
        if d==198:
            # Positive remainder requires a flag at the commit. The
            # marked Timer1 then has priority over every A/B/O/R.
            if i:
                continue
            # A marked E return cannot have passed the Z test at 2d278.
            choices = (('marked',min(marked,255),42+mark_credit),('flag',flag,42))
        else:
            assert d==166 or i==7
            # The long deadline excludes a second compare even when
            # other services precede the new T1. Z cannot saturate.
            clear = 2 if ready and not i else 0
            choices = (('zero',zero,clear),('age',212,3+clear),('long',386 if i==7 else 382,5))
        for kind,old,saving in choices:
            drop = 386-old
            when = (i,t-drop if i<7 else 0)
            curve = tuple(x-drop+(4-saving if j>=i else 0) for j,x in enumerate(times))
            yield kind,(prices,curve,when,slots,a,o)


def requirements(proof,case,split,fg,*,zero=271,marked=285,clock=CLOCK,
                 mark_credit=0,ready=True,verify=True):
    """Return bad (A,T1) rectangles per branch for a proved TCNT1 bound at TX."""
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    # The flagged Z path reads TCNT1 again at STEP+52. A clear flag
    # stays clear through the provisional TOP and the two final tests.
    assert 0<=clock<=GENERAL
    assert clock+case[1]+386+160+4<32768<61000
    result = {k:{} for k in ('zero','marked','age','flag','long')}
    for kind,(prices,times,when,slots,a,o) in periods(
            proof,case,split,fg,zero=zero,marked=marked,mark_credit=mark_credit,ready=ready,clock=clock):
        for region,b in zip(front.cost.geometry(),prices,strict=True):
            mask = case[3][KEY]&region
            if not mask:
                continue
            args = times,when,b,case[1],case[2],mask,slots,a,o
            bad = front.failures(*args)
            if verify:
                brute = front.independent(*args)
                assert front.dominates(bad,brute) and front.dominates(brute,bad)
            row = result[kind]
            for (x,y),bits in bad.items():
                # Keep failures before admission, represented by LIMIT.
                # On a split request the TOP is at least 32768, so that
                # no new T1 can enter the window. Its old RETI still
                # needs a separate bound through every foreground slot.
                if kind=='long' and y!=front.LIMIT and clock+y+4<3000:
                    continue
                row[x,y] = row.get((x,y),0)|bits
    return result


def general(proof,case,split,*,verify=True):
    """Without a first-offer or age restriction, retain all older PWM cases."""
    out = {}
    rows = requirements(proof,case,split,537,clock=GENERAL,ready=False,verify=verify)
    for row in rows.values():
        for key,bits in row.items():
            out[key] = out.get(key,0)|bits
    return out


def check(root,archive):
    """Include the predecessor and the source range audit on a standalone run."""
    zpath_retry.nominal(root)
    timer = pwmprice.timer
    build = timer.builds.inspect(archive)
    assert build.info['archiveSha256']==timer.m.ARCHIVE and build.parts['elf']==timer.m.ELF
    results = []
    def observe(g,start,ins,irq,*_):
        assert GRANT in zpath_retry.zpath.EARLIER
        zpath_retry.zpath.earlier(build.flash[:build.text_size],ins,irq)
        blocked = irq['admission_blocked_states'](g,ins)
        zpath_retry.prior(g,start,ins,blocked)
        zpath_retry.current(g,start,ins,irq,archive,blocked)
        results.append(linked(g,start,ins,irq))
    solo_tx_phase.run(root,archive,follow=observe)
    result, = results
    return result


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('step_retry.py SOURCE 2995.zip with assertions')
    print('STEP_RETRY',check(*(Path(s).resolve() for s in sys.argv[1:])))
