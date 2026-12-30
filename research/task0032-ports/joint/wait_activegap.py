"""X44. Previous TX, E service in the last open instructions, then active X exit."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activepath as active, later

d,live = active.d,active.live
CAP,PLAIN = later.booking.heat.PROOF['heat']
END = active.CLI
GATE = 0xe438
LAST = 24
SLOTS = 204,205,206,409
TAIL = 501
GRID = (739,850,808,808)


def suffix(h,origins,blocked,cost,depth):
    """Walk previous instructions, requiring eligibility on every incoming edge."""
    if type(depth) is not int or depth<=0 or not origins:
        raise ValueError('Need a positive depth and nonempty set of origins')
    result = []
    row = {u:0 for u in origins}
    for _ in range(depth):
        previous = {}
        for u,t in row.items():
            assert h.pred[u]
            for v in h.pred[u]:
                assert v not in blocked
                assert v[0] not in (0x2ee10,0x2ee6a,0x2ee6e,0x2ee72)
                previous[v] = max(previous.get(v,0),t+cost(v,u))
        result.append(max(previous.values()))
        row = previous
    return result


def linked(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    active.anchors(ins,irq)
    blocked = irq['admission_blocked_states'](g,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    def gate(rules):
        return nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    view = gate(later.txready.adc.MOVING)
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    first, = (u for u in h if u[0]==later.ENTRY)
    sites = {u for u in h if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    assert later.booking.history(ins,irq,g,start)==later.AFTER==2321
    assert later.late.transmitter(ins,irq)==(34,32) and 8+34==later.WRITE==42
    tails = later.suffixes(h,first,sites,blocked,cost)
    prior = later.offered(tails[END],84)
    assert prior['maxElapsed']==2129 and prior['iterations'][-1]==(2129,7,8)
    assert later.offered(tails[active.JUMP],84)['maxElapsed']<=2129
    motion = gate(active.RULES)
    pulse = {u for u in nx.descendants(motion,start) if u[0]==active.X}
    assert len(pulse)==3
    following = set().union(*(nx.descendants(motion,u) for u in pulse))
    branch = motion.subgraph(following)
    origins = {u for u in following-blocked if u[0]==END}
    assert len(origins)==1
    ticks = suffix(branch,origins,blocked,cost,LAST+1)
    assert ticks[:10]==list(range(2,12)) and ticks[-2:]==[42,44]
    jumping = {u for u in following-blocked if u[0]==active.JUMP}
    assert len(jumping)==1 and {v for u in jumping for v in motion[u]}==origins
    assert suffix(branch,jumping,blocked,cost,LAST)==[v-2 for v in ticks[1:]]
    assert active.tails(motion,origins,blocked,cost,ins,set())=={END:{0:TAIL}}
    # The next Timer1 sees the same active queue, but may be a pure continuation.
    regular = active.NORMAL | later.txready.adc.MOVING | {0xebea:0xebec,0x313d8:0x313da}
    omit = blocked|{u for u in g if u[0]==0xe7ba}
    fresh,used = active.openings(gate(regular),{start},omit,cost,4)
    assert tuple(t+10 for t in fresh)==SLOTS
    assert {u[0] for u in used-omit}=={0xe7a4,0xe7a6,0xe7a8}
    assert not {0x2ee10,0x2ee6a,0x2ee6e,0x2ee72,0x2d450} & {u[0] for u in used}
    return dict(suffix=ticks,before=prior['iterations'],fresh=SLOTS,states=len(used))


def graph(args):
    rows = []
    original = live.entry.linked
    def inspect(g,start,ins,irq):
        rows.append(linked(g,start,ins,irq))
        return original(g,start,ins,irq)
    with patch.object(live.entry,'linked',inspect):
        _,pcs = live.linked(*args)
    result, = rows
    return result,pcs


def phases(elapsed):
    """Find all common phases admitting a prior B flag strictly after P."""
    if type(elapsed) is not int or not 1<=elapsed<4032:
        raise ValueError('Bad lookback')
    common = live.rx.COMMON
    previous = []
    for o in range(1,16385):
        b = 1+(o+63)%4096
        assert bool(common>>(o-1)&1)==(min(o,b)>=1532)
        if b-4096>-elapsed and min(o,b)>=1532:
            previous.append((o,b))
    # A previous B must win before TX. Keep even the boundary at t=0.
    return dict(count=len(previous),earliest=min(min(t) for t in previous))


def bounds(elapsed,own,mode):
    """Use only the last A's RETI and the remaining work before the target TX."""
    if (mode not in ('absent','plain','sync') or type(own) is not int or own<0
            or type(elapsed) is not int or not 1<=elapsed<=2129):
        raise ValueError('Bad predecessor')
    n = (elapsed+84-1)//640
    budget = PLAIN if mode=='plain' else GRID
    grid = max(max(budget),budget[0]+87) if mode!='absent' else 0
    age = own+grid+n*82
    return dict(earliestA=2321-age,previousAge=age,grid=grid,rx=n,
                quiet=1532 if mode=='absent' else 4096+1-elapsed-64)


