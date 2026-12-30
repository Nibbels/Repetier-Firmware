"""X44 #2995. Prefix counts and own cycles, excluding Timer1 and TX.

Count each executed 0x2ee72, even when it generates no new A selection.
The signed Timer1 path budget and any progress argument are separate.
"""
from contextlib import redirect_stdout
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_cooldown as cooldown
import solo_auto_fault as fault
import solo_clock_words as words
import solo_steady_timer0 as steady
import solo_tx_grid as grid
import solo_tx_heater as heater
from joint import wait_counts as w

ARM = 0x2ee72
PERIOD = (2470,4096,16384,640)
BASE = (1,2,2,4)
COST = (231,839,85,82)   # 839 is per quota slot, not per B invocation.
SYNC = {0xde56,0xde74,0xde8a}
STOP = {0xdc16,0xdee4,0xdf36,0xe234}
LIGHT,HEAVY = 576,1102


def pwm_budget(n):
    if type(n) is not int or n<0:
        raise ValueError('Nonnegative B quota required')
    return LIGHT*n+(HEAVY-LIGHT)*((n+31)//32)


def quota(t,arms=0):
    """Inclusive endpoints. Return count caps and total own time including RETI."""
    if any(type(x) is not int or x<0 for x in (t,arms)):
        raise ValueError('Nonnegative prefix and number of arms required')
    a,b,o,r = (k+t//p for k,p in zip(BASE,PERIOD,strict=True))
    assert b>=2 and pwm_budget(b)<=COST[1]*b
    return (a+arms,b,o,r),(COST[0]*(a+arms),pwm_budget(b),COST[2]*o,COST[3]*r)


def bounds():
    # One period covers every residue of ceil(n/32). From n to n+32
    # total B demand grows by 31 light calls and one heavy call.
    delta = 31*LIGHT+HEAVY
    assert delta<32*707
    for n in range(2,36):
        x = pwm_budget(n)
        assert pwm_budget(n+32)-x==delta
        assert x<=839*n and x<=740*n+198
        assert n<4 or 2*x<=1415*n
    assert pwm_budget(2)==2*839 and pwm_budget(4)==2*1415
    assert pwm_budget(1)>850 and pwm_budget(2)>2*740
    assert 1193+LIGHT>2*850
    assert quota(0)==((1,2,2,4),(231,1678,170,328))
    assert sum(quota(8191,1)[0])==26 and quota(8192)[0][1]==4


def geometry(step,first=64):
    """All possible OCRs and their flag edges, including the wrap transition."""
    if type(step) is not int or not 1<=step<256 or type(first) is not int or not 0<=first<256:
        raise ValueError('Byte compare and nonzero byte increment required')
    targets = set()
    value = first
    while value not in targets:
        targets.add(value)
        value = (value+step)%256
    flags = sorted(64*(x+1) for x in targets)
    gap = min(y-x for x,y in zip(flags,flags[1:]+[flags[0]+16384],strict=True))
    return flags,gap


def clocks(code):
    writes = words.writes(code)
    words.signatures(code)
    assert len(writes)==25
    assert {pc for pc in writes if pc<0x359de}=={
        0xd996,0xd99a,0xd9de,0xdaf8,0xdeec,0x1ec6e,0x2ee10,0x2ee6a,0x2ee6e,ARM}
    assert {pc for pc,v in writes.items() if v[0]=='OCR0B'}=={0x359ec,0xdeec}
    sites = {v:cooldown.irq.audit(code,v)[1] for v in cooldown.irq.VECTORS}
    assert {v:s & writes.keys() for v,s in sites.items() if s & writes.keys()}=={
        17:{0x1ec6e,0x2ee10,0x2ee6a,0x2ee6e,ARM},21:{0xd996,0xd99a,0xd9de,0xdaf8},22:{0xdeec}}
    graph = fault.fg.graph(code)
    assert cooldown.verify(code,graph,set.union(*sites.values()))==(((0,36,40),2470),11)
    # While spinning, the only foreground call is transmitFree(), a leaf.
    _,g,_,calls = graph
    loops = {p for p in g if 0x2a076<=p<0x2a090 or 0x2b09a<=p<0x2b0d0
             or 0x2a04a<=p<0x2a05a}
    assert calls.keys()&loops=={0x2b0c0} and calls[0x2b0c0]==0x2a04a
    assert not loops&writes.keys()
    assert set.union(*(g[p] for p in loops))-loops=={0x2a090,0x2a092,0x2b0d0}
    assert geometry(64)==([64,4160,8256,12352],4096)
    assert geometry(63)[1]==64


def arms(graph,start,ins,gate,blocked):
    """The OCR commit cannot be observed by A before the counted mask store."""
    selected = {u for u in graph if 0x2ee10<=u[0]<=ARM}
    assert start[0]==0xe5ba and gate['gateEntry']=='0xe7a0'
    assert steady.op(ins,ARM)==('sts','0x006e, r19')
    assert all(not u[-1] for u in selected) and selected<=blocked
    assert {u[0] for u in selected if any(v not in selected for v in graph[u])}=={ARM}
    assert nx.is_directed_acyclic_graph(graph.subgraph(selected))
    assert all(graph[u] for u in selected)
    assert sum(u[0]==ARM for u in selected)==19


def anchors(ins,g):
    op = partial(steady.op,ins)
    # Normal 8N1 receiver, continuous timer3 and one acknowledgement per sync.
    assert [op(p) for p in (0x2a0d4,0x2a0d8,0x2a0dc,0x2a0de,0x2a0e2,0x2a0e4)]==[
        ('sts','0x00c0, r1'),('sts','0x00c5, r1'),('ldi','r24, 0x03'),
        ('sts','0x00c4, r24'),('ldi','r24, 0x06'),('sts','0x00c2, r24')]
    assert [op(p) for p in (0x36122,0x36124,0xd1f8,0xd1fa)]==[
        ('ldi','r25, 0x04'),('sts','0x0091, r25'),('ldi','r24, 0x01'),('out','0x18, r24')]
    for pc in SYNC:
        assert op(pc-2)==('sbic','0x18, 0')
        assert {v[0] for u in g if u[0]==pc for v in g.pred[u]}=={pc-2}
    assert {v[0] for u in g if u[0]==0xd1fa for v in g.pred[u]}=={0xd1f8}
    assert {u[0] for u in g if ins[u[0]][1]=='call' and any(
        name in ins[u[0]][2] for name in ('failHeaterLease()','PrintLine::stopDirectMove()'))}==STOP


def prices(g,start,ins,cost,target):
    """All full B paths. Tag heater frame, keys, ADC reset and sync count."""
    from pwm_sample_state import edge_cycles
    pending = {start:{(False,False,False,0):8}}
    totals = {}
    for u in nx.topological_sort(g):
        p = u[0]
        rows = pending.pop(u,{})
        if p in STOP:
            continue
        for (frame,key,pub,sync),elapsed in rows.items():
            state = frame or p==0xdf3a,key or p==0xe14a,pub or p==0xe102,sync+(p in SYNC)
            if not g[u]:
                assert ins[p][1]=='reti'
                totals[state] = max(totals.get(state,0),elapsed+cost('reti'))
            for v in g[u]:
                d = pending.setdefault(v,{})
                d[state] = max(d.get(state,0),elapsed+edge_cycles(ins,cost,target,u,v))
    assert not pending
    def maxima(limit):
        return [max(t for (f,k,a,s),t in totals.items() if not (f and k) and s<=limit and a==pub)
                for pub in (False,True)]
    result = [maxima(n) for n in range(4)]
    assert result==[[576,822],[576,962],[LIGHT,HEAVY],[576,1193]]
    assert max(totals.values())==1304
    return result


def linked(root,img):
    """Reuse the full Timer1/foreground admission analysis, including EEPROM."""
    sys.path[:0] = [str(root/'tools/task0034'),str(root/'tools/task0032')]
    import pwm_event_cost
    original,previous = pwm_event_cost.event_costs,steady.xgate
    seen,found = [],[]
    def capture(graph,start,ins,gate,blocked):
        arms(graph,start,ins,gate,blocked)
        seen.append(len(graph))
        return previous(graph,start,ins,gate,blocked)
    def event(z,p,g,start,ins,labels,cost,target):
        e = original(z,p,g,start,ins,labels,cost,target)
        q = json.loads(z.read('task0032/irq-cpu.json'))['boards'][steady.BOARD]['22']
        assert e==q['eventCostDiagnostic'] and len(g)==17013
        assert e['phaseAndRearmDiagnostic']['compareFlagDelayCycles']==64
        assert q['ownCpuBodyCycles']+10==1567<65536*256
        grid.startup(z,ins,target)
        grid.pwm(g,start,ins,target,q)
        grid.pair.linked(ins,cost,target,0xd8cc,0xa69e)
        assert grid.pair.rx_chain.ENTRY==10 and cost('reti')==5
        assert heater.publication(g,start,ins,target,q)==0xe0c8
        anchors(ins,g)
        found.append(prices(g,start,ins,cost,target))
        return e
    with patch.object(pwm_event_cost,'event_costs',event),patch.object(steady,'xgate',capture):
        response = steady.linked(root,img)
    assert seen==[38254] and response['pending']==3963
    assert response['pending']+262+9<255*64
    result, = found
    return result


def check(root,archive):
    if not __debug__:
        raise ValueError('Active assertions required')
    root,archive = Path(root).resolve(),Path(archive).resolve()
    img = steady.Image(archive)
    assert img.name=='2995' and img.z is not None
    with img.z, redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()):
        clocks(img.code)
        w.vectors(root,archive)
        result = linked(root,img)
    assert (w.A_GAP,w.carry.GRID,w.carry.WRAP,w.FRAME)==PERIOD
    assert (w.A,w.O,w.RX)==(231,85,82)
    bounds()
    return dict(archive=grid.m.ARCHIVE,period=PERIOD,base=BASE,perSlot=COST,
                extraA=hex(ARM),pwmBySync=result,pendingA=3963,
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('wait_activequota.py SOURCE 2995.zip')
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
