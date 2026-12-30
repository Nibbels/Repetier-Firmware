"""X44 #2995. Open thermal work and E inhibit up to the third possible feature post."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_fg_inhibit as inhibit
from joint import wait_rxcruisefg as prior, wait_rxcruisecut as cut, wait_rxsettle as proof

front,feed,v = prior.front,prior.feed,prior.v
BEGIN,END = 3576538,4379353
PIN = 'f07de5294ecc1241d1650ead34d694a894ab5f07b7503e632669c2c6553522ad'
THERMAL = prior.OPEN
MASK,FAULT = 0xa45,0x246cc
WRITES = {0x2836e,0x313c0,0x332b6,0x1ec90}
CALLERS = {0xa736,0x246c8,0x274e8,0x2b44a,0x32ff0,0x3308c,0x35e90}


def posts(samples,end):
    if type(samples) is not int or type(end) is not int or not 0<=samples<=2 or not BEGIN<=end:
        raise ValueError('Expected an initial pressure count and a horizon from B27761')
    if end>=cut.date(27957):
        raise ValueError('A third feature post is possible')
    ticks = [n for n in range(27437,27957) if n%v.tick.EVERY in (196,0)]
    assert ticks==[27566,27761] and cut.date(ticks[-1])==BEGIN and cut.date(27957)==END+1
    if samples+len(ticks)>=3:
        raise ValueError('The pressure window could be complete')
    return ticks


def evidence(raw):
    record = proof.load('CRUISEFG',raw,PIN)
    row = record['cut']
    assert row['at']==cut.AT and row['memory']==cut.PIN and not row['feature']
    assert row['high']==128 and not row['unused'] and record['throughFeature']==BEGIN-1
    assert cut.MASKED[MASK-0xa35]==0 and cut.date(27436)<=row['at']<cut.date(27437)
    assert tuple(t for t,_ in record['thermal'])==THERMAL
    assert tuple(t for t,_ in record['bedOff'])==front.CURVES['bedOff']
    assert v.C+END<127771904 and 27957%391==196
    return record,posts(row['samples'],END)


def anchors(ins):
    op = partial(front.fault.dms.axes.op,ins)
    assert [op(p) for p in (0x246d0,0x246f2,0x246f6,0x246fa)]==[
        ('cli',''),('sts','0x0aa2, r24'),('call','0x2b444'),('call','0x246ba')]
    assert [op(p) for p in (0x246c6,0x2b448,0x32fee,0x313be)]==[
        ('ldi','r24, 0x02'),('ldi','r24, 0x10'),('ldi','r24, 0x08'),('andi','r24, 0xfb')]


def interrupt(ins,archive):
    timer = inhibit.vectors(archive)
    inhibit.inhibited(ins,timer)
    root = inhibit.irq.VECTORS[17],()
    assert {q[0] for u in timer if u[0]==FAULT for q in timer.pred[u]}=={0x2cf08,0x2d104,0x2d9d4}
    assert {u[0] for u in timer}&CALLERS=={0x246c8,0x2b44a}
    clean = nx.subgraph_view(timer,filter_node=lambda u:u[0]!=FAULT)
    pcs = {u[0] for u in nx.descendants(clean,root)}
    assert pcs&(CALLERS|WRITES|{0x1ec84})=={0x313c0}


def foreground(ins,g,r,c):
    prior.routes(ins,g,r,c)
    op = partial(front.fault.dms.axes.op,ins)
    assert r[0x1ec84]==CALLERS
    assert prior.first.stop.tick.poll.marker.writes(op,ins,MASK)==WRITES-{0x1ec90}
    d = feed.d
    roots = {d.HEAD,*d.ENTRY.values()}
    skip = feed.grant.ack.NORMAL|front.MOTION|front.HOT|front.PAUSE|front.FAILURE
    prefix = set(range(d.MACHINE,0xafb8,2))
    def record(p):
        prefix.add(p)
        return op(p)
    assert {m:d.dispatch(record,g,m) for m in d.ENTRY}==d.ENTRY
    assert not prefix&c.keys()
    def cases(gates):
        # No restriction at the DMS or temperature tests for the mask proof.
        return prefix|feed.grant.ack.paths((ins,g|gates,r,c),roots,skip)
    occupied = {0x32bb4:{0x32bb8}}
    assert cases({})&CALLERS=={0xa736,0x32ff0}
    assert cases(occupied)&CALLERS=={0x32ff0}
    normal = cases(occupied|{prior.nxt.TEST:{prior.nxt.EXIT}})
    assert not normal&(CALLERS|WRITES|{0x1ec84,prior.wake.pressure.CLI})
    assert {front.HEAT,feed.FEATURE,feed.grant.MANAGE,prior.nxt.STORE,0x9d1e}<=normal


def run(root,archive,report):
    if not __debug__:
        raise ValueError('Enable assertions')
    record,ticks = evidence(report.read_bytes())
    with patch.object(front.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = front.fault.prepare(archive,root)
    build = front.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    prior.first.stop.gates(ins,g,r,c,code)
    prior.nxt.pressure(ins,g,r,c,code)
    anchors(ins)
    front.fault.reject_changes(anchors,ins,{0x246f6:'0x2b446',0x32fee:'r24, 0x04',0x313be:'r24, 0xf7'})
    foreground(ins,g,r,c)
    interrupt(ins,archive)
    return dict(build=2995,begin=BEGIN,through=END,posts=ticks,eInhibit=0,
                thermal=record['thermal'],bedOff=record['bedOff'],conditional=True,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    args = [Path(s).resolve() for s in sys.argv[1:]]
    print('WAIT_RXBRAKEFG',json.dumps(run(*args),sort_keys=True))
