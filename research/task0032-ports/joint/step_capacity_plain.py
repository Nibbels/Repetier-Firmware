"""X44 #2995, one or two E pulses with Advance disabled.

Project execution onto productive Timer1 instructions. Ignore foreground,
nonproductive invocations, hardware entry and all nested ISRs except an
optional terminal credit at TX. Bounds measure work, not wall time.
"""
from functools import partial
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_adc_idle as idle
from joint import step_capacity as capacity, step_capacity_flow as flow

BASE,EXTRA,LOCK = 0x2d450,0x2d4f0,0x2d32c
NOP,STEP,LAST = 0xe7a8,0x2d216,0x2d99e
# Prior tail (one/two), middle, terminal prefix, first opening, later gaps.
LIMITS = {'X':(577,657,957,672,278,695),'XYZ':(521,601,901,616,985,812),
          'any':(387,467,767,482,985,812)}
# Openings before the next nominal E slot. At STEP require an actual
# winning TX after the three non-A services of ready_age.
HEAD = {'next':120,'tx':261+3*66}


def anchors(ins,irq):
    op = partial(flow.late.op,ins)
    # The first nominal addition arms a healthy owner unconditionally
    # when OCIE0A was clear. In both paths Advance=0 permits a turn.
    assert [op(p) for p in (0x2edf8,0x2edfc,0xdab8,0xdabc,0xdad4)]==[
        ('lds','r18, 0x0a44'),('and','r18, r18'),('lds','r19, 0x0a44'),
        ('and','r19, r19'),('sts','0x0a42, r18')]
    for p,q in ((0x2edfe,0x2ee0e),(0xdabe,0xdace)):
        assert op(p)[0]=='breq' and irq['target'](ins[p][2])==q
    assert [op(p) for p in (0xda18,0xda1c,0xda30,0xda34,0xda38,0xda3a,0xda3c,0xda3e)]==[
        ('lds','r24, 0x0a35'),('lds','r25, 0x0a36'),('lds','r19, 0x0a42'),
        ('cpse','r19, r18'),('sub','r24, r18'),('sbc','r25, r1'),
        ('sbrc','r18, 7'),('inc','r25')]
    assert op(0xda36)[0]=='rjmp' and irq['target'](ins[0xda36][2])==0xdab8
    assert [op(p) for p in (0x2d98a,LAST,0x2d9b6,0x312b8,0x2dc10)]==[
        ('brne','.+2'),('brlt','.+2'),('cpse','r24, r1'),('breq','.+96'),('cpse','r24, r1')]
    assert [irq['target'](ins[p][2]) for p in (0x2d9a0,0x2dc0c,0x314aa)]==[
        0x2dc04,0x30efa,0x30efa]
    assert [op(p) for p in (0x30efe,0x30eda,0x30ee2,0x30ee6,0x30eea,0x30eee,0x30ef2)]==[
        ('cli',''),('lds','r24, 0x0a44'),('lds','r18, 0x0a35'),('lds','r19, 0x0a36'),
        ('or','r18, r19'),('lds','r25, 0x0a45'),('ldi','r24, 0x01')]
    assert [op(p) for p in flow.MARKS]==[
        ('sbi','0x11, 0'),('sbi','0x11, 6'),('sbi','0x11, 3'),
        ('lds','r16, 0x0084'),('ldd','r24, y+60')]


