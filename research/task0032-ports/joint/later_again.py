"""X44 #2995, conditional old Timer1 alternatives after a repeated TX and A."""
from functools import cache, partial
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_dms_tail as dms_tail
import solo_tx_slots as slots
import solo_tx_timer_compare as compare
from joint import faults, later, pending, timer, timer_retire

WAIT,WARM,RESUME,LONG = compare.WAIT,compare.WARM,compare.RESUME,compare.LONG
PROFILE = 'offeredWithANoB'
NO_CLOCK = {WAIT:522,WARM:420,RESUME:365,LONG:359}
STABLE = NO_CLOCK | {WAIT:415}
SETTLED = {WAIT:431,WARM:285,RESUME:230,LONG:224}
NORMAL = SETTLED | {WAIT:273}


def anchors(ins,irq):
    op = partial(compare.dms.axes.op,ins)
    for base,r,addr in ((0xec4c,24,0x46a),(0xec5c,20,0x46e),
                        (0x30f66,20,0x46e),(0x30f76,24,0x46a)):
        assert [op(base+4*i) for i in range(4)] == [
            ('lds',f'r{i+r}, 0x{i+addr:04x}') for i in range(4)]
    assert [op(pc) for pc in range(0xec6c,0xec84,2)] == [
        ('movw','r14, r24'),('movw','r16, r26'),
        *(('sbc' if i else 'sub',f'r{i+14}, r{i+20}') for i in range(4)),
        ('movw','r22, r16'),('movw','r20, r14'),
        *(('cpc' if i else 'cp',f'r{i+20}, r1') for i in range(4))]
    assert [op(pc) for pc in range(0x30f86,0x30f8e,2)] == [
        ('cpc' if i else 'cp',f'r{i+20}, r{i+24}') for i in range(4)]
    for p,code,q in ((0xec84,'brne',0xec88),(0xec86,'rjmp',0xebec),
                     (0x30f8e,'brne',0x30fb0)):
        assert ins[p][1]==code and irq['target'](ins[p][2])==q
    assert op(0x31008)==('lds','r12, 0x0084')
    assert op(0xe83c)==op(0xe8fa)==('lds','r24, 0x0084')


def locked_wait(h,blocked,ins,irq):
    """If the two limit pin samples agree, a second limit test agrees."""
    op = partial(compare.dms.axes.op,ins)
    graph = nx.subgraph_view(h,filter_node=lambda u:u[0]!=0xebf0)
    begin = compare.dms.retire.node(h,WAIT)
    reachable = nx.descendants(graph,begin)
    end, = (u for u in reachable if u[0]==0x31008)
    span = nx.ancestors(graph,end) & reachable | {end}
    assert span<=blocked
    for u in span:
        code,arg = op(u[0])
        assert code not in ('st','std','sts','xch','lac','las','lat','mul','muls','mulsu')
        assert arg.split(',')[0]!='r1' or code in ('cp','cpc')
    for pc in (0xec4c,0xec84,0xec88,0xecc4,0xecd2,0xecd6,0xecda,0x30fc8,
               0x30fee,0x30ff0,0x30ff2,0x31000,0x31004):
        cut = [u for u in span if u[0]==pc]
        assert cut and not nx.has_path(nx.restricted_view(graph,cut,[]),begin,end)
    # The first signed difference remains in r20..23 through the
    # additional compensation threshold. The second uses r4..7.
    for p in range(0xec88,0xecc4,2):
        if p in ins:
            assert op(p)[1].split(',')[0] not in {'r20','r21','r22','r23'} or op(p)==('sbrs','r23, 7')
    for base,r,addr in ((0x30fc8,4,0x46a),(0x30fd8,24,0x46e)):
        assert [op(base+4*i) for i in range(4)] == [
            ('lds',f'r{i+r}, 0x{i+addr:04x}') for i in range(4)]
    assert [op(p) for p in range(0x30fe8,0x30ff2,2)] == [
        *(('sbc' if i else 'sub',f'r{i+4}, r{i+24}') for i in range(4)),('breq','.-98')]
    for p,r in ((0xecc4,20),(0x30ff2,4)):
        assert [op(p+d) for d in (0,2,4,6,8,10,12,14,18)] == [
            ('ldi','r24, 0x01'),*(('cpc' if i else 'cp',f'r1, r{r+i}') for i in range(4)),
            ('brlt','.+2'),('ldi','r24, 0x00'),('call','0x1fdfa'),('cpse','r24, r1')]
    # Same callee and same signed argument. All data reads are from
    # the locked Z object, except for the two physical limit pins.
    loads = set()
    for p in range(0x1fdfa,0x1fe8a,2):
        if p not in ins:
            continue
        code,arg = op(p)
        assert code in ('push','pop','ret','cpse','rjmp','and','breq','ldi','com','neg',
                        'sbci','cp','cpc','brge','bst','eor','bld','lsr','andi','in','lds')
        if code in ('in','lds'):
            loads.add((code,int(arg.split(',')[1],16)))
    assert loads=={('in',6),('lds',0x100),('lds',0x487),
                   *(('lds',p) for p in (*range(0x45e,0x462),*range(0x47e,0x484)))}


