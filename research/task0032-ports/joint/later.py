"""X44 #2995, repeated UDR writes during one moving Timer1. See later.md.
python3 -B joint/later.py SOURCE OBSERVER 2995.zip CACHE JOINT [SUPPLEMENT]
"""
from functools import cache, partial
from itertools import product
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_slots as slots
from joint import booking, carry, late, late_clock, recheck, timer_phase, txready, txring

ENTRY, STEP, GATE = txready.ENTRY, txready.STEP, 0xe7ba
# Maximal local time from e7a4 and number of possible older openings.
PREFIX = {0xe7a8:(2,2), STEP:(179,4), 0xe7f4:(695,9), 0xe7f6:(696,10),
          0xec24:(692,9), 0xec26:(693,10), 0x31464:(931,16),
          0x31478:(1122,74), 0x3147c:(1124,75)}
WRITE, BYTE, AFTER = 42,640,2321


def horizon():
    """Cost through any prefix starting with the first nonempty selection."""
    # Before clock 4032 at most eight TX selections can start. The
    # eighth needs seven transfers, the first no earlier than clock 42.
    # Charge full service even when it would finish beyond the horizon.
    assert WRITE+6*BYTE<4032<=WRITE+7*BYTE
    assert 1+6*BYTE<4032<=1+7*BYTE and txready.GAP*2>4032
    assert carry.overlaps(0,4031)=={(64,0)}
    assert max(*carry.B,carry.B[0]+carry.O)==850
    upper = max(t for t,_ in PREFIX.values())+8*84+2*233+850+7*82+111
    assert upper==3797 and upper<4032
    return upper


def geometry(code,ins,irq):
    # At the target TX the *next* B is at least 1532 clocks away.
    # A previous O in this interval implies a previous B, since it is
    # followed after 64 clocks. Both have higher priority than TX.
    def body(vector):
        graph,_ = timer_phase.irq_graph(code,vector)
        root, = (u for u in graph if not graph.pred[u])
        end, = (u for u in graph if not graph[u])
        assert ins[end[0]][1]=='reti'
        return nx.shortest_path_length(graph,root,end,weight=lambda u,v,d:late.cycles(ins,irq,u,v))
    shortest = body(23)
    assert shortest==67>64
    assert 8+body(21)+5==121
    mask = recheck.cache.paths.chain.COMMON
    limit = horizon()
    assert mask.bit_count()==10196
    for p in range(1,16385):
        b = 1+(p+63)%4096
        assert bool(mask & (1<<(p-1)))==(min(p,b)>=1532)
        if min(p,b)>=1532 and -limit<=p-16384<=-shortest:
            assert b-4096==p-16384+64<0


def tx_charge(n):
    # One possible marker hit. Other prior TX cost at most 78.
    assert n>=0
    return 78*n+6*bool(n)


def ring_limit(enabled,fill,prior):
    """Entry snapshot to the price at the chosen later TX, zero if impossible."""
    assert 0<=fill<=63 and 1<=prior<=63
    if not enabled or fill<prior:
        return 0
    if fill==prior:
        return 61
    return 74 if fill<=prior+4 else 84


def ring():
    # Rotate the entry tail to zero. Retiring a marker consumes it.
    # The prospective service can be empty, none of its predecessors can.
    for fill in range(64):
        for n in range(1,64):
            assert ring_limit(False,fill,n)==0
            possible = [0]
            if n<=fill:
                for marker in range(max(1,fill-3)):
                    at = marker if marker>n else None
                    possible.append(txring.uart.tx_bound(True,fill,n,at))
            assert max(possible)==ring_limit(True,fill,n)
    return {str(n):dict(minimumFill=n,maxFillFor74=n+4) for n in range(1,7)}