def graph(g,start,ins,irq,blocked,x):
    from pwm_sample_state import edge_cycles
    axes = flow.density.axes
    motion = axes.queue.PRIMARY | {0x2d35e:0x2d360,0x2d802:0x2d804,
                                  0x2dbfa:0x2dbfe} if x else axes.adc.MOVING
    # No error, brake or overtravel. Advance disabled. The second E
    # addition follows the first inside one uninterrupted transaction.
    gates = motion | idle.FRESH | {
        0x2dc8e:0x2dc92,0x2dc96:0x2dc9a,0x2dc9e:0x2dca2,0x2d332:0x2d336,
        0x2d33a:0x2d33e,0x2d342:0x2d346,0x2d34a:0x2d34e,0x2d4f8:0x2d4fe,
        0x3151e:0x31520,0x3152a:0x3152c,0x31544:0x31546,0x312b8:0x3131a,
        0x2edfe:0x2ee0e,0x2d9b6:0x2d9ba,0x2d98a:0x2d98e,LAST:0x2d9a2}
    assert gates.items()<={(u[0],v[0]) for u,v in g.edges}
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    end, = (u for u in h if not h[u])
    assert end[0]==0xe6a2 and ins[end[0]][1]=='reti' and irq['cost']('reti')==5
    def at(pc):
        return {u for u in h if u[0]==pc}
    (nop,),(step,) = at(NOP),at(STEP)
    assert nop not in blocked and step not in blocked
    assert not nx.has_path(nx.restricted_view(h,[nop],[]),start,step)
    # A rejected slot or the last slot may leave the graph differently
    # only after the respective target opening.
    cut = at(flow.MARKS[-1])
    assert all(not cut & nx.descendants(h,u) for u in cut)
    assert all(u not in blocked for u in at(LAST))
    bypass = nx.restricted_view(h,at(LAST),[])
    assert all(not nx.has_path(bypass,u,end) for u in cut)
    nodes = set().union(*(nx.descendants(h,u)|nx.ancestors(h,u)|{u} for u in cut))
    assert nx.ancestors(h,step)|{step}<=nodes
    h = nx.DiGraph(h.subgraph(nodes))
    for u,v in h.edges:
        h[u][v]['low'] = flow.late.cycles(ins,irq,u,v)
        h[u][v]['high'] = edge_cycles(ins,irq['cost'],irq['target'],u,v)
        assert h[u][v]['low']<=h[u][v]['high']
    (base,),(extra,),(lock,),(sample,) = (at(p) for p in (BASE,EXTRA,LOCK,0x2ee12))
    assert lock not in blocked and lock not in nx.descendants(h,base)
    assert base in blocked and sample in nx.descendants(h,base)
    assert nx.descendants(h,base)&nx.ancestors(h,sample)<=blocked
    assert not nx.has_path(nx.restricted_view(h,[base],[]),start,sample)
    def low(u):
        return nx.single_source_dijkstra_path_length(h,u,weight='low')
    head = low(start)
    assert (head[nop],head[step])==(120,261)
    tail = nx.single_source_dijkstra_path_length(h.reverse(copy=False),end,weight='low')
    final = nx.multi_source_dijkstra_path_length(h.reverse(copy=False),at(LAST),weight='low')
    first,second = low(base),low(extra)
    assert first[extra]==69
    def prices(pcs):
        marks = set().union(*(at(p) for p in pcs))
        return (5+min(first[u]+tail[u] for u in marks & first.keys()),
                5+first[extra]+min(second[u]+tail[u] for u in marks & second.keys()),
                5+min(head[u]+tail[u] for u in marks),
                min(head[u]+final[u] for u in marks))
    costs = {'X':prices(flow.MARKS[:1])} if x else {
        'XYZ':prices(flow.MARKS[:-1]),'any':prices(flow.MARKS[-1:])}
    # Glue consecutive productive calls, including the first 5-cycle
    # RETI. Other execution between those calls has projection zero.
    h.add_edge(end,start,high=5)
    opened = h.nodes-blocked
    order = list(reversed(list(nx.topological_sort(h.subgraph(h.nodes & blocked)))))
    gap = {u:0 for u in opened}
    def through(u):
        return max(h[u][v]['high']+gap[v] for v in h[u])
    for u in order:
        gap[u] = through(u)
    initial = gap[base]
    to_sample = {sample:0}
    for u in order:
        if u!=sample and any(v in to_sample for v in h[u]):
            to_sample[u] = max(h[u][v]['high']+to_sample[v] for v in h[u] if v in to_sample)
    assert to_sample[base]==56
    # There is no further BASE before the endpoint. Count only those
    # opening-to-opening paths which omit BASE.
    assert nx.descendants(nx.restricted_view(h,opened,[]),base).isdisjoint({end})
    for u in order:
        gap[u] = -float('inf') if u==base else through(u)
    later = max(through(u) for u in opened)
    for name,row in costs.items():
        assert (*row,initial,later)==LIMITS[name], (name,row,initial,later)
    return costs


