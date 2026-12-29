"""X44. Last Timer1 between stationary advance release and the next compare."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from functools import partial
from pathlib import Path
import json
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_last as last
from joint import wait_clear as clear

live = clear.live
pair = live.pair
PRE = (0x312c4,0x312c6,0x312c8)
MASK,PROBE,ENABLE = 0x312c8,0x2ee12,0x2ee72
RESUME,READ = 0x3131c,0xe8fa
PLACES = (0,2,4,6,11,12,13,18,20,22,23,25,26,28,29,31,36)


def clock():
    """Share the physical Timer1 phase. Count through the later of two read ends."""
    # The short stationary return requests 1000. The sample comes
    # after the A selection when A is nested in the return.
    for phase in range(60001):
        top = max(1000,(phase+160) & 65535)
        assert phase+115<top<61000
        assert top+1-phase==max(1001-phase,161)
    return dict(short=1000,clamp=160,sample=2,untilCompare=163)


def cut(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    h = last.stationary(g,start,ins,irq)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    node = partial(last.retire.node,h)
    op = partial(last.rearm.operation,ins)
    closed = irq['admission_blocked_states'](g,ins)
    # Require the activation of the E timer in the zero-lead call
    # from this very finishQueuedSegment. Earlier calls have a
    # different return stack even at identical instructions.
    def here(pc):
        point, = [v for v in h if v[0]==pc and v[1]==(0xe8d0,0x2d0a6,0x31318)]
        return point
    arm,sample = here(ENABLE),here(PROBE)
    begin,lock,first,cli,done = map(node,(last.ENTRY,MASK,RESUME,last.CLI,last.RETI))
    assert [op(p) for p in (*PRE,PROBE,ENABLE,0x31318,0x3131a)]==[
        ('ldd','r26, z+58'),('ldd','r27, z+59'),('cli',''),
        ('in','r18, 0x26'),('sts','0x006e, r19'),('sei',''),('pop','r15')]
    assert ins[0x2d0a2][1]=='call' and irq['target'](ins[0x2d0a2][2])==0x312a8
    for p in (0x2d0a2,*PRE):
        assert not nx.has_path(nx.restricted_view(h,[node(p)],[]),begin,arm)
    assert not nx.has_path(nx.restricted_view(h,[sample],[]),begin,arm)
    assert not nx.has_path(nx.restricted_view(h,[first],[]),arm,done)
    for p,q in zip(PRE,PRE[1:]):
        assert set(h[node(p)])=={node(q)} and cost(node(p),node(q))==2
        assert node(p) not in closed
    head = clear.path(h,lock,first,{},cost,0)
    assert set(head)-closed=={lock,first}
    assert (head[sample],head[arm],head[first])==(151,199,209)
    # The last X SBI is a hypothesis, not a required instruction of
    # every path to finishQueuedSegment (there are also retries).
    x = [v for v in h if v[0]==0x2d65e]
    assert len(x)==3 and op(0x2d65e)[0]=='sbi'
    weight = lambda u,v,data:cost(u,v)
    assert all(nx.shortest_path_length(h,v,lock,weight=weight)==291 for v in x)
    to_arm = nx.shortest_path_length(h,begin,arm,weight=weight)
    assert to_arm>=384 and nx.shortest_path_length(h,arm,first,weight=weight)==10
    # Even the earliest return is later than the latest fresh
    # compare flag. Allow a full extra clock at the IN endpoint.
    assert nx.shortest_path_length(h,sample,first,weight=weight)==17
    assert nx.shortest_path_length(h,first,done,weight=weight)+5==218
    assert 17+218>3*64+1
    # The graph unions both queue lengths and both sticky flag
    # decisions. Keep even the infeasible paths for the upper bound.
    tail = clear.path(h,first,None,{},cost,0)
    seats = sorted(v for u,v in tail.items() if u not in closed)
    assert tuple(seats)==PLACES and tail[cli]==seats[-1] and tail[done]==308
    assert {v[0] for v in tail if not h[v]}=={last.RETI}
    assert [op(p) for p in (READ,0xe8fe,0xe902,0xe904,0xe906,0xe908,
                             0xe90c,0xe90e,0xe912,0xe916,0xe920)]==[
        ('lds','r24, 0x0084'),('lds','r25, 0x0085'),('subi','r24, 0x60'),
        ('sbci','r25, 0xff'),('cp','r24, r12'),('cpc','r25, r13'),
        ('movw','r24, r12'),('sts','0x0089, r25'),('sts','0x0088, r24'),
        ('sbis','0x16, 1'),('sbis','0x16, 1')]
    assert ins[0xe90a][1]=='brcc' and irq['target'](ins[0xe90a][2])==0xe90e
    assert 65536-0xff60==160
    paths = []
    for line in nx.all_simple_paths(h,first,done):
        pcs = [v[0] for v in line]
        assert pcs.count(READ)==1 and pcs.index(last.CLI)<pcs.index(READ)<pcs.index(0xe912)
        assert all(v in closed for v in line[pcs.index(last.CLI)+1:])
        assert 0x2d108 in pcs and 0xe8f8 in pcs
        total = [0]
        for u,v in zip(line,line[1:]):
            total.append(total[-1]+cost(u,v))
        assert tuple(t for v,t in zip(line,total) if v not in closed)==PLACES
        read = total[pcs.index(READ)]
        assert total[-1]+5-read<=115
        paths.append(read)
    assert (len(paths),max(paths))==(112,207)
    return dict(nodes=len(h),release=head[first],probe=head[sample],enable=head[arm],
                prefix=to_arm,places=seats,paths=len(paths),untilRead=max(paths),
                rest=tail[done]+5,clock=clock())


def image(args):
    result = []
    def observe(g,start,ins,irq):
        result.append(cut(g,start,ins,irq))
        return clear.ORIGINAL(g,start,ins,irq)
    with redirect_stdout(sys.stderr),patch.object(live.entry,'linked',observe):
        graph,pcs = live.linked(*args)
    assert len(result)==1 and set((*PRE,PROBE,ENABLE,RESUME,READ,last.CLI))<=set(pcs)
    return result[0],graph,pcs


def check(root,*paths,jobs=4):
    if not __debug__ or len(paths)!=4 or not 1<=jobs<=4:
        raise ValueError('Four X44 images, one to four jobs and assertions required')
    root,*paths = [Path(p).resolve() for p in (root,*paths)]
    pair.bind(paths)
    args = [(root,paths[0],k,p) for k,p in enumerate(paths)]
    with ProcessPoolExecutor(jobs) as pool:
        rows = list(pool.map(image,args))
    pair.bind(paths)
    assert all(r==rows[0] for r in rows)
    first,graph,pcs = rows[0]
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),graph=graph,
                returnPath=first,conditional=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
