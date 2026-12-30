"""X44 #2995. First waiting RX at the final heater frame of the G28 prelude."""
from contextlib import redirect_stdout
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpair as pair

origin,t,w,pub = pair.origin,pair.t,pair.origin.w,pair.publish
FG,RX = pair.FG,t.RX
FIRST,LAST = 62*t.STEP,63*t.STEP
CLEAR = {0xe858:0xe85a,0xe862:0xe864,0x31076:0x31078,0x3108c:0x3108e}


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xdbf4,'lds r25, 0x07ed','and r25, r25','breq .+32','lds r18, 0x009a')
    row(0xe858,'sbis 0x16, 1','rjmp .+6','ldi r18, 0x01','sts 0x020c, r18',
        'sbis 0x16, 1','rjmp .+1194')
    row(0x310b0,'lds r24, 0x0aa2','cpse r24, r1','rjmp .+92',
        'lds r24, 0x0486','cpse r24, r1','rjmp .+84')
    row(0x310f0,'brne .+54')


def heater(g,start,ins,cost,target):
    """Same full COMPB graph and frame classification as wait_rxpublish."""
    from pwm_sample_state import edge_cycles
    checks = (0xe158,0xe166,0xe170,0xe17e,0xe18c,0xe19a,0xe1b8,0xe1c4,0xe1d0,0xe1dc)
    quiet = {0xdf9c,0xe1a8,0xe1f2,0xe22e,0xe150,*(p+4 for p in checks)}
    exclude = pub.q.STOP|pub.q.SYNC|{0xde68,0xdefc,0xe020}|pub.cuts(25473)|quiet
    order = list(nx.topological_sort(g))
    assert len(order)==17013 and exclude<={u[0] for u in order}
    for pc,prior in [(0xdbf8,0xdbf4),(0xdbfa,0xdbf8),(0xdbfc,0xdbfa)]:
        assert {v[0] for u in g if u[0]==pc for v in g.pred[u]}=={prior}
    def charge(blocked):
        best = {start:8}
        returns = []
        for u in order:
            if u not in best or u[0] in blocked:
                continue
            if not g[u]:
                assert ins[u[0]][1]=='reti'
                returns.append(best[u]+cost('reti'))
            for v in g[u]:
                dt = edge_cycles(ins,cost,target,u,v)
                best[v] = max(best.get(v,0),best[u]+dt)
        return max(returns)
    assert charge(exclude)==pub.QUIET[-1]==381
    return charge(exclude|{0xdbfc})


def timers(root,archive):
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    t.epoch.paths(code,ins,irq)
    origin.anchors(ins)
    origin.arm.anchors(ins)
    anchors(ins)
    w.fault.reject_changes(anchors,ins,{0xdbf4:'r25, 0x07ec',0xdbfa:'.+30',
        0xe858:'0x16, 0',0xe864:'.+1192',0x310f0:'.+52'})
    h,_ = w.work.phase.irq_graph(code,17)
    assert CLEAR.items()<={(u[0],v[0]) for u,v in h.edges}
    curves = {}
    for key in w.CASES:
        g = w.restrict(h,w.ORIGIN,key)
        head,slots,tail = origin.measure(g,op,cost,key)
        assert slots==dict(idle=10,retry=36,resume=10,retire=17)[key]
        curves[key] = w.curves(g,op,cost)
        if key=='retry':
            continue
        def node(pc):
            u, = (u for u in g if u[0]==pc)
            return u
        # A previous TOP shorter than 2,000 needs a separate entry check.
        probe = node(0xe83c)
        assert w.END not in nx.descendants(nx.restricted_view(g,[probe],[]),w.START)
        if key=='retire':
            assert 8+nx.shortest_path_length(g,w.START,probe,weight='weight')==512
        if key=='resume':
            assert 8+nx.dag_longest_path_length(g.subgraph(nx.ancestors(g,probe)|{probe}))==1038
        if key=='idle':
            assert {u[0] for u in g.pred[node(0x31090)]}=={0x31076,0x3108c}
            reduced = w.restrict(h,w.ORIGIN|CLEAR,key)
            refined = w.curves(reduced,op,cost)
            assert refined['ret'][:2]==[592,593]
            prior = nx.restricted_view(g,[node(origin.DUE)],[])
            assert 8+nx.dag_longest_path_length(prior.subgraph(nx.ancestors(prior,w.END)|{w.END}))+5==1052
            curves[key]['ret'] = refined['ret']
    assert [curves[k]['full'] for k in ('idle','resume','retire')]==[1232,1153,1356]
    assert all(v['old'][1]<=434 and v['fresh'][1]<=203 for v in curves.values())
    return {k:v['ret'][:2] for k,v in curves.items()}