def deadline(geometry,pulses,*,turn=False,cold=False):
    """Last flag in projected clocks. The dispatch itself consumes zero."""
    if geometry not in LIMITS or type(pulses) is not int or pulses not in (1,2) or (
            type(turn) is not bool or type(cold) is not bool):
        raise ValueError('Require a known geometry, one or two pulses and Boolean flags')
    initial,gap = LIMITS[geometry][-2:]
    # Sample plus (offset+1) Timer0 ticks, with 4 extra cycles per flag.
    pulse,direction = 38*64+4,42*64+4
    first = max(pulse,56+3*64+9+4)
    if cold:
        # Either one long offset, or a retained equality, a wait-only
        # service, then the full initial wait of at most 40 ticks.
        first = max(first,56+direction,max(initial,56+2*64+9+4+gap)+direction)
    if turn:
        first = max(initial,first+gap)+direction
    if pulses==2:
        first = max(initial,first+gap)+pulse
    return first


def budget(geometry,pulses,n,target):
    """n slots between bases, or n slots to the end including this base."""
    if geometry not in LIMITS or type(pulses) is not int or pulses not in (1,2) or (
            type(n) is not int or n<1 or target not in (*HEAD,'end')):
        raise ValueError('Invalid projection')
    *tail,middle,final,_,_ = LIMITS[geometry]
    if target=='end':
        return 0 if n==1 else tail[pulses-1]+(n-2)*middle+final
    return tail[pulses-1]+(n-1)*middle+HEAD[target]


def distances(geometry,**state):
    result = {}
    for pulses in (1,2):
        limit = deadline(geometry,pulses,**state)
        result[pulses] = [limit]
        for target in ('next','tx','end'):
            n = 1
            while budget(geometry,pulses,n,target)<=limit:
                n += 1
            result[pulses].append(n)
    return result


def profiles():
    rows = {}
    for name,profile,total in flow.density.reserve.profiles():
        assert len(profile)==256
        assert (sum(n for n,_,_ in profile),sum(e for _,e,_ in profile))==total
        count = end = 0
        margin = {}
        for n,e,_ in profile:
            assert 0<=e<=n
            for j in range(e):
                # Empty initial ECMP remainder and a forward ratio <1
                # at the very first booking. Permit any later extra step.
                cold = count==0
                span = (j+1)*n//e-j*n//e
                target = 'end' if j+1==e else 'next'
                for pulses in ((1,) if cold else (1,2)):
                    limit = deadline('X',pulses,turn=cold,cold=cold)
                    spare = budget('X',pulses,span,target)-limit
                    assert spare>0
                    margin[target] = min(margin.get(target,spare),spare)
                end += target=='end'
                count += 1
        rows[name] = dict(bases=count,ends=end,margin=margin)
    return rows


def linked(g,start,ins,irq,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    build = flow.timer.builds.inspect(archive)
    assert build.info['archiveSha256']==flow.timer.m.ARCHIVE and build.parts['elf']==flow.timer.m.ELF
    flow.density.reserve.linked(g,start,ins,irq)
    capacity.linked(g,start,ins,irq,archive)
    with ZipFile(archive) as z:
        flow.density.book.timing(z)
    anchors(ins,irq)
    flow.timer_phase.uart.reject_changes(partial(anchors,irq=irq),ins,{
        0x2edf8:'r18, 0x0a45',0xdab8:'r19, 0x0a45',0xdad4:'0x0a42, r19',
        0xda34:'r19, r17',0xda38:'r24, r19',0x30ee2:'r18, 0x0a36',
        0x30ef2:'r24, 0x00',0x2d938:'r16, 0x0085'})
    program,_ = flow.timer_phase.irq_graph(build.flash[:build.text_size],17)
    assert flow.timer_phase.autonomous(ins,irq,program)>0
    blocked = irq['admission_blocked_states'](g,ins)
    for x in (False,True):
        graph(g,start,ins,irq,blocked,x)
    return {key:{mode:distances(key,turn=turn,cold=cold)
                 for mode,turn,cold in (('warm',False,False),('turn',True,False),
                                        ('reset',False,True),('cold',True,True))}
            for key in LIMITS}


def check(root,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    result = []
    def inspect(g,start,ins,irq,*_):
        result.append(linked(g,start,ins,irq,archive))
    flow.density.reserve.phase.run(root,archive,follow=inspect)
    row, = result
    saved = sys.path[:]
    try:
        sys.path.insert(0,str(root/'research/task0044-lookahead'))
        row['profiles'] = profiles()
    finally:
        sys.path[:] = saved
    return row


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('step_capacity_plain.py SOURCE 2995.zip with assertions')
    print('STEP_PLAIN',check(*(Path(x).resolve() for x in sys.argv[1:])), 'releaseProof=False')
