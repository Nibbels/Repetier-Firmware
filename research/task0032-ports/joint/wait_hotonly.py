"""X44. Empty queue and a physical E pulse during a channel-zero heater grant."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
import json
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import grant_clock as heat, wait_prior as prior, wait_vacant as empty

clear = empty.clear
live = clear.live
CHANNEL = {0xd254:0xd266,0xe4ea:0xe520}
NO_BED = {0xdbfa:0xdc1c}
FIRST_GRANT = {0xdbd8:0xdbf4,0xe4dc:0xe4e0,0xe528:0xe52c}
SHORT = {0x28410:0x28412}
LARGE = {0x2842e:0x28440}


def prices(ins,irq):
    def op(pc):
        name,args = heat.late.op(ins,pc)
        return name,', '.join(a.strip() for a in args.split(','))
    assert [op(p) for p in (0xe404,0xe4c6,0xe4dc,0xe4de,0xe514,0xe516,0xe536,0xe538)]==[
        ('mov','r17, r24'),('mov','r24, r17'),('cpse','r9, r1'),('rjmp','.+52'),
        ('movw','r22, r14'),('call','0xd252'),('mov','r24, r17'),('call','0xd252')]
    assert [op(p) for p in (0xe4c8,0xe4ca,0xe4cc,0xe4ce,0xe4d0,0xe4d2,0xe4d4,0xe4d8,0xe528)]==[
        ('ldi','r25, 0x00'),('movw','r30, r24'),('subi','r30, 0x14'),('sbci','r31, 0xf8'),
        ('movw','r12, r30'),('ld','r9, z'),('lds','r14, 0x0094'),('lds','r15, 0x0095'),('cpse','r9, r1')]
    assert op(0xdbd2)==('lds','r25, 0x07ec') and op(0xdbd6)==('and','r25, r25')
    assert op(0xdbd8)[0]=='breq' and irq['target'](ins[0xdbd8][2])==0xdbf4
    assert [op(p) for p in (0xdbf4,0xdbf8,0xd252,0xe4e8)]==[
        ('lds','r25, 0x07ed'),('and','r25, r25'),('and','r24, r24'),('and','r17, r17')]
    for pc,dest in (CHANNEL|NO_BED).items():
        assert op(pc)[0]=='breq' and irq['target'](ins[pc][2])==dest
    def cost(extra):
        return heat.price(ins,irq,heat.SNAPS[0]|extra)
    values = [cost(extra) for extra in ({},CHANNEL,NO_BED,CHANNEL|NO_BED)]
    assert values==[394,381,381,368]
    values += [cost(CHANNEL|FIRST_GRANT|bed) for bed in ({},NO_BED)]
    assert values[-2:]==[334,321]
    return values


def timer(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    edge = partial(edge_cycles,ins,irq['cost'],irq['target'])
    empty.verify(g,start,ins,irq)
    op = partial(heat.late.op,ins)
    assert [op(p) for p in range(0x28408,0x28410,2)]==[
        ('cpi','r18, 0x92'),('sbci','r19, 0x8e'),('sbci','r20, 0x01'),('cpc','r21, r1')]
    assert op(0x2842e)==('brcc','.+16') and irq['target'](ins[0x2842e][2])==0x28440
    source, = (u for u in g if u[0]==0xec26)
    def cost(route,extra):
        gates = (empty.TAIL|empty.entry.ROUTES[route]|empty.READY|empty.FLAGS|
                 empty.FUTURE|SHORT|extra)
        paths = clear.path(g,source,None,gates,edge,0)
        assert all(any(v in paths and gates.get(u[0],v[0])==v[0] for v in g[u])
                   for u in paths if g[u])
        last, = (u for u in paths if not g[u])
        assert ins[last[0]][1]=='reti'
        return paths[last]+5
    rows = [[cost(r,gates) for r in empty.ROUTES] for gates in ({},LARGE)]
    assert rows==[[570,587,593],[563,580,586]]
    wait = {0xecc0:0xecc4,0xecd6:0xecda}
    assert [op(pc) for pc in (0xecd2,0xecd6,0x31000)]==[
        ('call','0x1fdfa'),('cpse','r24, r1'),('call','0x1fdfa')]
    pos = wait|{0xecce:0xecd2,0x1fdfe:0x1fe00,0x30ffc:0x31000,0x28432:0x28436}
    neg = wait|{0xecce:0xecd0,0x1fdfe:0x1fe02,0x30ffc:0x30ffe,0x28432:0x28434}
    waiting = [cost('positive',pos|LARGE),cost('negative',neg|LARGE)]
    return rows,prices(ins,irq),waiting


def linked(args):
    result = []
    def visit(g,start,ins,irq):
        result.append(timer(g,start,ins,irq))
        return clear.ORIGINAL(g,start,ins,irq)
    with patch.object(live.entry,'linked',visit):
        _,pcs = live.linked(*args)
    own, = result
    return own,pcs


def example(root,inputs):
    _,img,ins,irq,edge = inputs
    h = prior.Hotend(img)
    tr = h.profile('first')
    first = next(t for pc,t,*_ in tr if pc==heat.CLI)
    last = next(t for pc,t,*_ in tr if pc==0xe414 and t>first)
    assert h.get(0x7ed)==0 and h.callsizes==[(0,250)]
    class Tracked(dict):
        def __getitem__(self,key):
            img.code[key]
            return super().__getitem__(key)
    assert prices(Tracked(ins),irq)[3]==368
    path = [(pc,t) for pc,t,*_ in tr if first<=t<=last]
    branches = set((a[0],b[0]) for a,b in zip(path,path[1:]))
    assert set((CHANNEL|NO_BED).items())<=branches
    assert last-first==368
    for u,v in zip(path,path[1:]):
        assert v[1]-u[1]==edge(ins,irq['cost'],irq['target'],u,v)
    return last-first


def envelope(tx,old,grant):
    if (tx not in empty.c.example.GAPS or old not in (570,587,593,563,580,586,605,611)
            or grant not in (321,334,368,381) or (old>593 and grant>334)):
        raise ValueError('Unpriced path')
    pulse = clear.wait_reverse.COST['forward']
    assert pulse==231
    first = tx+old+grant+pulse+2+33
    third = first-33+2*(82+2)
    assert third<1473 and third+82<1920
    return dict(first=first,third=third,strictFrom=max(1,first-1279),modelFrom=max(1,first-1311))


def bounds(timer,grant,waiting):
    # Limit at the actual sample, before the old RETI. Either sign of B allowed.
    previous = empty.bounds()
    assert previous['agePlusCounter']+84+610+empty.c.deadline.SKEW<6002<0x18e92
    assert previous['counter']==1523
    table = {}
    for g in grant[2:4]:
        for old in timer:
            table[f'{g}/{max(old)}'] = {tx:envelope(tx,max(old),g) for tx in empty.c.example.GAPS}
    assert [row[84]['first'] for row in table.values()]==[1324,1317,1311,1304]
    assert all(v['modelFrom']==1 for k,row in table.items() if k.startswith('368/') for v in row.values())
    assert waiting==[605,611],waiting
    for g in grant[4:]:
        for old in (593,max(waiting)):
            table[f'{g}/{old}'] = {tx:envelope(tx,old,g) for tx in empty.c.example.GAPS}
    return table


def check(root,*paths,jobs=4):
    root,*paths = (Path(p).resolve() for p in (root,*paths))
    rows = prior.pair.collect(root,*paths,jobs=jobs,evaluate=example)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    first,accessed = rows[0]
    live.pair.bind(paths)
    args = [(root,paths[0],i,p) for i,p in enumerate(paths)]
    with ProcessPoolExecutor(jobs) as pool:
        results = list(pool.map(linked,args))
    live.pair.bind(paths)
    assert len(results)==4 and all(r==results[0] for r in results)
    (tail,grant,waiting),pcs = results[0]
    assert first==grant[3]
    return dict(builds=list(prior.pair.ORDER),graphAddresses=len(pcs),controllerAddresses=len(accessed),
                tail=tail,grant=grant,waiting=waiting,bounds=bounds(tail,grant,waiting),conditional=True,firstGapOnly=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
