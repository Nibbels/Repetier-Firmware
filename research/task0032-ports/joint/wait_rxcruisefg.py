"""X44 #2995. Queued foreground from B27370 through B27566 and up to B27761."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfirstrevoke as rev

first,nxt,feed,front = rev.fg,rev.nxt,rev.feed,rev.front
wake,former,v = nxt.wake,first.former,first.v
BEGIN,END = nxt.END+1,2777817
PIN = '201201c58ced979795de6481c4225fafee3a0a9774f0c2f6ca30926c110d7541'
OPEN = (392,394,396,398,400,402,404)
UNBOUND = first.CURVE
CURVE = rev.CURVE
HEALTHY = (13,15,16,18,20,22,24)


def anchors(ins):
    op = partial(front.fault.dms.axes.op,ins)
    assert [op(p) for p in (0x32fde,0x33264,0x33266,0x32fe0,0x32fe2,0x32fe4,0x32fe6,
                             0x32fe8,0x332b0,0x332b4,0x332b6,0x332ba,0x332bc)]==[
        ('ldi','r24, 0x01'),('ldi','r24, 0x02'),('rjmp','.-648'),('in','r17, 0x3f'),
        ('cli',''),('cpi','r24, 0x02'),('breq','.+2'),('rjmp','.+710'),('lds','r24, 0x0a45'),
        ('andi','r24, 0xf7'),('sts','0x0a45, r24'),('out','0x3f, r17'),('rjmp','.-1514')]


def routes(ins,g,r,c):
    anchors(ins)
    front.fault.reject_changes(anchors,ins,{0x32fde:'r24, 0x02',0x32fe6:'.+4',
        0x32fe8:'.+708',0x332b4:'r24, 0xff',0x332ba:'0x3f, r16'})
    chain = feed.grant.duty.chain
    assert r[0x32fe0]=={0x32fde,0x33266}
    chain(r,0x33264,0x33266)
    chain(r,0x32fe0,0x32fe2,0x32fe4,0x32fe6,0x32fe8,0x332b0,0x332b4,0x332b6)
    assert r[0x332ba]=={0x332b6,0x3307a} and g[0x332bc]=={0x32cd4}
    # The dispatcher prefix in queued also covers the thermal variant.
    _,queued = wake.routes(ins,g,r,c)
    d = feed.d
    roots = {d.HEAD,*d.ENTRY.values()}
    skip = feed.grant.ack.NORMAL|front.MOTION|front.HOT|front.PAUSE|front.FAILURE
    edges = g|{0x32bb4:{0x32bb8},0x9384:{0x9388}}
    hot = queued|feed.grant.ack.paths((ins,edges,r,c),roots,skip)
    assert len(hot)==38485 and {front.HEAT,feed.FEED,feed.grant.MANAGE}<=hot-queued
    assert {feed.FEATURE,wake.pressure.CLI,0x32fea,0x332b0,0x32f94}<=queued
    assert not {0x9d1c,0x9d1e,feed.MOTOR}&hot
    return hot,queued


def healthy(rows,ins,contexts,sites,cost,target):
    """Only for an in-range result. The restored I bit still delays one instruction."""
    from pwm_sample_state import edge_cycles
    ctx = contexts[(feed.FEATURE,1)]
    graph = ctx['graph']
    u, = (u for u in graph if u[0][0]==wake.pressure.CLI and u[1])
    own = 0
    for p in (0x32fe2,0x32fe4,0x32fe6,0x32fe8,0x332b0,0x332b4,0x332b6,0x332ba,0x332bc):
        assert u[0][0]==p and p not in sites and u not in ctx['calls']
        assert u[1:]==(int(p in (0x32fe2,0x332bc)),p==0x332bc)
        after, = (t for t in graph[u] if p!=0x32fe6 or t[0][0]==0x32fe8)
        own += edge_cycles(ins,cost,target,u[0],after[0])
        u = after
    assert own==13 and u[0][0]==0x32cd4 and u[1:]==(1,False)
    price = (own,)+tuple(own+t for t in rows[0x32cd4][:6])
    assert price==HEALTHY
    return price


def witness(archive):
    """Local positive-readiness control. No claim about its occurrence in the job."""
    batch = v.w.batch
    img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    times = []
    for ready in (0,1):
        cpu = batch.Piece(img)
        cpu.r[24] = ready
        cpu.word(28,0x2100,2)
        cpu.put(0x78b,1)
        cpu.put(0x78c,12500,2)
        cpu.put(first.SIGN,128)
        cpu.put(0x439,3)
        cpu.put(0x168b,first.cut.wake.SLOT,2)
        cpu.sreg = 128
        start = cpu.cy
        cpu.part(0x91de,0x91f4)
        assert cpu.steps[:2]==[0x91de,0x91e0] and cpu.steps[-1]==0x91f2
        assert cpu.sreg==128 and (0x1ee12 in cpu.steps)==bool(ready)
        assert 0x91e6 in cpu.steps
        times.append(cpu.cy-start-1)
    assert times==[37,210]
    return times


def calculate(root,archive,sources,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    writers = first.writers
    def validate(*args):
        writers(*args)
        nxt.pressure(*args)
    with patch.object(first,'writers',validate):
        first.linked(root,archive)
    rev.linked(root,archive,sources)
    control = witness(archive)
    profiles,tables,curves = [],[],{}
    heaters = []
    original = front.combine
    def record(rows,arcs,stop,prices):
        if prices.get(front.WAIT)==former.ZERO and front.HEAT not in stop:
            heaters.append(prices[front.HEAT])
        return original(rows,arcs,stop,prices)
    old,prior,refine = front.dms.foreground,feed.routes,feed.refine
    def check(*args):
        profiles.append(routes(*args))
        return prior(*args)
    def capture(rows,ins,labels,contexts,closed,sites,cost,target,cumulative):
        args = rows,ins,contexts,closed,sites,cost,target
        general = first.prices(*args)
        with patch.dict(first.GATES,rev.GATES):
            rejected = first.prices(*args)
        tables.append((general,rejected,healthy(rows,ins,contexts,sites,cost,target)))
        return old(rows,ins,labels,contexts,closed,sites,cost,target,cumulative)
    def compute(combine,rows,arcs,stop,prices,quiet):
        if prices[front.WAIT]==former.QUEUE:
            assert not curves and front.HEAT in stop and prices[front.HEAT]==OPEN
            (hot,feature), = profiles
            (general,rejected,discount), = tables
            assert not {front.HEAT,feed.FEATURE,wake.pressure.CLI,nxt.STORE}&quiet
            assert {0x91e0,0x9338,0x22b16,front.WAIT}<=quiet&feature
            # Remove the old null-pointer discount before evaluating an active descriptor.
            base = {p:r for p,r in prices.items() if p!=wake.pressure.CLI}
            def evaluate(allowed,active,extra):
                costs = former.replace(base,active,former.QUEUE)
                costs.update(extra)
                blocked = (stop-{front.HEAT})|(rows.keys()-allowed)
                return combine(rows,arcs,blocked,costs)
            curves['thermal'] = evaluate(hot,general,{})
            generalHeat,bed,both = heaters
            assert generalHeat==OPEN
            assert bed==front.CURVES['bedOff'] and both==front.CURVES['bothOff']
            curves['bedOff'] = evaluate(hot,general,{front.HEAT:bed})
            curves['feature'] = evaluate(feature,general,{})
            allow = {wake.pressure.CLI:discount}
            plan = {0x22b16:rev.PLANNER}
            curves['inRange'] = evaluate(feature,general,allow)
            curves['quiet'] = evaluate(quiet,general,{})
            curves['inRangeE0'] = evaluate(feature,rejected,allow|plan)
            curves['queued'] = evaluate(quiet,rejected,plan)
            assert evaluate(feature-{wake.pressure.CLI},rejected,plan)==curves['queued']
        return refine(combine,rows,arcs,stop,prices,quiet)
    with patch.object(front,'combine',record),patch.object(front.dms,'foreground',capture), \
         patch.object(feed,'routes',check), \
         patch.object(feed,'refine',compute):
        base = feed.run(root,archive,traces)
    assert curves['inRange']==curves['quiet'] and curves['inRangeE0']==curves['queued']
    assert tuple(t for t,_ in curves['bedOff'])==front.CURVES['bedOff']
    assert curves['thermal'][0]==(392,['0xe438']) and curves['feature'][0]==(300,['0x32fe2'])
    assert curves['queued'][0]==(170,['0x22b16']) and curves['quiet'][0]==(219,['0x9338'])
    assert [tuple(t for t,_ in curves[k]) for k in ('thermal','feature','quiet','queued')]==[
        OPEN,(300,301,303,304,306,308,310),UNBOUND,CURVE]
    return dict(build=base['build'],pressure=HEALTHY,local=control,**curves)


def schedule(row):
    """No new feature before B27566 and no further temperature work until B27761."""
    next_temp = 3576538
    if type(row.get('at')) is not int or not BEGIN<=row['at']<=END:
        raise ValueError('Expected an outer loop boundary after B27370')
    n = row.get('samples')
    if type(n) is not int or n!=0:
        raise ValueError('Invalid pressure sample count')
    if any(type(row.get(k)) is not int or row[k]!=x for k,x in
           dict(feature=0,unused=0,high=128,current=190,target=210).items()):
        raise ValueError('Expected clear feature, retired minimum and E0 outside tolerance')
    assert (BEGIN,END+1,next_temp)==tuple(v.BP+(b-v.B-1)*v.poll.GRID for b in (27370,27566,27761))
    assert 27370%v.tick.EVERY==0 and v.tick.EVERY==391
    assert [b for b in range(27371,27761) if b%391 in (196,0)]==[27566]
    assert first.stop.bound(0,195)==195 and first.stop.bound(196,194)==390
    assert v.C+next_temp<127771904
    return dict(begin=BEGIN,end=END,throughFeature=next_temp-1)


def window(prior,report):
    from joint import wait_rxcruisecut as cut
    old,_ = rev.window(prior)
    assert old['at']==455030 and old['samples']==1
    if sha256(report).hexdigest()!=PIN or not report.startswith(b'WAIT_RXCRUISECUT '):
        raise ValueError('Expected a bound cruise cut including LF')
    result = json.loads(report.split(b' ',1)[1])
    row = result['cut']
    assert row['at']==cut.AT==2245911 and row['memory']==cut.PIN
    assert result['previous']==27436 and result['previous']%v.tick.EVERY==66
    assert first.stop.bound(66,27565-27436)==195
    span = schedule(row)
    assert (result['nextFeature'],result['nextTemperature'])==(span['end']+1,span['throughFeature']+1)
    return dict(cut=row,**span)


def run(root,archive,sources,traces,prior,report):
    if not __debug__:
        raise ValueError('Enable assertions')
    span = window(prior.read_bytes(),report.read_bytes())
    curves = calculate(root,archive,sources,traces)
    return dict(**curves,**span,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    args = [Path(s).resolve() for s in sys.argv[1:]]
    print('WAIT_RXCRUISEFG',json.dumps(run(*args),sort_keys=True))