def counts(own,openings,tx,pwm=850):
    """Independent necessary conditions from counts over the entire interval."""
    limit = horizon()
    assert tx in (74,84) and 1+7*BYTE>limit+tx
    for key in product(range(1,8),range(3),range(2),range(2),range(7),range(2)):
        n,a,b,o,r,h = key
        if sum(key)>openings or o>b:
            continue
        other = own+(min(739,pwm) if o else pwm)*b+87*o+82*r+111*h
        elapsed = min(limit,other+tx_charge(n)+233*a)
        # All n writes must have entered the shifter. The next RX must
        # complete in the target TX, and the first A needs a TX return.
        if elapsed<max(WRITE+(n-1)*BYTE,1+r*BYTE-tx,75+(a-1)*txready.GAP):
            continue
        # The first TX cannot occur again after the most recent A.
        gap = max(1,AFTER-other-tx_charge(n-1)) if a else 1
        yield key,(gap,elapsed)


def corridor(h,first,sites,targets,cost):
    """Compress masked instructions into weighted edges between openings."""
    region = set.union(*(nx.ancestors(h,u)|{u} for u in targets))
    sub = h.subgraph(region & (nx.descendants(h,first)|{first}))
    assert not {0x2ee10,0x2ee6a,0x2ee6e,0x2ee72} & {u[0] for u in sub}
    out = nx.DiGraph()
    incoming = {}
    for v in nx.topological_sort(sub):
        bound = {}
        for u in sub.pred[v]:
            delta = cost(u,v)
            for p,d in incoming[u].items():
                bound[p] = max(bound.get(p,0),d+delta)
        if v in sites:
            out.add_node(v)
            out.add_weighted_edges_from((p,v,d) for p,d in bound.items())
            bound = {v:0}
        incoming[v] = bound
    assert {u for u in out if not out.pred[u]}=={first}
    assert {u for u in out if not out[u]}==targets
    return out


def join(pool,key,item):
    # Lower bounds can be combined component by component. This only
    # admits extra histories when two distinct paths reach the same key.
    prev = pool.get(key)
    pool[key] = item if prev is None else tuple(map(min,prev,item))


def service(pool,gate,pwm):
    """Earliest signed deadlines from this opening, after its possible ISR.

    The counters track TX,A,B,O,R and Timer3 since the first previous TX.
    s is the last UDR-to-shifter transfer, z the next possible RX, u the
    next possible A and e the time of the first TX. All are relative to
    the next resumed instruction. Positive s blocks another TX.
    """
    out = {}
    if not gate:
        # The first TX may be at ANY earlier opening. No constraints on
        # the shifter at entry, and no older RX can be pending here.
        join(out,(1,0,0,0,0,0),(WRITE-84,1-84,1-84,-84))
    for key,(s,z,u,e) in pool.items():
        n,a,b,o,r,h = key
        if u<=0:
            join(out,(n,a+1,b,o,r,h),(s-233,z-233,AFTER,e-233))
        if gate:
            continue  # e7ba requires an enabled, pending A
        join(out,key,(s,z,u,e))
        # The other choices have lower priority than A. TX and Timer3
        # are also below RX. Keep a possible RX backlog across A/B/O.
        if s<=0:
            join(out,(n+1,a,b,o,r,h),
                 (max(WRITE,s+BYTE)-84,max(z,1)-84,max(u,1)-84,e-84))
        if z<=0:
            join(out,(n,a,b,o,r+1,h),(s-82,z+BYTE-82,max(u,1)-82,e-82))
        if not b:
            join(out,(n,a,1,o,r,h),(s-pwm,z-pwm,max(u,1)-pwm,e-pwm))
        if not o:
            join(out,(n,a,b,1,r,h),(s-87,z-87,max(u,1)-87,e-87))
        if not h:
            join(out,(n,a,b,o,r,1),(s-111,max(z,1)-111,max(u,1)-111,e-111))
    return out


def walk(graph,pwm=850):
    """Forward timing on every possible opening, preserving the counters."""
    result = {}
    front = {u:{} for u in graph}
    for u in nx.topological_sort(graph):
        pool = front.pop(u)
        if not graph[u]:
            for key,clocks in pool.items():
                join(result,key,clocks)
            continue
        later = service(pool,u[0]==GATE,pwm)
        for v in graph[u]:
            cost = graph[u][v]['weight']
            for key,(s,z,a,e) in later.items():
                join(front[v],key,(s-cost,z-cost,a-cost,e-cost))
    return result


