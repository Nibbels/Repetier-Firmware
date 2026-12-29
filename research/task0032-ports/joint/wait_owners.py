"""X44. Queue and E access in ordinary Timer1 waits and their nested services."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
import json
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_irq_objects as objects
from joint import wait_clear as clear

live,idle = clear.live,clear.idle
E = set(range(0xa35,0xa46))
QUEUE = set(range(0xc63,0x1690))
ACTIVE = {0x168b,0x168c}
RELAX,COUNT = 0xa39,0x168f
CLOCK = {0x35,0x46,0x47,0x6e}
WATCH = QUEUE|E|CLOCK
VECTORS = (21,22,23,25,26)


def accesses(ins,pcs):
    """No pointer accesses in this slice. Account for the I/O address offset."""
    reads,writes = {},{}
    for pc in sorted(pcs):
        op,arg = idle.operation(ins,pc)
        assert op not in ('st','std','ld','ldd','xch','las','lac','lat')
        if op in ('out','sbi','cbi','sts'):
            a = int(arg.split(',')[0],0)+(0 if op=='sts' else 32)
            if a in WATCH:
                writes[pc] = a
        if op in ('lds','in','sbic','sbis'):
            a = int(arg.split(',')[op in ('lds','in')],0)+(0 if op=='lds' else 32)
            if a in WATCH:
                reads[pc] = a
    return reads,writes


def timer(g,start,ins,irq):
    assert idle.idle(g,ins,irq)==(662,676)
    op = lambda pc:idle.operation(ins,pc)
    assert op(0xe7c4)[0]=='brne' and irq['target'](ins[0xe7c4][2])==0xe7c8
    assert [op(p) for p in (0xecd6,0xecda,0xebec,0xebf0,0xec02,0xec06,0xec08)]==[
        ('cpse','r24, r1'),('ldi','r19, 0xb8'),('lds','r24, 0x168f'),
        ('cpse','r24, r1'),('lds','r24, 0x0a39'),('subi','r24, 0x01'),('sts','0x0a39, r24')]
    gates = idle.FRESH|idle.IDLE
    def reachable(choice):
        h = nx.subgraph_view(g,filter_edge=lambda u,v:choice.get(u[0],v[0])==v[0])
        return h.subgraph(nx.descendants(h,start)|{start})
    both = reachable(gates)
    regular = reachable(gates|{0xe7c4:0xe7c6})
    split = reachable(gates|{0xe7c4:0xe7c8})
    assert set(both)==set(regular)|set(split)
    assert all(any(v[0]==gates[u[0]] for v in g[u]) for u in both if u[0] in gates)
    # Condition on actually taking the wait edge. Do not select
    # either outcome of the line-count test to infer independence.
    left, = [v for v in regular if v[0]==0xecd6]
    right, = [v for v in regular[left] if v[0]==0xecda]
    early = nx.ancestors(regular,left)|{left}
    late = nx.descendants(regular,right)|{right}
    assert start in early and early.isdisjoint(late)
    wait = regular.subgraph(early|late)
    rows = {}
    for name,h in [('regular',regular),('split',split),('wait',wait)]:
        pcs = {u[0] for u in h}
        assert {u[0] for u in h if not h[u]}=={0xe6a2}
        reads,writes = accesses(ins,pcs)
        assert 0x2ee72 not in pcs and 0x2ee78 not in pcs
        assert {a for a in reads.values() if a in CLOCK}=={0x35,0x6e}
        if name=='regular':
            assert {a for a in reads.values() if a in E}=={0xa37,0xa38,RELAX}
            assert {a for a in reads.values() if a in QUEUE}==ACTIVE|{COUNT}
            assert writes=={0xec08:RELAX}
        else:
            assert not writes and not E.intersection(reads.values())
            assert QUEUE.intersection(reads.values())==ACTIVE
            assert not {0xebec,0xed04}.intersection(pcs)
        rows[name] = [len(h),len(pcs)]
    assert rows==dict(regular=[1218,977],split=[1061,869],wait=[1189,948])
    return rows


def nested(code):
    """Account for direct stores and the independent X/Y/Z store analysis."""
    rows = {}
    for v in VECTORS:
        _,pcs,_,_,indirect = objects.irq.audit(code,v)
        ptr = objects.walk(code,v)
        assert ptr.keys()==indirect-objects.irq.FRAME_STORES
        assert all(objects.expected()[p]==values for p,values in ptr.items())
        stores = {p:objects.word(code,p+2) for p in pcs if objects.word(code,p)&0xfe0f==0x9200}
        # Queue and ExtrusionOutput are above the I/O range.
        affected = (set(stores.values()).union(*ptr.values())) & (E|QUEUE|{0x6e})
        if v==21:
            assert affected=={0xa35,0xa36,0xa3e,0xa3f,0xa40,0xa41,0xa42,0x6e}
            assert ptr=={0xda46:{0xa36},0xda48:{0xa35}}
        else:
            assert not affected
        rows[str(v)] = [len(pcs),len(stores),len(indirect)]
    return rows


def image(args):
    got = {}
    read = live.pair.read
    def sample(*args):
        img = read(*args)
        assert img.symbols['PrintLine::queue']==0x800000+min(QUEUE)
        assert img.sizes['PrintLine::queue']==len(QUEUE)
        assert img.symbols['Printer::extrusionOutput']==0x800000+min(E)
        assert img.sizes['Printer::extrusionOutput']==len(E)
        got['nested'] = nested(img.flash)
        return img
    def observe(*args):
        got['timer'] = timer(*args)
        return clear.ORIGINAL(*args)
    with redirect_stdout(sys.stderr),patch.object(live.pair,'read',sample),patch.object(live.entry,'linked',observe):
        graph,pcs = live.linked(*args)
    assert set(got)=={'timer','nested'} and len(pcs)==8679
    return got,graph,pcs


def check(root,*paths,jobs=4):
    if not __debug__ or len(paths)!=4 or not 1<=jobs<=4:
        raise ValueError('Active assertions, four images and one to four workers required')
    root,*paths = [Path(p).resolve() for p in (root,*paths)]
    live.pair.bind(paths)
    args = [(root,paths[0],k,p) for k,p in enumerate(paths)]
    with ProcessPoolExecutor(jobs) as pool:
        rows = list(pool.map(image,args))
    live.pair.bind(paths)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    first,graph,pcs = rows[0]
    return dict(builds=list(live.pair.ORDER),graphAddresses=len(pcs),paths=first,
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
