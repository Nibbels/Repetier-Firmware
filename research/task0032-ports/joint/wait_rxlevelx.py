"""X44 #2995. Rounding the fractional Advance after a single base credit."""
from math import isqrt
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfastx as fast, wait_rxlead as lead, wait_rxpostpulse as pulse

r,x,z,w,p,s = fast.r,fast.x,fast.z,fast.w,fast.p,fast.s
PINS = {
    'LATECUT':'fd3bf9769d35975f4bd8a90d678ee57639019e92f2d26a8fd902106a13e647b7',
    'FASTX':'6e06e3166ba7d8aad14f14f5319cee5f68922ed633a85b5046a727dd6543e099',
    'RASTERZ':x.PINS['RASTERZ'],
}
# First included step, first excluded step. The join moves the physical
# position by one but does not book the new segment's first E step.
STEPS = {73:(1830,1838),74:(1898,1905),75:(1945,1952),76:(1990,1997)}
BOOK = (1830,1901,1993)
KINDS = ('cap','level','join','capOld','capNew','levelOld','levelNew')


def gate(h,op,kind=None):
    """Minimum own clocks from IN completion through a guaranteed pre-CLI opportunity."""
    probe,arm,a,b,c,stop = [p.one(h,pc) for pc in
                            (0x2ee12,0x2ee72,0x312c2,0x312c4,0x312c6,0x312c8)]
    slots = w.guaranteed(h,list(nx.topological_sort(h)),op)
    assert op(stop[0])==('cli','') and {a,b,c,stop}<=slots
    assert list(h[a])==[b] and list(h[b])==[c] and list(h[c])==[stop]
    for u in (probe,arm,a):
        assert not nx.has_path(nx.restricted_view(h,[u],[]),w.START,stop)
    assert not nx.has_path(nx.restricted_view(h,[stop],[]),w.START,w.END)
    assert nx.has_path(h,arm,a)
    low = nx.shortest_path_length(h,probe,a)-1  # every edge takes at least one clock
    if low<=3*64+6:
        raise ValueError('COMPA may still be pending before rounding')
    return low


def name(k,d):
    if (type(k) is not int or type(d) is not int or not 0<=d<=255
            or not any(a<=k<b for a,b in STEPS.values())):
        raise ValueError('Outside the four windows')
    if k==1951:
        return 'join'
    return ('cap' if k<1898 else 'level')+(
        ('Old' if d<2 else 'New') if k in BOOK else '')


def energy(k):
    if 1829<=k<=1838:
        return z.plan(28)['exitEnergy']+(k-1799)*x.D
    if 1897<=k<=1997:
        return 9390**2
    raise ValueError('Missing energy')


def period(k):
    return 31999999//(isqrt(energy(k))+isqrt(energy(k+1)))+1


def trajectory(cut):
    packet,n = cut['packet'],cut['n']
    first,stop = STEPS[packet]
    a = z.plan(n)
    if (cut['step']!=first-1 or not a['stable'] or cut['lead']!=22 or cut['pending']
            or cut['phase']!=(-(first-a['first'])*a['de'])%a['dx']
            or cut['remaining']!=a['last']+1-first or cut['rate']!=isqrt(energy(first))
            or cut['energy']!=energy(first) or cut['delay']!=period(first-1)):
        raise ValueError('Different starting state')
    phase = cut['phase']
    booked = []
    for k in range(first,stop):
        if k==a['last']:
            assert k==1951 and a['exitEnergy']==energy(k)
            a = z.plan(n+1)
            assert a['first']==k+1 and a['stable'] and a['de']==3
        else:
            phase -= a['de']
            if phase<0:
                phase += a['dx']
                booked.append(k)
        assert k<a['last'] and a['exitEnergy']==9390**2
        before,after = energy(k),energy(k+1)
        assert after==min(a['vmax']**2,before+x.D,a['exitEnergy']+(a['last']-k-1)*x.D)
        quotient,rest = divmod(isqrt(before)*a['advance'],65536)
        if quotient!=21 or not rest:
            raise ValueError('Different fractional target')
        assert (after>=2**24 and 16384<=isqrt(before)+isqrt(after)<32768
                and 1600<period(k)<1800)
    assert booked==[k for k in BOOK if first<=k<stop]
    return dict(first=first,stop=stop,booked=booked,period=[period(k) for k in range(first,stop)])


