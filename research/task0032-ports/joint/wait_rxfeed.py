"""X44 #2995. Foreground after RETI with no pending thermal work."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxgrant as grant, wait_rxnull as pressure

front,d = grant.front,grant.d
FEED,MOTOR,FEATURE = 0xef26,0xa710,0x32a56
WATCHDOG = (274,275,316,317,321,323,325)
CURVE = (208,210,212,214,218,220,222)
QUEUED = (199,200,202,204,206,208,211)


def anchors(ins):
    op = partial(front.fault.dms.axes.op,ins)
    def row(p,*items):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    for pc in (0x2ba12,0x3b158):
        row(pc,'call 0xef1c')
    row(0xef1c,'push r16','push r17','push r28','push r29','in r16, 0x3f','cli ')
    row(0x9f5e,'lds r24, 0x04d1','and r24, r24','breq .+8','sts 0x04d1, r1','call 0x3338e')
    row(0x3339c,'call 0x32a56')
    row(0x32dfc,'call 0x7b70')
    row(0x7ece,'jmp 0xa70c')
    row(0xa70c,'push r28','in r28, 0x3f','cli ')
    row(0x933a,'and r24, r24','breq .+46')
    row(0x97da,'ldi r24, 0x00','rjmp .-1138')
    row(0x9368,'call 0x2064a','lds r25, 0x0439','andi r25, 0xe3','sts 0x0439, r25',
        'cpse r24, r1','rjmp .+8','sts 0x0438, r1','sts 0x043a, r1',
        'out 0x3f, r17','cpse r24, r1','rjmp .+1514')
    row(0x30eb0,'in r25, 0x3f','cli ','lds r18, 0x168b','lds r19, 0x168c',
        'or r18, r19','breq .+20')
    row(0x30ed4,'ldi r24, 0x00','out 0x3f, r25','ret ')
    row(0x206b2,'call 0x30eb0','and r24, r24','breq .-92')
    row(0x2065e,'ldi r24, 0x00','rjmp .+198')
    row(0x20728,'pop r29','pop r28','pop r17','pop r16','ret ')


def strain(g,r,c):
    """The result at 0x936c is zero on each incoming edge."""
    chain,local = grant.duty.chain,grant.duty.local
    assert g[0x30ebe]=={0x30ec0,0x30ed4}
    assert local(g,[0x30eb0],{0x30ebe:0x30ed4})=={
        0x30eb0,0x30eb2,0x30eb4,0x30eb8,0x30ebc,0x30ebe,0x30ed4,0x30ed6,0x30ed8}
    chain(r,0x206b2,0x206b6,0x206b8)
    assert c[0x206b2]==0x30eb0 and g[0x206b8]=={0x2065e,0x206ba}
    context = local(g,[0x2064a],{0x206b8:0x2065e})
    assert 0x206b2 in context and {p for p in context if not g[p]}=={0x20730}
    assert r[0x20728]&context=={0x20660}
    chain(r,0x2065e,0x20660)
    chain(r,0x20728,0x2072a,0x2072c,0x2072e,0x20730)
    assert r[0x936c]=={0x933c,0x97dc,0x9368} and c[0x9368]==0x2064a
    chain(r,0x933a,0x933c)
    chain(r,0x97da,0x97dc)
    chain(r,0x936c,0x9370,0x9372,0x9376)
    assert r[0x9382]=={0x9378,0x937e}
    chain(r,0x9376,0x9378)
    chain(r,0x9376,0x937a,0x937e)
    chain(r,0x9382,0x9384,0x9386)
    assert g[0x9384]=={0x9386,0x9388}


def routes(ins,g,r,c):
    anchors(ins)
    strain(g,r,c)
    front.fault.reject_changes(anchors,ins,{0x2ba12:'0xef1e',0x3b158:'0xef20',0x9f64:'.+6',
                                            0x9f5e:'r24, 0x04d0',0x7ece:'0xa70e',
                                            0x97da:'r24, 0x01',0x9384:'r25, r1',
                                            0x2065e:'r24, 0x01',0x30eb4:'r18, 0x168c'})
    assert r[0xef1c]=={0x2ba12,0x3b158} and c[0x2ba12]==c[0x3b158]==0xef1c
    grant.duty.chain(r,*range(0xef1c,FEED+2,2))
    grant.duty.chain(r,0x9f5e,0x9f62,0x9f64,0x9f66,0x9f6a,0x3338e)
    assert r[FEATURE]=={0x3339c} and g[0x9f64]=={0x9f66,0x9f6e}
    assert r[0xa70c]=={0x7ece,0x24c4e,0x25742}
    grant.duty.chain(r,0xa70c,0xa70e,MOTOR)
    roots = {d.HEAD,*d.ENTRY.values()}
    skip = grant.ack.NORMAL|front.MOTION|front.HOT|front.PAUSE|front.FAILURE
    graph = ins,g,r,c
    assert {FEED,0x2ba12}<=grant.ack.paths(graph,roots,skip)
    cold,safe = grant.restrict(graph,roots,skip)
    assert not {0xef1c,FEED,0x2ba12,0x3b158}&cold
    assert r[0x7b70]&safe=={0x32dfc} and r[0xa70c]&safe=={0x7ece}
    assert {pressure.CLI,MOTOR,FEATURE,front.WAIT,0x22b16,0x9d1e}<=safe
    def allowed(extra,omit):
        edges = g|{grant.TICK:{0x70e4},grant.TEST:{0xe40a}}|extra
        return grant.ack.paths((ins,edges,r,c),roots,skip|omit)
    assert MOTOR not in allowed({},{0x32dfc})
    quiet = allowed({0x9f64:{0x9f6e}},set())
    assert not {FEATURE,pressure.CLI,0x32dfc,MOTOR}&quiet
    assert {front.WAIT,0x22b16,0x9d1e}<=quiet
    still = allowed({0x9f64:{0x9f6e},0x9384:{0x9388}},set())
    assert {0x9d1c,0x9d1e,0x1331e,0xa95a,0x277e4}.isdisjoint(still)
    # Keep the entire dispatcher prologue and all comparison prefixes.
    prefix = set(range(d.MACHINE,0xafb8,2))
    def record(p):
        prefix.add(p)
        return front.fault.dms.axes.op(ins,p)
    assert {m:d.dispatch(record,g,m) for m in d.ENTRY}==d.ENTRY
    assert min(prefix)==d.MACHINE and not prefix&c.keys()
    return still|prefix


def refine(combine,rows,arcs,stop,prices,profile):
    assert front.HEAT in stop and not {FEED,MOTOR,pressure.CLI}&stop
    kept = combine(rows,arcs,stop|{FEED},prices)
    quiet = combine(rows,arcs,stop|(rows.keys()-profile),prices)
    return kept,quiet


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Active assertions required')
    prior,combine = front.routes,front.combine
    cases,counts = [],[]
    def check(*args):
        with patch.object(front,'routes',prior):
            base = grant.linked(*args)
        assert base['excluded']==hex(front.HEAT)
        counts.append(routes(*args))
        return prior(*args)
    def capture(rows,arcs,stop,prices):
        if front.HEAT in stop and pressure.CLI in prices:
            cases.append(refine(combine,rows,arcs,stop,prices,counts[0]))
        return combine(rows,arcs,stop,prices)
    with patch.object(front,'routes',check),patch.object(front,'combine',capture):
        base = pressure.run(root,archive,traces)
    (kept,idle),(other,queued) = cases
    assert kept==other and kept[0]==(274,['0x32fe2'])
    assert idle[0]==(208,['0x9fe0']) and queued[0]==(199,['0x22b16'])
    assert [tuple(t for t,_ in row) for row in (kept,idle,queued)]==[WATCHDOG,CURVE,QUEUED]
    count, = counts
    assert len(count)==33165
    return dict(build=base['build'],noFeed=kept,noFeature=idle,noFeatureQueued=queued,
                quietAddresses=len(count),conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXFEED',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