def calendar():
    table = pub.poll.calendar(63)
    assert (FIRST,LAST,table['through'])==(39680,40320,41599)
    assert [x['flag'] for x in table['b'][-4:]]==[28049,32145,36241,40337]
    assert [x['flag'] for x in table['o'][-2:]]==[19793,36177]
    assert max(x['cycles'] for x in table['o'])<=RX==82
    assert max(pub.QUIET)==493 and pub.QUIET[-2]==493
    assert [t.carry.flags(i,1,True) for i in (62,63)]==[[(657,397)],[(17,397)]]
    assert t.wall()['lookback']==1919 and 32145+1919<34835 and 36241+1919<FIRST
    return table


def timing(lo,hi):
    """Tight physical-clock premise from wait_rxphase. Keep all guard lifts."""
    if type(lo) is not int or type(hi) is not int or not 34835<=lo<=hi<=34866:
        raise ValueError('Require the fourth Z deadline with all credits')
    table = calendar()
    assert pair.before_idle()['probe']==34156 and origin.F11==32999
    assert t.epoch.state(4)==11 and t.PERIOD==3001
    assert t.epoch.RISES[-1]-t.epoch.START+17*t.PERIOD==43837
    assert lo-1+13*t.PERIOD>43837>table['through']
    cut = FG[0]+6
    assert cut==214 and FG[1]==210 and t.READ==33
    # Until s there are no B services beyond 36241. One carry plus at
    # most 17 nested selections. Count all earlier B that may still overlap.
    def early_retire(start,until):
        n = sum(start-1919<=r['flag']<LAST for r in table['b'])
        return until+cut+1356+18*RX+n*(493-RX)
    early = max(early_retire(17994,30000),early_retire(30001,hi))
    assert early<FIRST
    # Bound entry to the temporary TOP for both kinds of short interval.
    light = cut+RX+202
    heavy = cut+493+202
    resume = max(hi,origin.F11+937+cut+11*RX+133)
    nominal = origin.F11+t.PERIOD
    assert light<min(512+128,nominal-resume)
    assert heavy<min(lo-origin.F11,36177-hi,36177-resume)
    assert 115<128 and heavy<2000
    assert resume+1153+cut+11*RX+493-RX<FIRST
    assert nominal+t.PERIOD==39001 and nominal+2*t.PERIOD>table['through']
    return dict(earlyRetire=early,resume=resume,nominal=nominal)


def ages(price,ret,bounds):
    if price!=368 or type(price) is not int:
        raise ValueError('Expected linked bed-off price for B25473')
    common = 73+price+t.READ
    ages = {k:common+max(434,max(r[0]+FG[1],r[1]+FG[0])+(203 if k=='retry' else 0))
            for k,r in ret.items()}
    assert set(ages)==set(w.CASES) and max(ages.values())<=t.LIMIT
    # The first ordinary call after F11 may have a successor. Bound the
    # complete pair from its own flag or from the preceding continuation.
    one = 6+FG[0]+11*RX
    suffix = 1232+one+(493-RX)+FG[1]+price+203+t.READ
    direct = bounds['nominal']+suffix
    guarded = bounds['resume']+1038+one+133+suffix-1232+1052
    assert max(direct,guarded)<=FIRST+t.LIMIT
    return dict(old=ages,direct=direct,guarded=guarded)


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Active assertions required')
    original,seen = pub.prices,[]
    def inspect(*args):
        seen.append(heater(*args))
        return original(*args)
    with redirect_stdout(sys.stderr),patch.object(pub,'prices',inspect):
        report = pub.run(root,archive,traces)
        assert report['quiet']==pub.QUIET
        ret = timers(root,archive)
    price, = seen
    bounds = timing(*origin.windows(12,0))
    return dict(build=2995,price=price,returns=ret,timing=bounds,ages=ages(price,ret,bounds),
                firstExcluded=[63,64],requiresFullCredit=True,conditional=True,
                earlierRxLossExcluded=False,serverProof=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXFRAME',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
