"""X44 #2995. E wake delay after the thermal service, feature work still allowed."""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfeed as feed

front,pressure,grant,d = feed.front,feed.pressure,feed.grant,feed.d
CURVE = (243,269,274,279,281,295,300)
QUEUED = (243,244,246,247,249,251,253)
DISCARD,RETURN = 0x16ae6,0x16b28


def anchors(ins):
    op = partial(front.fault.dms.axes.op,ins)
    def row(p,*items):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(0x32fea,'call 0x1ebce','ldi r24, 0x08','call 0x1ec84','call 0x16ae4')
    row(0x1ec84,'push r28','push r29','ldi r30, 0x35','ldi r31, 0x0a',
        'ldd r25, z+16','or r24, r25','std z+16, r24','ld r28, z','ldd r29, z+1',
        'std z+1, r1','st z, r1','std z+3, r1','std z+2, r1','std z+14, r1',
        'call 0x1ec1e','movw r24, r28','pop r29','pop r28','ret ')
    row(0x16ae4,'sbiw r24, 0x00','breq .+64')
    row(RETURN,'ret ')
    row(0x32bae,'call 0x30d80','and r24, r24','brne .+2')
    row(0x30d80,'lds r24, 0x168f','and r24, r24','breq .+4','ldi r24, 0x01','ret ')


def routes(ins,g,r,c):
    anchors(ins)
    front.fault.reject_changes(anchors,ins,{0x1ec88:'r30, 0x36',0x1ec94:'r29, z+2',
        0x1eca4:'r24, r26',DISCARD:'.+62',0x30d80:'r24, 0x168b',0x32bb4:'.+4'})
    chain,local = grant.duty.chain,grant.duty.local
    chain(r,0x32fea,0x32fee,0x32ff0,0x32ff4)
    chain(r,0x16ae4,DISCARD)
    assert c[0x32ff0]==0x1ec84 and c[0x32ff4]==0x16ae4 and g[DISCARD]=={0x16ae8,RETURN}
    assert c[0x1eca0]==0x1ec1e
    reset = local(g,[0x1ec1e],{})
    assert len(reset)==35 and {p for p in reset if not g[p]}=={0x1ec82}
    assert not reset&c.keys() and ins[0x1ec82][1]=='ret'
    for p in reset:
        code,arg = front.fault.dms.axes.op(ins,p)
        assert code in {'or','cpi','breq','sbrs','ldi','brne','lds','andi','cpc',
                        'and','sts','rjmp','ret','brcc'}
        assert 'r28' not in arg and 'r29' not in arg
    chain(r,0x32bae,0x32bb2,0x32bb4)
    assert c[0x32bae]==0x30d80 and g[0x32bb4]=={0x32bb6,0x32bb8}
    # Keep both the feature test outcomes and all M dispatch prefixes.
    roots = {d.HEAD,*d.ENTRY.values()}
    skip = grant.ack.NORMAL|front.MOTION|front.HOT|front.PAUSE|front.FAILURE
    edges = g|{grant.TICK:{0x70e4},grant.TEST:{0xe40a},0x9384:{0x9388}}
    prefix = set(range(d.MACHINE,0xafb8,2))
    def record(p):
        prefix.add(p)
        return front.fault.dms.axes.op(ins,p)
    assert {m:d.dispatch(record,g,m) for m in d.ENTRY}==d.ENTRY
    assert min(prefix)==d.MACHINE and not prefix&c.keys()
    def profile(extra):
        return grant.ack.paths((ins,edges|extra,r,c),roots,skip)|prefix
    broad,queued = profile({}),profile({0x32bb4:{0x32bb8}})
    assert (len(broad),len(queued))==(35337,34528) and queued<broad
    assert {feed.FEATURE,pressure.CLI,0x32ff4,0x32bae,front.WAIT}<=queued
    assert not {grant.MANAGE,front.HEAT,feed.FEED,0x277e4,0x9d1c,0x9d1e}&broad
    assert {0x32dfc,feed.MOTOR}<=broad-queued
    return broad,queued


def price(ins,contexts,closed,sites,cost,target):
    from pwm_sample_state import edge_cycles
    feature = (feed.FEATURE,1)
    start, = (u for u in contexts[feature]['graph'] if u[0][0]==pressure.CLI and u[1])
    def solve(gates):
        @cache
        def walk(key,u,n):
            opening = int(u[1] and not u[2])
            if opening and not n:
                return 0
            ctx = contexts[key]
            child = ctx['calls'].get(u)
            p = u[0][0]
            assert p not in sites and (not child or child in closed)
            if p==DISCARD:
                assert key==(0x16ae4,0)
            if child==(0x16ae4,0):
                assert p==0x32ff4
            body = walk(child,contexts[child]['entry'],n-opening) if child else 0
            if not ctx['graph'][u]:
                assert key in closed and ins[p][1]=='ret'
                return cost(ins[p][1])
            return body+max(edge_cycles(ins,cost,target,u[0],v[0])+walk(key,v,n-opening)
                            for v in ctx['graph'][u] if gates.get(p,v[0][0])==v[0][0])
        return tuple(walk(feature,start,i) for i in range(1,8))
    old = {pressure.TEST:pressure.TAKEN}
    assert solve({})==(300,301,303,304,306,308,310)
    assert solve(old)==(274,275,277,278,280,282,284)
    reduced = solve(old|{DISCARD:RETURN})
    assert reduced==QUEUED
    return reduced


def refine(combine,rows,arcs,stop,prices,profile,discount):
    assert front.HEAT in stop and pressure.CLI in prices
    assert pressure.CLI in profile and not {feed.FEED,0x9d1e,0x277e4}&profile
    return combine(rows,arcs,stop|(rows.keys()-profile),prices|{pressure.CLI:discount})


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    prior,service,compare = feed.routes,pressure.service,feed.refine
    profiles,discounts,results = [],[],[]
    def check(*args):
        quiet = prior(*args)
        profiles.append(routes(*args))
        return quiet
    def capture(rows,ins,labels,contexts,closed,sites,cost,target,cumulative):
        before = service(rows,ins,labels,contexts,closed,sites,cost,target,cumulative)
        discounts.append(price(ins,contexts,closed,sites,cost,target))
        return before
    def extend(combine,rows,arcs,stop,prices,profile):
        args = combine,rows,arcs,stop,prices
        both, = profiles
        discount, = discounts
        results.append([refine(*args,p,discount) for p in both])
        return compare(*args,profile)
    with patch.object(feed,'routes',check),patch.object(pressure,'service',capture), \
         patch.object(feed,'refine',extend):
        base = feed.run(root,archive,traces)
    (broad,queued),control = results
    assert [broad,queued]==control
    assert [tuple(t for t,_ in row) for row in control]==[CURVE,QUEUED]
    assert broad[2]==(274,['0xa710']) and all(hex(pressure.CLI) in pcs for _,pcs in queued)
    return dict(build=base['build'],anyQueue=broad,queued=queued,conditional=True,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXWAKEFG',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
