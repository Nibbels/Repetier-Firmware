"""X44 #2995. Null queue.active() in the pressure branch of servicePrintFeatures."""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfront as front, wait_rxtimeline as timeline

CLI,TEST,TAKEN = 0x32fe2,0x33282,0x332ac
CURVE = (284,286,316,317,321,323,325)


def anchors(ins):
    op = partial(front.fault.dms.axes.op,ins)
    assert [op(p) for p in (CLI,0x32fe4,0x32fe6,0x33278,0x3327c,0x33280,TEST,TAKEN)]==[
        ('cli',''),('cpi','r24, 0x02'),('breq','.+2'),('lds','r30, 0x168b'),
        ('lds','r31, 0x168c'),('sbiw','r30, 0x00'),('breq','.+40'),('ldi','r24, 0x00')]


def service(rows,ins,labels,contexts,closed,sites,cost,target,cumulative):
    """Reprice just the pressure section. Keep both outcomes at 0x32fe6."""
    from pwm_sample_state import edge_cycles
    anchors(ins)
    front.fault.reject_changes(anchors,ins,{0x33278:'r30, 0x168c',0x3327c:'r31, 0x168b',
                                            0x33280:'r30, 0x01',TEST:'.+38'})
    nodes = [(u[0][0],ctx['calls'].get(u),u[1]) for ctx in contexts.values() for u in ctx['graph']]
    start, = (i for i,(p,_,on) in enumerate(nodes) if on and p==CLI)

    @cache
    def body(key):
        if key not in closed:
            return 0
        ctx = contexts[key]
        g = ctx['graph']
        @cache
        def walk(u):
            p = u[0][0]
            assert p not in sites
            if not g[u]:
                return cost(ins[p][1])
            return body(ctx['calls'].get(u))+max(
                edge_cycles(ins,cost,target,u[0],v[0])+walk(v) for v in g[u])
        return walk(ctx['entry'])

    result = []
    def observe(edges,blocked,charges,limit):
        assert len(edges)==len(nodes)==107545 and limit==7
        chain = (0x33278,0x3327c,0x33280,TEST)
        ids = {}
        for pc in chain+(0x32fe6,):
            i, = (i for i,(p,_,_) in enumerate(nodes) if pc==p)
            assert blocked[i] and not nodes[i][2]
            ids[pc] = i
        for p,q in zip(chain,chain[1:]):
            assert {i for i,adj in enumerate(edges) if ids[q] in adj}=={ids[p]}
        assert {nodes[j][0] for j in edges[ids[TEST]]}=={0x33284,TAKEN}
        assert {nodes[j][0] for j in edges[ids[0x32fe6]]}=={0x32fe8,0x32fea}
        def price(force):
            @cache
            def walk(i,k):
                if not k and not blocked[i]:
                    return 0
                pc,child,_ = nodes[i]
                base = body(child)+4*(pc in sites)
                if not edges[i]:
                    return base+cost(ins[pc][1])
                return base+max(
                    edge_cycles(ins,cost,target,(pc,),(nodes[j][0],))+walk(j,k-int(not blocked[i]))
                    for j in edges[i] if not force or pc!=TEST or nodes[j][0]==TAKEN)
            return tuple(walk(start,k) for k in range(1,8))
        assert price(False)==tuple(rows[CLI])==(300,301,303,304,306,308,310)
        result.append(price(True))
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    value, = result
    assert value==(274,275,277,278,280,282,284)
    return value


def twelfth(fg):
    """Byte 12 as first waiting byte. Count the only B at most once."""
    t = timeline
    s = 11*t.STEP
    flag = t.START+2*t.PERIOD
    assert (s,flag,flag+t.PERIOD-s)==(7040,5990,1951)
    jobs = t.carry.flags(11,1,True)
    assert jobs==[(529,286)] and t.b.RET[:2]==(601,602)
    assert t.PERIOD>t.wall()['reti'] and t.READ==33
    assert t.carry.can_use_all(jobs,73) is False
    # Deliberately allow an extra alternative with B in the old timer.
    prices = [73+286+t.READ+t.b.RET[h]+fg[1-h] for h in (0,1)]
    inside = 73+286+t.READ+t.b.OLD[1]
    result = max(inside,*prices)
    assert result<flag+t.PERIOD-s
    return result


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Active assertions required')
    dms = front.dms.foreground
    combine = front.combine
    improved = []
    costs = []
    def capture(*args):
        still,sites = dms(*args)
        costs.append(service(*args))
        return still,sites
    def adjust(rows,arcs,stop,prices):
        normal = combine(rows,arcs,stop,prices)
        if front.HEAT in stop:
            improved.append(combine(rows,arcs,stop,prices|{CLI:costs[0]}))
        return normal
    with patch.object(front.dms,'foreground',capture),patch.object(front,'combine',adjust):
        base = front.run(root,archive,traces)
    idle,queued = improved
    assert idle==queued and tuple(t for t,_ in idle)==CURVE
    assert idle[:2]==[(284,['0xef26']),(286,['0xef26'])]
    assert twelfth(CURVE)==timeline.LIMIT==1279
    assert timeline.carry.case(11,1,CURVE,fresh=False)==(1279,1279)
    assert twelfth(front.CURVES['noHeater'])>timeline.LIMIT
    return dict(build=base['build'],pressure=costs[0],noHeater=idle,firstAt12=twelfth(CURVE),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXNULL',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