def linked(g,start,ins,irq,*_):
    from pwm_sample_state import edge_cycles
    anchors(ins,irq)
    table = slots.bounds(g,start,ins,irq,unrestricted=True)
    dms_tail.bounds(g,start,ins,irq,table)
    # Includes the short dispatch literals, the 92-clock clear path and
    # both long unflagged sample-to-RETI paths. Never credit a flag here.
    tail,_ = compare.audit(g,start,ins,irq,table)
    assert tail['positive']==tail['zero']==113
    view = nx.subgraph_view(g,filter_edge=lambda u,v:slots.axes.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    openings = {u for u in h if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])

    def price(pc,gates):
        @cache
        def walk(u):
            if not h[u]:
                assert u[0]==0xe6a2 and ins[u[0]][1]=='reti'
                return 5
            values = []
            for v in h[u]:
                if v not in blocked or gates.get(u[0],v[0])!=v[0]:
                    continue
                t = walk(v)
                if t is not None:
                    values.append(cost(u,v)+t)
            return max(values,default=None)
        origins = [u for u in openings if u[0]==pc and (pc!=WARM or 0x31468 in u[1])]
        assert origins
        return max((t for u in origins if (t:=walk(u)) is not None),default=0)

    # Work only on returns without any further admission. At WAIT either
    # wait for the CMP deadline or dispatch. The latter must be short if
    # the handler actually returns before another selection.
    dispatch = {0x313d8:0x313dc,0x313e0:0x313e2,0xecd6:0xecd8,0xe8f4:0xe8f8}
    waiting = {0xebf0:-1,0x30f26:0x30f4a}
    equal = {0xec84:0xec86,0x30f8e:0x30f90}
    plain = {0x31416:0x31418,0x3141a:0x3141c,0x3141c:0x31420}
    assert price(WAIT,waiting|equal)==0
    assert price(WAIT,waiting|{0x31008:-1})==497
    locked_wait(h,blocked,ins,irq)
    # At WAIT r24 was zero on the first return. The second call
    # cannot exit early through Z==0 or a changed limit decision.
    lock = price(WAIT,waiting|{0x30ff0:0x30ff2,0x31004:0x31008,0x31008:-1})
    unpaused = price(WAIT,dispatch|{0x31416:0x31418,0x3141a:0x3141c})
    assert (lock,unpaused)==(415,395)
    no_clock = {WAIT:price(WAIT,dispatch)}
    settled = {WAIT:price(WAIT,dispatch|equal)}
    for pc in (WARM,RESUME,LONG):
        no_clock[pc] = price(pc,{0x31008:-1})
        settled[pc] = price(pc,equal)
    # Other possible callers of retireFront have a separate envelope.
    other = table['after_warmup'][WARM][1]
    assert other=={0:281} and other[0]<=min(no_clock[WARM],settled[WARM])
    normal = settled | {WAIT:price(WAIT,dispatch|equal|plain)}
    stable = no_clock | {WAIT:max(lock,unpaused)}
    assert stable==STABLE
    assert (no_clock,settled,normal)==(NO_CLOCK,SETTLED,NORMAL)
    return {name:{hex(p):t for p,t in values.items()} for name,values in
            (('noClock',no_clock),('noClockNoPauseStablePins',stable),
             ('settled',settled),('normal',normal))}


def margin(case,key,gap):
    """Sufficient relative deadline at the final TCNT1 sample, recent only."""
    pc,p = key
    assert case[0]=='recent' and case[2]==1 and set(case[10][pc])=={0}
    for tag in (2,4):
        assert not case[3][key] & pending.run.front.chain.phase.visible(tag,1531)
    row = case[4][p]
    if pc in compare.dms.NULL:
        row = case[5].get(p,row)
    start = case[1]+case[10][pc][0]
    for i,delay in enumerate(row[:3]):
        elapsed = delay+82*i
        last = start+elapsed
        assert last<min(1532,gap) and last+33<(i+2)*640 and last+82<2560
        if last+82<(i+1)*640:
            # At equal ticks Timer1 would have priority over RX.
            need = elapsed+1
            return dict(rx=i+1,fromTx=last+1,fromReti=need,
                        longSample=need+113+4,shortSample=need+92+4)
    raise AssertionError(key)


def qualify(case,split,caps,peer,rows=None,*,check_margins=True):
    if case[2]!=1:
        return None
    assert tuple(peer['model'])==case[:3]
    if rows is None:
        _,bounds = pending.run.front.summarize(case,split,verify=True,
                                               evaluate=timer_retire.Proof(caps).rectangles)
        rows = bounds['byPair']
    sites = peer['sites']
    base = later.residual(rows,sites,PROFILE)
    proof = timer.Proof({})
    @cache
    def failures(pc,p,t):
        assert set(case[10][pc])=={0} and t<=case[10][pc][0]
        amended = (*case[:10],case[10]|{pc:{0:t}},*case[11:])
        # An independently measured old return does not inherit joint
        # savings on the new invocation. Retain the original phase mask.
        bad = faults.independent(proof.rectangles,amended,(pc,p),split,verify=True)
        gap = sites[hex(pc)]['earliestA'][PROFILE]
        return any(a>=gap for a,_ in bad)
    def remaining(prices):
        kept = []
        for row in base:
            pc,p = (int(s,16) for s in row[:2])
            if pc not in prices or failures(pc,p,prices[pc]):
                kept.append(row)
        return kept
    margins = []
    if check_margins and case[0]=='recent':
        for s,q,_ in base:
            key = int(s,16),int(q,16)
            assert key[0] in SETTLED
            margins.append([s,q,margin(case,key,sites[s]['earliestA'][PROFILE])])
    return dict(profile=PROFILE,pairs=len(base),noClock=remaining(NO_CLOCK),
                noClockNoPauseStablePins=remaining(STABLE),
                settled=remaining(SETTLED),normal=remaining(NORMAL),margins=margins)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('python3 -B joint/later_again.py SOURCE ARDUINO_ZIP')
    prices = []
    def inspect(*args):
        prices.append(linked(*args))
    later.txready.phase.run(*(Path(p).resolve() for p in sys.argv[1:]),follow=inspect)
    values, = prices
    print('LATER_AGAIN',values,'releaseProof=False')