def intersect(pc,states,tx,pwm=850):
    """The two independent overestimates must both allow the history."""
    out = {}
    for key,(gap,elapsed) in counts(*PREFIX[pc],tx,pwm):
        if key in states:
            s,z,a,e = states[key]
            if s<=0 and z<=tx:
                out[key] = (max(gap,a),min(elapsed,-e))
    assert out
    return out


def suffixes(h,first,sites,blocked,cost,depth=135):
    """Local time back through k mandatory openings or as far as e7a4."""
    @cache
    def previous(u):
        out = {}
        for v in h.pred[u]:
            ticks = cost(v,u)
            if v not in blocked:
                out[v] = max(out.get(v,0),ticks)
            else:
                for w,t in previous(v).items():
                    out[w] = max(out.get(w,0),t+ticks)
        assert out
        return out
    result = {}
    for pc in txready.PRIOR:
        ends = {u:0 for u in sites if u[0]==pc}
        assert ends
        times = [0]
        stopped = 0
        for _ in range(depth):
            older = {}
            for u,t in ends.items():
                for v,d in previous(u).items():
                    older[v] = max(older.get(v,0),t+d)
            stopped = max(stopped,older.pop(first,0))
            times.append(max(stopped,max(older.values(),default=0)))
            ends = older
        assert times==sorted(times)
        result[pc] = times
    previous.cache_clear()
    return result


def offered(times,price,no_b=False,top=58785):
    """Extra premise: last UDR becomes available within 640 clocks of STS.

    Start from the checked full Timer1 budget. After t=681 a mandatory
    opening must admit a senior or the already pending target TX.
    """
    before = WRITE+BYTE-1
    trace = []
    while True:
        a = 1+(top-75)//txready.GAP
        b = 0 if no_b else 1+(top-1)//4096
        o = 0 if no_b else 1+(top-1)//16384
        r = (top+price-1)//BYTE
        k = 1+a+b+o+r
        trace.append((top,k,times[k]))
        # If O occurred then its next B, 64 clocks later, has also
        # been serviced. O alone costs more than that before RETI.
        grid = 850*b+87*o
        if top<4032 and b:
            grid = 850
        rest = times[k]+111+82*r+grid
        upper = before+rest+233*a
        # A final B scheduled beyond the whole budget preceding its
        # selection cannot justify charging its own full cost.
        if b>1 and upper-850<1+(b-1)*4096:
            upper -= 850
        if upper>=top:
            break
        top = upper
    # Look back only one more slot than all possible B/O/R. If A
    # finished earlier, none of these slots can be occupied by A.
    # If the last A finished before this previous opening, its
    # RETI was at least 75+121 clocks after the previous TX selection.
    # Otherwise its age is bounded by the suffix alone. The elapsed
    # part of no other A can belong to the time after the last A.
    assert top<4032 or no_b
    last = 1+b+o+r
    age = max(0,before-75-121)+times[last]+111+82*r+grid
    return dict(maxElapsed=top,earliestA=max(1,AFTER-age),ageSlots=last,iterations=trace)


