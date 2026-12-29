"""X44. How much Timer1 work can precede the CR16 boundary after a new booking?"""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
import json
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_clear as clear, wait_counts as w, wait_singleline as line

chain,live = w.chain,clear.live
CUT,END = w.CUT,w.prior.START
D,P = 180,231


def service(horizon,timer,advance):
    """Charge all listed Timer1 and COMPA, plus the old B/overflow/RX intersecting this prefix."""
    if type(horizon) is not int or not 1<=horizon<=END-CUT:
        raise ValueError('Bad prefix')
    if any(type(t) is not int or t<1 for t in timer+advance):
        raise ValueError('Require positive service times')
    # Only B, overflow and RX. A can be newly armed here.
    prices = w.bounds()
    close = CUT+horizon
    b = [v for t,v in zip(prices['bFlags'],prices['bCosts'],strict=True) if t<close]
    o = sum(t<close for t in prices['oFlags'])
    n = 1+max(w.received(horizon,i) for i in range(4))
    calls = len(b)+o+n+len(timer)+len(advance)
    ticks = sum(b)+w.O*o+w.RX*n+sum(timer)+sum(advance)
    return dict(b=b,overflow=o,rx=n,calls=calls,ticks=ticks)


def elapsed(k,calls,ticks,excess):
    if any(type(i) is not int or i<0 for i in (k,calls,ticks,excess)) or k>6:
        raise ValueError('Bad count or duration')
    if not k:
        return 6*chain.FRAME
    return (6-k)*chain.FRAME+k*74+(k+calls)*5+excess+ticks


def bound(horizon,timer,advance,excess):
    charge = service(horizon,timer,advance)
    times = [elapsed(k,charge['calls'],charge['ticks'],excess) for k in range(7)]
    # For just one long interval, RX cannot use the entire horizon.
    # Bound its own duration directly, independent of all short intervals.
    short = 5*chain.FRAME
    coarse = times[1]
    local = charge['rx']
    while True:
        long = times[1]-short
        n = min(charge['rx'],1+max(w.received(long,i) for i in range(4)))
        if n==local:
            break
        assert n<local
        times[1] -= (local-n)*(5+w.RX)
        local = n
    return dict(**charge,horizon=horizon,times=times,margin=horizon-max(times),
                coarse=coarse,longRx=local,longTicks=long)


def first(timer,advance,excess):
    """First prefix long enough to exclude a still unfinished wait, or None."""
    h = 6*chain.FRAME+1
    while h<=END-CUT:
        row = bound(h,timer,advance,excess)
        if row['margin']>0:
            return dict(**row,latest=CUT+h-1)
        # Monotone service envelope. No smaller positive advance can succeed.
        h = max(row['times'])+1
    return None


def qualified(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    i = clear.idle
    assert ins[0xe7c4][1]=='brne' and irq['target'](ins[0xe7c4][2])==0xe7c8
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    limits = {}
    for branch,edges in (('split',i.FRESH|{0xe7c4:0xe7c8}),
                         ('idle',i.FRESH|i.IDLE|{0xe7c4:0xe7c6})):
        table = clear.path(g,start,None,edges,cost,8)
        leaves = [(u[0],t) for u,t in table.items() if not g[u]]
        assert all(any(v in table and edges.get(u[0],v[0])==v[0] for v in g[u]) for u in table if g[u])
        (pc,t), = leaves
        assert pc==0xe6a2 and ins[pc][1]=='reti'
        limits[branch] = (len(table),t+5)
    assert limits=={'split':(1085,1405),'idle':(1218,1570)}
    return limits


def graph(*args):
    measured = []
    def visit(g,start,ins,irq):
        measured.append(qualified(g,start,ins,irq))
        return clear.ORIGINAL(g,start,ins,irq)
    with patch.object(live.entry,'linked',visit):
        _,pcs = live.linked(*args)
    own, = measured
    return own,pcs


def combine(own,proof,motion):
    assert (proof['cut'],proof['age'],proof['minimumLate'])==(CUT,END-CUT,21353)
    assert (proof['eligible'],proof['own'],proof['excess'])==(3055,5051,214)
    excess = proof['excess']
    assert (motion['direction'],motion['pulse'])==(D,P)
    productive = max(map(max,motion['own'].values()))
    assert productive==1713
    split,idle = own['split'][1],own['idle'][1]
    # Also allow the three extra clocks for a negative Z follow-up
    # and keep the productive limit a separate explicit hypothesis.
    product = productive+3
    cases = {
        'quiet':((),()),
        'split':((split,),()),
        'single':((product,idle),(D,P)),
        'singleExtra':((product,1046,split),(D,P)),
        'fiveA':((product,1046,split),(P,)*5),
        'wide':((product,idle,split),(D,P)),
        'limit':((product,idle,split),(P,)*3),
    }
    out = {}
    for name,(timer,a) in cases.items():
        full = bound(END-CUT,timer,a,excess)
        prefix = first(timer,a,excess)
        assert bool(prefix)==(full['margin']>0)
        out[name] = dict(timer=timer,a=a,entire=full,prefix=prefix)
    assert out['quiet']['prefix']['latest']==-10304
    assert out['split']['prefix']['latest']==-8187
    assert out['single']['entire']['margin']==1879
    assert out['singleExtra']['entire']['margin']==954
    assert out['fiveA']['entire']['margin']==108
    assert out['wide']['entire']['margin']==343
    assert out['limit']['entire']['margin']==-31 and out['limit']['prefix'] is None
    origins = [t for rows in motion['rows'].values() for t,d,f in rows]
    assert min(origins)==-7925 and out['quiet']['prefix']['latest']<min(origins)
    return out


def check(root,*paths,jobs=4):
    root,*paths = (Path(p).resolve() for p in (root,*paths))
    early = chain.check(root,*paths,jobs=jobs)
    motion = line.check(root,*paths,jobs=jobs)
    assert motion['builds']==early['builds']
    live.pair.bind(paths)
    args = [(root,paths[0],i,p) for i,p in enumerate(paths)]
    with ProcessPoolExecutor(jobs) as pool:
        futures = [pool.submit(graph,*a) for a in args]
        rows = [f.result() for f in futures]
    live.pair.bind(paths)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    limits,pcs = rows[0]
    proof = early['perImage']['proof']
    cases = combine(limits,proof,motion['perImage'])
    return dict(builds=motion['builds'],own=limits,graphAddresses=len(pcs),proof=proof,cases=cases,
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