def restrict(graph,kind,cuts):
    if kind not in KINDS:
        raise ValueError('Unknown rounded path')
    join = kind=='join'
    base = kind.endswith(('New','Old'))
    cap = kind.startswith('cap')
    if join:
        rules = r.j.gates('old')
        del rules[0x317be],rules[0xddb8],rules[0x30de4]
        rules.update({0x2d5be:0x2d5c2,0x2d12e:0x2d130,0x2cb4c:0x2cb7c,
                      0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x31680,
                      0x316aa:0x316ae,0x316d4:0x316d6})
    else:
        rules = r.x.gates(base,True)
        del rules[0xe7ae]
        rules[0x2d5be] = 0x2d5c2
        if base:
            rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                          0x2ee36:0x2ee68})
    del rules[0xe8f4]
    # The untaken branch at 0x3130c requires pending<=0. Its proof
    # concerns only the prefix through CLI, before these restrictions.
    rules.update({0x312f0:0x312f2,0x312fe:0x31300,0x3130c:0x3130e,0x2ee86:0x2eeae})
    if not (cap or join):
        rules.update({0x2dcea:0x2dcee,0x2dcfa:0x2dcfe,0x2dd48:0x2dd4c,0x2dd50:0x2dd54,
                      0x2dd68:0x2dd6c,0x2dd70:0x2dd74,0x2dd94:0x2dd98})
        h=x.view(graph,rules)
    else:
        rules.pop(0x2ca5a,None)
        for pc in (0x2ce02,0x2ce20,0x2ce8c):
            del rules[pc]
        if cap:
            rules.update({pc:v for pc,v in r.b.gates(True).items()
                          if 0x2ab00<=pc<=0x2acff or pc in (0x2cd8a,0x2cdb2,0x2cdde)})
            del rules[0x2ac00],rules[0x2cd66],rules[0x2dcea]
            rules.update({0x2dcfa:0x2dcfe,0x2dd1e:0x2dd20,0x2dd48:0x2dd4a})
        else:
            rules[0x2cdb2]=0x2cde2
        h=(x.prior.expand if join else r.x.unfold)(x.view(graph,rules),cuts)
        h=x.view(h,{0x2ca5a:0x2ca5e,0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    points={u[0] for u in h}
    assert nx.is_directed_acyclic_graph(h)
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,
                       0x2d236,0x2cbaa,0xddf8,0x2cb2a,0x2cb58,0x2ca5c,0x2ee88}
    assert (0x2d1ac in points)==join and (0x2dd98 in points)==(not join and not cap)
    assert (0x2d450 in points)==(0x2ee72 in points)==base and (0x2aad0 in points)==cap
    assert {0x31300,0x3130e,0x31310,0x31312,0xe802,0xe8f8}<=points
    return h


def measure(h,op,cost,kind):
    q = fast.measure(h,op,cost,kind)
    if kind=='join':
        return q
    short = x.view(h,{0xe8f4:0xe8f8})
    with patch.object(s,'RESTORE',{}):
        openings = s.windows(short,op)[0]
    with patch.object(w,'guaranteed',return_value={u for u in openings if u[0]!=0xe7ba}):
        q['shortRet'] = w.curves(short,op,cost)['ret'][0]
    if kind.endswith(('New','Old')):
        q['beforeRound'] = gate(h,op)
        pulse.interior(q)
        opening = p.one(h,0x2d5c2)
        q['afterOpen'] = nx.dag_longest_path_length(h.subgraph(nx.descendants(h,opening)|{opening}))+w.RETI
    return q


def groups(root,archive,sources):
    img,g,cuts,op,cost = r.prepare(root,archive,sources)
    x.prior.division(op)
    assert op(0x312fe)==('brge','.+18') and op(0x3130c)==('brlt','.+4')
    assert op(0xe8e8)==('ldi','r20, 0xb8') and op(0xe8ec)==('ldi','r20, 0x0b')
    assert op(0xe8f4)==('brcs','.+2')
    cases = {}
    for kind in KINDS:
        h = restrict(g,kind,cuts)
        cases[kind] = h,measure(h,op,cost,kind)
    return img,cases,cost


def seed(img,mem,row,i,distance,offset):
    """Project the active entry and the two following slots into the isolated interpreter."""
    cpu = r.n.seed(img,i,distance,offset)
    n,k = row['n'],row['step']
    a = z.plan(n)
    for t in range(n,n+3):
        addr = z.slot(t)
        cpu.mem[addr:addr+65] = z.descriptor(mem,t)
    addr,head,tail,size = row['queue']
    assert addr==z.slot(n) and size>=3 and row['pending']==row['braking']==0
    for b,value,width in (
            (0x88,row['top'],2),(0x221,row['delay'],4),(0x6a3,row['energy'],4),
            (0x6a7,row['horizon'],4),(0x6ab,row['rate'],2),(0x78c,row['completed'],2),
            (0x78f,0,1),(0x792,row['reserve'],4),(0x796,a['vmax'],2),
            (0x798,a['dx'],4),(0x168b,addr,2),(0x168d,head,1),(0x168e,tail,1),(0x168f,size,1),
            (addr+60,row['remaining'],4),(0x694,row['phase'],4),(0x688,a['dx']//2,4),
            (0xa46,k-1372,4),(0xa4e,k-1372,4),(0xa37,row['lead'],2),(0x6e,row['mask']&255,1)):
        cpu.put(b,value,width)
    assert cpu.state()==(0,row['lead'],0,0,1,0,row['mask']&255)
    return cpu


def check(cpu,k,distance,offset,row):
    n = row['n']+int(k==1951)
    a = z.plan(n)
    count = k-a['first']+1
    pcs = {pc:t for pc,t,_ in cpu.trace}
    target = offset+pcs[0x2d694]+1+period(k)
    long = target>=3000
    limit = offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
    assert cpu.get(0x168b,2)==z.slot(n) and cpu.get(0x168f)==row['queue'][-1]-(n-row['n'])
    assert cpu.get(z.slot(n)+60,4)==a['dx']-count
    assert cpu.get(0x688,4)==a['dx']//2 and cpu.get(0x694,4)==(-a['de']*count)%a['dx']
    assert cpu.get(0x792,4)==a['exitEnergy'] and not cpu.get(0x78f)
    assert cpu.get(0x6a3,4)==energy(k+1) and cpu.get(0x6ab,2)==isqrt(energy(k+1))
    assert cpu.get(0x78c,2)==isqrt(energy(k)) and cpu.get(0x221,4)==period(k)
    assert (0x2d450 in pcs)==(k in BOOK) and (0x2ee72 in pcs)==(k in BOOK)
    assert 0x3130e in pcs and 0x2ee88 not in pcs and cpu.state()==(0,22,0,0,1,0,cpu.get(0x6e))
    if k in BOOK:
        assert cpu.get(0x6e)==7 and cpu.samples==[pcs[0x2ee12]+1]
        assert cpu.get(0x46)==(255+min(distance,2))%256
        assert cpu.get(0x47)==(cpu.get(0x46)+37)%256
    return long,limit>target


def validate(img,mem,rows,paths,cost):
    seen,tops = set(),set()
    total = 0
    for row in rows:
        first,stop = STEPS[row['packet']]
        for i in range(3):
            for d in (0,1,2,255):
                offset = 1600*(d%2)
                cpu = seed(img,mem,row,i,d,offset)
                for k in range(first,stop):
                    cpu.put(0x35,2*int(d%2==0))
                    if k in BOOK:
                        cpu.put(0x46,255)
                        cpu.put(0x47,(255+d)%256)
                        with lead.pulse(cpu) as events:
                            cpu.vector(17)
                        assert events==[231]
                    else:
                        cpu.vector(17)
                    tops.add(check(cpu,k,d,offset,row))
                    kind = name(k,d)
                    h,q = paths[kind]
                    p.verify(cpu,h,q,cost)
                    seen.add(kind)
                    total += 1
                    if cpu.state()[-1]==7 and not (i and k in BOOK):
                        r.service(cpu)
                assert cpu.state()==(0,22,0,0,1,0,5)
    assert seen==set(KINDS) and tops=={(a,b) for a in (True,False) for b in (True,False)}
    cpu = seed(img,mem,rows[0],0,2,0)
    cpu.vector(17)
    assert cpu.state()==(0,21,0,0,1,0,7) and any(t[0]==0x2ee88 for t in cpu.trace)
    return total


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Assertions required')
    cuts,pre,geom = [x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:3],strict=True)]
    assert geom['stableThrough']>=35 and geom['scale']==0 and geom['range']['lastZero']>=1997-1372
    assert pre['motion']==fast.trajectory() and z.plan(28)['last']==1799
    rows = cuts['cuts'][2:]
    assert [row['packet'] for row in rows]==list(STEPS)
    motions = [trajectory(row) for row in rows]
    img,paths,cost = groups(root,archive,sources)
    total = validate(img,x.observation(inputs[3:]),rows,paths,cost)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                motion=motions,cases=total,paths={k:q for k,(_,q) in paths.items()})


if __name__=='__main__':
    print('WAIT_RXLEVELX',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