def schedules(points,fresh,tx,first_a,first_t,quiet):
    """A can win only after its deadline. Timer1 may enter at any foreground slot."""
    if (any(type(t) is not int or t<1 for t in (*points,*fresh,tx,first_a,first_t,quiet))
            or len(points)!=len(fresh) or len(points)!=4 or quiet>2470
            or any(t>=u for row in (points,fresh) for t,u in zip(row,row[1:]))):
        raise ValueError('Bad prices')
    seen = []
    def visit(base,slots,k,done,used,nested):
        t = base+slots[k]+82*done+231*used
        seen.append((done,t))
        if t>=quiet or t+33>=(done+2)*640:
            return False
        # RX wins at this opportunity, or one competitor wins instead.
        rx = t+82<(done+1)*640 or (done<2 and visit(base,slots,k+1,done+1,used,nested))
        a = used or t<first_a or visit(base,slots,k+1,done,True,nested)
        timer = nested or t<first_t or visit(base+slots[k],fresh,0,done,used,True)
        return bool(rx and a and timer)
    covered = visit(tx+TAIL,points,0,0,False,False)
    return dict(covered=covered,first=max(t+33 for n,t in seen if not n),
                last=max(t for n,t in seen),visits=len(seen))


def group(data,recent,tx,previous):
    sites = [(u,v) for u,v in data if u in (active.JUMP,END) and v in d.BED]
    assert len(sites)==9 and {v for u,v in sites if u==END}==set(d.BED)
    assert min(row['earliestA'] for row in previous.values())>tx+2
    # At JUMP the old Timer1 has one further opportunity at +2. RX1 wins.
    assert tx+2+82<640
    results = {}
    for mode,r in previous.items():
        def attempt(floor,quiet):
            checks = {}
            for v in d.BED:
                values = active.slow.openings(v,recent)
                if quiet and (mode=='sync' or v==GATE):
                    values = CAP[v][:4]
                checks[v] = schedules(values,SLOTS,tx,r['earliestA'],floor,r['quiet'])
            return dict(open=[hex(v) for v,c in checks.items() if not c['covered']],
                        first=max(c['first'] for c in checks.values()),last=max(c['last'] for c in checks.values()))
        quiet = attempt(1,True)
        assert not quiet['open']
        if mode=='sync':
            results[mode] = dict(priorSync=quiet)
        else:
            threshold = tx+TAIL+active.slow.openings(GATE,recent)[0]+1
            full = attempt(threshold,False)
            control = attempt(threshold-1,False)
            assert not full['open'] and control['open']==[hex(GATE)]
            assert attempt(1,False)['open']==[hex(GATE)]
            results[mode] = dict(firstT=threshold,full=full,immediate=attempt(1,False),quiet=quiet)
    return dict(priced=len(sites),pairs=sum(v in d.BED for u,v in data),modes=results)


def check(source,progress,images,cache,jobs=4):
    if not __debug__ or len(images)!=4 or type(jobs) is not int or not 1<=jobs<=4:
        raise ValueError('Need assertions, four images and 1 to 4 workers')
    root,folder,*paths = (Path(p).resolve() for p in (source,cache,*images))
    report = d.accept.checked(Path(progress).read_bytes(),d.accept.p.sources())
    dispatch = active.bundle.read('dispatch',(folder/'dispatch.json').read_bytes())
    slow = active.bundle.read('slowgrant',(folder/'slowgrant.json').read_bytes())
    assert d.p.sources(root)==dispatch['source']==slow['source']
    assert dispatch['groups']==d.project(report,set(d.HOT))
    d.pair.bind(paths)
    args = [(root,paths[0],i,p) for i,p in enumerate(paths)]
    with ProcessPoolExecutor(jobs) as pool:
        rows = list(pool.map(graph,args))
    d.pair.bind(paths)
    assert len(rows)==4 and all(v==rows[0] for v in rows)
    linked,pcs = rows[0]
    elapsed = linked['before'][-1][0]
    geom = phases(elapsed)
    assert geom['earliest']==1904
    assert CAP[GATE][:4]==(392,394,396,398) and PLAIN==(584,695,653,653)
    assert elapsed+1920+1567+691<8192 and 691+12501*256+8192<65536*256
    previous = {m:bounds(elapsed,linked['suffix'][LAST-1],m) for m in ('sync','plain','absent')}
    assert [r['earliestA'] for r in previous.values()]==[1183,1338,2033]
    assert all(r['rx']==3 for r in previous.values())
    control = bounds(elapsed,linked['suffix'][LAST],'sync')
    assert control['earliestA']==1181
    assert not schedules(CAP[GATE][:4],SLOTS,84,1181,1,1904)['covered']
    groups = {}
    for row in report['models']:
        which,tx,floor = row['model']
        if floor==1:
            data = d.pairs(row['regular'])
            groups[which+str(tx)] = group(data,which=='recent',tx,previous)
    assert len(groups)==4
    return dict(builds=list(d.pair.ORDER),source=dispatch['source'],progress=d.accept.RESULT,
                linked=linked,graphAddresses=len(pcs),phase=geom,history=previous,groups=groups,
                conditional=True,prepared=True,firstGapOnly=True,unconditionalPairReduction=0,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('progress')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--cache',required=True)
    parser.add_argument('--jobs',type=int,default=4)
    print(json.dumps(check(**vars(parser.parse_args())),sort_keys=True))