def linked(g,start,ins,irq,*_):
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    assert late.transmitter(ins,irq)==(34,32) and 8+34==WRITE
    assert late_clock.timer3(ins,irq)==111
    # TIMSK3 is cleared by either Handler. The AND at dc66 cannot
    # restore an earlier value across a nested timer admission.
    for pc in (0xdc5e,0xdc62,0xdc64,0xdc66):
        points = [u for u in g if u[0]==pc]
        assert points and not any(u[-1] for u in points)
    assert booking.history(ins,irq,g,start)==AFTER
    txring.marker.verify(ins,irq['target'])
    txready.prefix(g,start,ins,irq)
    mask = irq['admission_blocked_states'](g,ins)
    view = nx.subgraph_view(g,filter_edge=lambda u,v:txready.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    slots.check(h,mask,ins,irq)
    sites = {u for u in h if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    def node(pc):
        v, = (u for u in h if u[0]==pc)
        return v
    first = node(ENTRY)
    tails = suffixes(h,first,sites,mask,cost)
    # Both active-slot reads see the same pointer. Every path to STEP
    # takes the non-null arm of the second read. Enforce the first too.
    for pc in (0x313da,0x313d8,0xebea):
        assert not nx.has_path(nx.restricted_view(h,[node(pc)],[]),first,node(STEP))
    assert {v[0] for v in h.pred[node(0x313da)]}=={0x313d8}
    active = nx.restricted_view(h,[],[(node(0xebea),node(0xec0e))])
    clocks = {'tails':tails}
    for pc,expected in PREFIX.items():
        targets = {u for u in sites if u[0]==pc}
        graph = corridor(active if pc==STEP else h,first,sites,targets,cost)
        assert (nx.dag_longest_path_length(graph),
                nx.dag_longest_path_length(graph,weight='unit'))==expected
        clocks[pc] = walk(graph)
        if pc==STEP:
            clocks['plain'] = walk(graph,pwm=695)
    return clocks


# A specified n can also be the suffix starting at the n-th preceding
# TX. Its first selection again clears all higher-priority carry.
PROFILES = {f'prior{i}':(i,False,False) for i in range(1,7)}
PROFILES.update(prior3NoB=(3,False,True),prior4NoB=(4,False,True),
                withA=(None,True,False),withANoB=(None,True,True),
                lastWithA=(1,True,False),lastWithANoB=(1,True,True))


def bound(rows,index=None,seen=False,no_b=False):
    """Return None if the condition cannot hold, 1 for an unrestricted A."""
    return min((gap for (n,a,b,*_), (gap,_) in rows.items()
                if (index is None or n==index) and (a or not seen) and not (no_b and b)),
               default=None)


def table(clocks,price):
    out = {}
    candidates = {}
    for pc,(own,openings) in PREFIX.items():
        rows = intersect(pc,clocks[pc],price)
        candidates[pc] = rows
        gaps = {name:bound(rows,*params) for name,params in PROFILES.items()}
        assert gaps['prior1']==1
        out[hex(pc)] = dict(own=own,openings=openings,earliestA=gaps,
                            maxPrior=max(k[0] for k in rows),
                            maxPriorNoB=max(n for n,_,b,*_ in rows if not b),
                            maxElapsed=max(t for _,t in rows.values()))
    assert [r['maxPrior'] for r in out.values()]==[1,2,4,4,4,4,6,6,6]
    assert [r['maxPriorNoB'] for r in out.values()]==[1,2,3,3,3,3,3,4,4]
    # For the active-slot / heater pair the original two proofs can be
    # reused once their respective A bounds hold. Keep this optional.
    plain = intersect(STEP,clocks['plain'],price,695)
    hot = out[hex(STEP)]
    limits = [bound(plain,seen=True),hot['earliestA']['withA']]
    assert limits==[1450,1295]
    assert hot['maxElapsed']+2560+1567+691<8192
    tails = {}
    for pc,times in clocks['tails'].items():
        name = hex(pc)
        tails[name] = {}
        for no_b,profile in enumerate(('lastWithA','lastWithANoB')):
            top = 58785
            if pc in candidates:
                top = max(t for (n,a,b,*_),(_,t) in candidates[pc].items()
                          if n==1 and a and not (no_b and b))
            result = offered(times,price,no_b,top)
            tails[name][profile] = result
            applicable = out.setdefault(name,dict(earliestA={}))['earliestA']
            applicable[profile.replace('last','offered')] = max(
                result['earliestA'],applicable.get(profile,1))
    return out,limits,tails


def residual(rows,sites,profile):
    """Keep the original phase count of every pair not completely covered."""
    kept = []
    for pc,p,n,curve in rows:
        if profile in sites[pc]['earliestA']:
            gap = sites[pc]['earliestA'][profile]
            if gap is None or any(a<=gap and t==1 for a,t in curve):
                continue
        kept.append([pc,p,n])
    return kept


def summarize(prior,post,sites,limits):
    def count(rows):
        return [len(rows),sum(r[2] for r in rows)]
    rows = prior['timerBounds']['byPair']
    if post is not None:
        assert prior['open']==post['priorOpen']
        rows = [r for r in rows if r[:2] not in post['closed']]
        assert count(rows)==post['open']
    untested = [r for r in rows if int(r[0],16) not in PREFIX]
    assert count(rows)==count(residual(rows,sites,'prior1'))
    required = prior['conditionalReadyTX']['requiredA']
    assert all(a>=b for a,b in zip(limits,required,strict=True))
    result = {}
    for profile,(_,seen,_) in (PROFILES | {'offeredWithA':(1,True,False),
                                           'offeredWithANoB':(1,True,True)}).items():
        kept = residual(rows,sites,profile)
        if not profile.startswith('offer'):
            assert all(r[:3] in kept for r in untested)
        filtered = [r for r in kept if not seen or r[:2]!=[hex(STEP),hex(booking.GRANT)]]
        result[profile] = dict(openUpper=count(kept),conditionalBookingUpper=count(filtered))
        if profile=='offeredWithANoB':
            thresholds = []
            unresolved = []
            for pc,p,_,curve in rows:
                gap = sites[pc]['earliestA'][profile]
                times = [t for a,t in curve if a<=gap]
                if times:
                    thresholds.append(min(times))
                else:
                    unresolved.append([pc,p])
            result[profile].update(sufficientTExceptUnresolved=max(thresholds,default=1),
                                   unresolved=unresolved)
        if profile in ('prior4NoB','prior6'):
            assert count(kept)==count(untested)
    return dict(priorOpen=count(rows),unclassified=count(untested),profiles=result)


def combine(clocks,data,supplement):
    prior = {tuple(r['model']):r for r in data['models']}
    assert set(prior)==recheck.cache.CASES
    post = {}
    if supplement is not None:
        post = {tuple(r['model']):r for r in supplement['models']}
        assert set(post)==set(prior)
    output = []
    for key in sorted(prior):
        if key[2]!=1:
            continue
        sites,limits,tails = table(clocks,key[1])
        row = dict(model=list(key),sites=sites,stepBookingA=limits,offerBounds=tails)
        for label in ('regular','conditionalZ15'):
            row[label] = summarize(prior[key][label],post[key][label] if post else None,sites,limits)
        output.append(row)
    return output


def check(root,observer,archive,directory,report,post=None):
    """Verify one pinned joint report, optionally after its checked supplement."""
    from joint import verify
    if not __debug__:
        raise RuntimeError('Assertions required')
    root,observer,archive,directory,report = (
        Path(p).resolve() for p in (root,observer,archive,directory,report))
    def read():
        data = recheck.verify(report.read_bytes(),recheck.joint.sources())
        extra = None if post is None else verify.checked(Path(post).read_bytes(),verify.finish.sources())
        return data,extra
    inputs = read()
    binding = recheck.cache.inputs(root,observer,archive)
    checkpoint = directory/(recheck.cache.builds.fingerprint(binding)+'.rx')
    cases,split = recheck.cache.load(checkpoint)
    assert set(cases)==recheck.cache.CASES and split
    late.prices.linked(archive)
    txring.closure()
    with ZipFile(archive) as z:
        code = z.read(late_clock.raw.BOARD+'/build/Repetier.ino.elf')[148:247464]
    late_clock.interrupts(code)
    found = []
    def inspect(g,start,ins,irq,*_):
        assert timer_phase.linked(g,start,ins,irq,archive)==58785
        geometry(code,ins,irq)
        found.append(linked(g,start,ins,irq))
    txready.phase.run(root,archive,follow=inspect)
    clocks, = found
    models = combine(clocks,*inputs)
    assert inputs==read() and binding==recheck.cache.inputs(root,observer,archive)
    assert (cases,split)==recheck.cache.load(checkpoint)
    return dict(models=models,ring=ring(),reference=recheck.RESULT,checkpoint=recheck.cache.EXPECTED,
                supplement=verify.RESULT if post is not None else None,
                source=recheck.joint.digest(Path(__file__)),horizon=horizon(),
                releaseProof=False,physicalAcceptance=False,runHistory=False)


if __name__=='__main__':
    import json
    if len(sys.argv) not in (6,7) or not __debug__:
        raise SystemExit(__doc__)
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
