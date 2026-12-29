"""X44. Active, productive interior X slots in the V2 motion queue."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_adc_idle as idle
from joint import step_prior_top as top, step_grant_entry as step
from joint import wait_backlog as backlog, wait_live as live, wait_slowgrant as slow

f,d = slow.f,slow.d
bundle = backlog.arrival.ready.bundle
BACKLOG = 'a1e825c141bb5d03735f6ff70baaf9449fcb3da0449b0950f73a09a890fce850'
X = 0x2d65e
THIRD,STEP,BRANCH,JUMP,CLI = SITES = (0xe7a8,0x2d216,0xe8f4,0xe8f6,0xe802)
ACTIVE = {0xebea:0xebec,0x313d8:0x313da,0xe7c4:0xe7c6}
RULES = top.late.ready.adc.MOVING | top.INNER | ACTIVE
NORMAL = idle.FRESH | top.step_clock.NORMAL
UNSPLIT = {0x31090,0xe818,0xe85c,0xe866}
FRAME,QUIET = 640,1532


def anchors(ins,irq):
    step.anchors(ins,irq)
    top.anchors(ins,irq)
    f.timing.anchors(ins,irq)
    f.timing.d.anchors(ins,irq)
    op = partial(top.late.op,ins)
    for start,items in (
            (0xebe0,[('lds','r24, 0x168b'),('lds','r25, 0x168c'),('or','r24, r25'),('breq','.+34')]),
            (0x313ce,[('lds','r28, 0x168b'),('lds','r29, 0x168c'),('sbiw','r28, 0x00'),('breq','.+2')]),
            (0xe8e8,[('ldi','r20, 0xb8'),('cp','r12, r20'),('ldi','r20, 0x0b'),
                      ('cpc','r13, r20'),('cpc','r14, r1'),('cpc','r15, r1'),('brcs','.+2')]),
            (0xe80c,[('cp','r12, r1'),('ldi','r17, 0xff'),('cpc','r13, r17'),
                      ('cpc','r14, r1'),('cpc','r15, r1'),('brcs','.+10')])):
        for item in items:
            assert op(start)==item
            start += ins[start][0]
    assert op(X)==('sbi','0x11, 0') and op(CLI)==op(0xe8f8)==('cli','')
    assert [op(k) for k in (0xe858,0xe862)]==[('sbis','0x16, 1')]*2
    assert [irq['target'](ins[k][2]) for k in (BRANCH,JUMP,0xe816,0x3108c)]==[
        0xe8f8,CLI,0xe822,0x31090]
    assert 0x0bb8==3000 and 0xff00==65280
    assert f.timing.d.cadence()==[(k+2)*3001 for k in range(16)]


def openings(g,origins,blocked,cost,count):
    """Stop at each of the next count opportunities. A premature exit is an error."""
    if type(count) is not int or count<1 or not origins:
        raise ValueError('Missing origin or opening')
    visited = set()
    @cache
    def times(u,n):
        visited.add(u)
        assert g[u]
        options = []
        for v in g[u]:
            c = cost(u,v)
            if v in blocked:
                rest = times(v,n)
            elif n==1:
                rest = (0,)
            else:
                rest = (0,)+times(v,n-1)
            options.append(tuple(t+c for t in rest))
        return tuple(map(max,zip(*options,strict=True)))
    return tuple(map(max,zip(*(times(u,count) for u in origins),strict=True))),visited


def tails(g,origins,blocked,cost,ins,omit):
    """Group all returns by number of intervening opportunities, including zero."""
    @cache
    def walk(u):
        if u[0] in omit:
            return {}
        if not g[u]:
            assert ins[u[0]][1]=='reti'
            return {0:5}
        prices = {}
        for v in g[u]:
            for n,t in walk(v).items():
                k = n+int(v not in blocked)
                prices[k] = max(t+cost(u,v),prices.get(k,0))
        return prices
    rows = {}
    for u in origins:
        row = rows.setdefault(u[0],{})
        for k,t in walk(u).items():
            row[k] = max(t,row.get(k,0))
    return rows


def linked(g,start,ins,irq,candidates):
    from pwm_sample_state import edge_cycles
    anchors(ins,irq)
    blocked = irq['admission_blocked_states'](g,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    def restrict(rules):
        return nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h = restrict(RULES)
    reached = nx.descendants(h,start)
    pulse = {u for u in reached if u[0]==X}
    assert len(pulse)==3 and {u[1] for u in pulse}=={(0xe8d0,)}
    before = set().union(*(nx.ancestors(h,u) for u in pulse)) & reached
    after = set().union(*(nx.descendants(h,u) for u in pulse))
    assert not pulse & (before|after|blocked) and not before & after
    assert RULES.items()<={(u[0],v[0]) for u,v in g.edges}
    assert {u[0] for u in before if u[0] in ACTIVE}==set(ACTIVE)
    assert {u[0] for u in after if u[0] in top.INNER}==set(top.INNER)
    def sites(nodes):
        return {u for u in nodes-blocked if u[0] in candidates}
    early,late = sites(before),sites(after)
    assert {u[0] for u in early}=={THIRD,STEP}
    assert {u[0] for u in late}=={BRANCH,JUMP,CLI}
    # Without the interior decisions a productive X can retire the queue.
    more = restrict(top.late.ready.adc.MOVING|ACTIVE)
    control = set().union(*(nx.descendants(more,u) for u in pulse))
    assert {u[0] for u in sites(control)}-{u[0] for u in late}=={0x2ca4e,0x28454}
    times = {}
    for pc in (THIRD,STEP):
        origins = {u for u in early if u[0]==pc}
        times[pc],used = openings(h.subgraph(before),origins,blocked,cost,3)
        stores = set()
        for u in used:
            op,arg = top.late.op(ins,u[0])
            assert op not in ('st','std','out','sbi','cbi','xch','las','lac','lat','spm')
            if op=='sts':
                stores.add(int(arg.split(',')[0],0))
        # Neither an E booking nor an E rearm can intervene here.
        assert stores==set(range(0x688,0x68c))
    assert times=={THIRD:(175,310,312),STEP:(135,137,139)}
    normal = restrict(NORMAL)
    fresh,used = openings(normal,{start},blocked,cost,3)
    assert fresh==(194,195,196)
    assert {u[0] for u in used-blocked}=={0xe7a4,0xe7a6}
    assert not any(u[0] in (0x2ee72,0x2d450) for u in used)
    # Charge ten cycles like the continuation check, even though entry + JMP is eight.
    fresh = tuple(t+10 for t in fresh)
    assert fresh==(204,205,206)
    positive = restrict(NORMAL|{0xe716:0xe718,0xe7c4:0xe7c8})
    pending,used = openings(positive,{start},blocked|{u for u in g if u[0]==0xe7ba},cost,4)
    assert not any(u[0] in (0x2ee72,0x2d450) for u in used)
    pending = tuple(t+10 for t in pending)
    assert pending==(204,205,206,224),pending
    starts = {u for u in late if u[0]==BRANCH}
    for path,t in ((0xe8f8,(2,)),(JUMP,(1,3))):
        assert openings(restrict({BRANCH:path}),starts,blocked,cost,len(t))[0]==t
    assert openings(h,{u for u in late if u[0]==JUMP},blocked,cost,1)[0]==(2,)
    full = tails(h,late,blocked,cost,ins,set())
    tight = tails(h,late,blocked,cost,ins,UNSPLIT)
    assert full=={BRANCH:{1:109,2:504},JUMP:{1:503},CLI:{0:501}}
    assert tight=={BRANCH:{1:109,2:491},JUMP:{1:490},CLI:{0:488}}
    return dict(pulses=len(pulse),before=len(before),after=len(after),early=times,
                fresh=fresh,pending=pending,raw=full,tight=tight)


def graph(args):
    root,original,i,path,candidates = args
    rows = []
    base = live.entry.linked
    def inspect(g,start,ins,irq):
        rows.append(linked(g,start,ins,irq,candidates))
        return base(g,start,ins,irq)
    with patch.object(live.entry,'linked',inspect):
        _,pcs = live.linked(root,original,i,path)
    row, = rows
    return row,pcs


def sequence(img,slot,cost,candidates,delta):
    """Reuse the exact N17 slot. No wall time or foreign vector between calls."""
    captured = []
    class Active(f.Fresh):
        def boundary(self,pc):
            if pc==CLI:
                self.order = int.from_bytes(self.r[12:16],'little')
            return super().boundary(pc)
        def vector(self,n):
            result = super().vector(n)
            captured.append(self)
            return result
    with patch.object(f,'Fresh',Active):
        f.activation(img,slot,delta,5,0,cost,candidates)
    c, = captured
    for addr,v in ((0x6b1,38000),(0xa46,61),(0xa4e,61)):
        c.put(addr,v,4)
    productive,other = [],0
    for j in range(1,63):
        old = c.get(d.QUEUE+60,4)
        c.vector(17)
        left = c.get(d.QUEUE+60,4)
        assert c.trace[0][:2]==(68,5) and c.trace[-1][0]==f.a.hand.RETURN
        points = []
        for (p,t,_),(q,u,on) in zip(c.trace,c.trace[1:]):
            if q==f.a.hand.RETURN:
                assert img.code[p][1]=='reti' and u==t+5
            else:
                assert u-t==cost(p,q)
                if on and d.p.column.chain.prior.eligible(*img.code[p][1:3],True):
                    points.append((q,u))
        codes = [p for p,t in points]
        assert old-left==codes.count(X) in (0,1)
        assert c.get(0xa4e,4)==91-left
        if not left:
            assert {0x28454,0x2ca4e}<=set(codes)
            break
        if left==old:
            assert 0xe7f6 in codes
            other += 1
            continue
        assert all(RULES.get(p,q)==q for (p,*_),(q,*_) in zip(c.trace,c.trace[1:]))
        assert [p for p in codes if p in candidates]==list(SITES)
        assert codes.index(STEP)<codes.index(X)<codes.index(BRANCH)
        when = dict(points)[CLI]
        top1,rest = c.get(0x88,2),c.symget('stepperWait',4)
        assert top1+rest==c.order and 3000<=c.order<65280 and c.cy-when<=501,(delta,j,c.order,top1,rest,c.cy-when)
        productive.append([30-left,c.order,when,top1,rest,top1-when,c.cy-when])
    assert len(productive)==29 and j==30+other and not left
    return dict(vectors=j,subevents=other,interior=len(productive),
                third=productive[2],minGap=min(t[5] for t in productive),
                short=sum(t[5]<QUIET+4 for t in productive),maxSuffix=max(t[6] for t in productive),
                digest=backlog.w.digest(productive))


def monitor(root,inputs,slot,candidates):
    _,img,ins,irq,edge = inputs
    @cache
    def cost(u,v):
        return edge(ins,irq['cost'],irq['target'],(u,),(v,))
    rows = {k:sequence(img,slot,cost,candidates,k) for k in range(-8,39)}
    assert rows[8]['third']==[3,23513,1294,1793,21720,499,483]
    total = {k:sum(r[k] for r in rows.values()) for k in ('short','vectors','interior','subevents')}
    assert total==dict(short=103,vectors=2031,interior=1363,subevents=621)
    assert min(r['minGap'] for r in rows.values())==492
    assert max(r['maxSuffix'] for r in rows.values())==490
    assert sum(r['short']>0 for r in rows.values())==42
    return dict(total=total,profiles=len(rows),digest=backlog.w.digest(rows),
                examples={k:rows[k] for k in (-8,0,1,8,38)})


def receive(points,fresh,tx,tail,price,spent,*,floor=1):
    """Enumerate A, RX and a new Timer1 at every foreground opportunity.

    Until the first empty interval RX must be pending. Three RX suffice
    whenever this check succeeds. Never assume an unpriced fourth opening.
    """
    if (type(spent) is not bool or len(points)!=4 or len(fresh) not in (0,3,4)
            or any(type(t) is not int or t<1 for t in (tx,tail,price,floor,*points,*fresh))
            or any(u>=v for seq in (points,fresh) for u,v in zip(seq,seq[1:]))):
        raise ValueError('Bad service or opening')
    visits = []
    def visit(base,slots,k,used,done,inside):
        if k==len(slots):
            return False
        t = base+slots[k]+price*used+82*done
        if t>=QUIET:
            return False
        visits.append((done,t))
        if t+33>=(done+2)*FRAME:
            return False
        # The deadline ends strictly before the next possible byte.
        rx = t+82<(done+1)*FRAME or visit(base,slots,k+1,used,done+1,inside)
        a = used or t<floor or visit(base,slots,k+1,True,done,inside)
        # When Timer1 wins, do not count a foreground RX at the same opening.
        timer = inside or not fresh or visit(base+slots[k],fresh,0,used,done,True)
        return bool(rx and a and timer)
    if spent and tx+2<floor:
        # The only earlier opportunity after the RJMP/BRCS cannot go to A.
        return dict(covered=tx+2+82<FRAME,first=tx+2+33,selected=tx+2)
    ok = visit(tx+tail,points,0,spent,0,False)
    return dict(covered=ok,first=max((t+33 for n,t in visits if not n),default=None),
                selected=max((t for n,t in visits),default=None))


def early(times,tx):
    first = tx+times[1]+231
    second = tx+times[2]+231+82
    assert first+33<1280 and second+82<1280 and second<QUIET
    return dict(firstRead=first+33,firstEnd=first+82,secondEnd=second+82)


def classify(data,proof,recent,tx):
    """Count each address pair once. Keep the unrestricted projection separate."""
    columns = (set(data),{k for k in data if k[1] in d.BED})
    groups = []
    for col in columns:
        table = [[len(row),sum(data[k] for k in row)] for row in (
            {k for k in col if k[0] not in SITES},
            {k for k in col if k[0] in (THIRD,STEP)},
            {k for k in col if k[0]==BRANCH},
            {k for k in col if k[0] in (JUMP,CLI)})]
        assert sum(n for n,v in table)==len(col) and sum(v for n,v in table)==sum(data[k] for k in col)
        groups.append(table)
    assert [n for n,v in groups[1]]==[29 if tx==84 else 28,7,1,9]
    short = {}
    for u,v in columns[1]:
        if u!=BRANCH:
            continue
        # At the CLI two clocks later either RX1 wins immediately, or
        # the only A is already spent before the old Timer1 returns.
        assert v==0xe438 and tx+2+82<FRAME
        short = receive(slow.openings(v,recent),proof['fresh'],tx,proof['raw'][u][1],231,True)
        assert short['covered']
    assert short and tx+3+231+82<FRAME  # BRANCH on the long path
    def sweep(mode,price,new,*,floor=1,quiet=False):
        cases = {}
        for u,v in sorted(columns[1]):
            if u not in (JUMP,CLI):
                continue
            spent = u==JUMP
            tail = proof[mode][u][int(spent)]
            points = slow.openings(v,recent)
            if quiet and v==0xe438:
                points = (392,394,396,398)
            cases[u,v] = receive(points,new,tx,tail,price,spent,floor=floor)
        assert len(cases)==9
        rest = [[hex(u),hex(v),data[u,v]] for (u,v),r in cases.items() if not r['covered']]
        return dict(open=rest,first=max(r['first'] for r in cases.values()),
                    selected=max(r['selected'] for r in cases.values()))
    scores = {price:sweep('tight',price,()) for price in (145,156,231)}
    unrestricted = sweep('raw',231,())
    expected = {(hex(u),hex(v)) for u,v in ((CLI,0xe436),(CLI,0xe438),(JUMP,0xe438))}
    assert {(p,q) for p,q,n in scores[231]['open']}==expected
    assert unrestricted['open']==scores[231]['open']
    cap = 1279-tx-488-slow.openings(0xe438,recent)[1]-33
    assert not sweep('tight',cap,())['open'] and sweep('tight',cap+1,())['open']
    assert scores[231]['selected']<QUIET
    # New Timer1 may win at the first opportunity. First test full
    # foreground cost, then require a quiet Timer3 probe only at 0xe438.
    def fast(floor,quiet):
        return sweep('raw',231,proof['fresh'],floor=floor,quiet=quiet)
    earlyTimer = fast(QUIET,False)
    assert {(p,q) for p,q,n in earlyTimer['open']}=={(hex(CLI),'0xe438')}
    assert not fast(QUIET,True)['open']
    lo,hi = 1,QUIET
    while lo<hi:
        mid = (lo+hi)//2
        if fast(mid,True)['open']:
            lo = mid+1
        else:
            hi = mid
    assert fast(lo-1,True)['open'] and not fast(lo,True)['open']
    return dict(earlyTimer=earlyTimer,earlyTimerQuiet=fast(lo,True),firstA=lo,all=groups[0],heater=groups[1],short=short,cap=cap,long=scores,
                withoutOrderCut=unrestricted,positive=sweep('raw',231,proof['pending']),
                direct={hex(k):early(v,tx) for k,v in proof['early'].items()})


def check(source,progress,images,cache,jobs=4):
    if not __debug__ or len(images)!=4 or type(jobs) is not int or not 1<=jobs<=4:
        raise ValueError('Need assertions, four images and 1 to 4 workers')
    root,folder,*paths = (Path(p).resolve() for p in (source,cache,*images))
    report = d.accept.checked(Path(progress).read_bytes(),d.accept.p.sources())
    dispatch = bundle.read('dispatch',(folder/'dispatch.json').read_bytes())
    slowgrant = bundle.read('slowgrant',(folder/'slowgrant.json').read_bytes())
    assert d.p.sources(root)==dispatch['source']==slowgrant['source']
    assert slowgrant['perImage']['grant']==[392,501,516]
    assert dispatch['groups']==d.project(report,set(d.HOT))
    slot = bytes.fromhex(dispatch['perImage']['slot'])
    assert len(slot)==65 and int.from_bytes(slot[60:64],'little')==30
    candidates = {u for m in report['models'] for lab in ('regular','conditionalZ15')
                  for u,v in d.pairs(m[lab])}
    assert len(candidates)==14
    profile = live.layer(root)
    proof = backlog.proof()
    if backlog.w.digest(proof)!=BACKLOG:
        raise ValueError('Different queue coverage')
    assert proof['lines']==253 and profile['moves']==256
    assert tuple(profile['gated300']['pending'])==(-8,38)
    assert live.rx.COMMON.bit_count()==10196 and f.QUIET==QUIET
    assert not live.rx.COMMON & (live.rx.s.phase.visible(2,QUIET-1)|live.rx.s.phase.visible(4,QUIET-1))
    d.pair.bind(paths)
    args = [(root,paths[0],i,p,candidates) for i,p in enumerate(paths)]
    with ProcessPoolExecutor(jobs) as pool:
        results = list(pool.map(graph,args))
    assert len(results)==4 and all(v==results[0] for v in results)
    bound,pcs = results[0]
    assert len(pcs)==8679 and candidates<=set(pcs)
    trial = partial(monitor,slot=slot,candidates=candidates)
    rows = d.pair.collect(root,*paths,jobs=jobs,evaluate=trial)
    assert len(rows)==4 and all(v==rows[0] for v in rows)
    per,fetch = rows[0]
    assert {*SITES,X,0x28454,0x2ca4e,0xe7f6}<=set(fetch)
    groups = {}
    for row in report['models']:
        which,tx,floor = row['model']
        if floor==1:
            groups[which+str(tx)] = classify(d.pairs(row['regular']),bound,which=='recent',tx)
    assert len(groups)==4
    return dict(builds=list(d.pair.ORDER),source=dispatch['source'],progress=d.accept.RESULT,
                parents={k:bundle.PINS[k] for k in ('dispatch','slowgrant')},backlog=BACKLOG,
                graph=bound,graphAddresses=len(pcs),monitor=per,monitorAddresses=len(fetch),
                layerInterior=profile['path']['edges']-profile['moves'],groups=groups,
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
