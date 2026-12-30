"""X44 #2995. One feature tick after B26998, before any new thermal work."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfirstfg as first, wait_rxwakefg as wake

front,feed,former,v = first.front,first.feed,first.former,first.v
COUNT,STORE,TEST,EXIT = 0x277,0x32f94,0x32f9a,0x32f9c
BEGIN,END = first.NEXT,1975001
CURVE = first.CURVE
SAMPLE = first.sample


def fields(row,mem):
    if len(mem)!=8704 or mem[COUNT]!=1:
        raise ValueError('Expected one pressure sample')
    return row|dict(samples=mem[COUNT])


def sample(meta,mem,regs):
    return fields(SAMPLE(meta,mem,regs),mem)


def replay(*args):
    with patch.object(first,'sample',sample):
        return first.replay(*args)


def window(raw):
    record = dict(feature=0,high=128,unused=0,memory=first.cut.PIN,at=first.cut.AT)
    row = record|dict(samples=1)
    if raw!=('WAIT_RXNEXTCUT '+json.dumps(row,sort_keys=True)+'\n').encode():
        raise ValueError('Expected the pressure count and first foreground cut')
    assert first.window(('WAIT_RXFIRSTCUT '+json.dumps(record,sort_keys=True)+'\n').encode())==record
    assert (26998%v.tick.EVERY,v.tick.EVERY)==(19,391)
    assert [n for n in range(26999,27370) if n%391 in (196,0)]==[27175]
    assert first.stop.bound(196,194)==390 and 27370%391==0
    assert (BEGIN,END+1)==tuple(v.BP+(n-v.B-1)*v.poll.GRID for n in (27175,27370))
    return row


def anchors(ins):
    op = partial(front.fault.dms.axes.op,ins)
    assert [op(p) for p in (0x32cd0,0x32f8e,0x32f92,STORE,0x32f98,TEST,EXIT,0x32fba)]==[
        ('sts','0x0277, r1'),('lds','r18, 0x0277'),('subi','r18, 0xff'),('sts','0x0277, r18'),
        ('cpi','r18, 0x03'),('breq','.+2'),('rjmp','.-714'),('sts','0x0277, r1')]


def pressure(ins,g,r,c,code):
    anchors(ins)
    front.fault.reject_changes(anchors,ins,{0x32cd0:'0x0277, r2',0x32f8e:'r18, 0x0276',
        0x32f92:'r18, 0xfe',STORE:'0x0276, r18',0x32f98:'r18, 0x02',TEST:'.+4',EXIT:'.-712'})
    op = partial(front.fault.dms.axes.op,ins)
    marker = first.stop.tick.poll.marker
    stores = {STORE,0x32cd0,0x32fba}
    assert marker.writes(op,ins,COUNT)==stores
    assert not any(COUNT in s for s in marker.objects.expected().values())
    raw = first.stop.tick.phase.timer.raw
    for vector in raw.VECTORS:
        assert not raw.audit(code,vector)[1]&(stores|{feed.FEATURE,0x3339c,0x3338e,0x9f6a})
    # One clear can lead to at most one increment. No alternate entry or local loop.
    chain,local = feed.grant.duty.chain,feed.grant.duty.local
    chain(r,0x9f5e,0x9f62,0x9f64,0x9f66,0x9f6a)
    assert c[0x9f6a]==0x3338e and c[0x3339c]==feed.FEATURE
    for caller,entry,site in ((0x9f6a,0x3338e,0x3339c),(0x3339c,feed.FEATURE,STORE)):
        region = local(g,[entry],{})
        assert site in region and site not in local(g,g[site],{})
        assert {p:r[p]-region for p in region if r[p]-region}=={entry:{caller}}
    chain(r,0x32f8e,0x32f92,STORE,0x32f98,TEST,EXIT)
    assert g[TEST]=={EXIT,0x32f9e} and g[EXIT]=={0x32cd4}
    assert wake.pressure.CLI in region and wake.pressure.CLI not in local(g,[feed.FEATURE],{TEST:EXIT})


def run(root,archive,traces,report,extra=None,overrides=None):
    """Optional independent refinements supplied by the caller keep a separate result."""
    if not __debug__:
        raise ValueError('Enable assertions')
    row = window(report.read_bytes())
    prior = first.writers
    def validate(*args):
        prior(*args)
        pressure(*args)
    with patch.object(first,'writers',validate):
        first.linked(root,archive)
    extra,overrides = extra or {},overrides or {}
    profiles,tables,results = [],[],[]
    old,routes,refine = front.dms.foreground,feed.routes,feed.refine
    def check(ins,g,r,c):
        assert not extra.keys()&first.GATES.keys() and all(q in g[p] for p,q in extra.items())
        _,queued = wake.routes(ins,g,r,c)
        assert {0x9f66,0x9f6e,feed.FEATURE,STORE,EXIT,wake.pressure.CLI}<=queued
        profiles.append(queued-{wake.pressure.CLI})
        return routes(ins,g,r,c)
    def capture(rows,ins,labels,contexts,closed,sites,cost,target,cumulative):
        args = rows,ins,contexts,closed,sites,cost,target
        tables.append(first.prices(*args))
        if extra or overrides:
            with patch.dict(first.GATES,extra):
                tables.append(first.prices(*args))
        return old(rows,ins,labels,contexts,closed,sites,cost,target,cumulative)
    def compute(combine,rows,arcs,stop,prices,profile):
        if prices[front.WAIT]==former.QUEUE:
            active, = profiles
            assert not {front.HEAT,feed.FEED,feed.MOTOR,0x9d1c,0x9d1e}&active
            base = {p:r for p,r in prices.items() if p!=wake.pressure.CLI}
            for i,table in enumerate(tables):
                costs = former.replace(base,table,former.QUEUE)
                if i:
                    assert overrides.keys()<=rows.keys() and all(len(x)==7 for x in overrides.values())
                    costs.update(overrides)
                results.append(combine(rows,arcs,stop|(rows.keys()-active),costs))
        return refine(combine,rows,arcs,stop,prices,profile)
    with patch.object(front.dms,'foreground',capture),patch.object(feed,'routes',check), \
         patch.object(feed,'refine',compute):
        base = feed.run(root,archive,traces)
    queued = results[0]
    assert tuple(t for t,_ in queued)==CURVE and queued[0]==(219,['0x9338'])
    summary = dict(build=base['build'],cut=row,begin=BEGIN,end=END,queued=queued,
                   conditional=True,releaseProof=False,physicalAcceptance=False)
    if extra or overrides:
        _,summary['refined'] = results
    return summary


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Enable assertions')
    args = [Path(s).resolve() for s in sys.argv[2:]]
    if sys.argv[1]=='replay':
        print('WAIT_RXNEXTCUT',json.dumps(replay(*args),sort_keys=True))
    elif sys.argv[1]=='check':
        print('WAIT_RXNEXTFG',json.dumps(run(*args),sort_keys=True))
    else:
        raise ValueError('Expected replay or check')
