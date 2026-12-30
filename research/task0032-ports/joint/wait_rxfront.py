"""X44 #2995. Foreground interruptions during the second ASCII grant."""
from contextlib import redirect_stdout
from functools import cache, partial
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_adc_wrap as wrap
import solo_tx_dms_null as dms
import solo_tx_sense as sense
import solo_tx_grants as grants
from joint import wait_activeack as ack, wait_rxascii as ascii_job, wait_rxpoll as poll

d,fault,q = ack.d,ack.fault,poll.q
WAIT,HEAT = 0x9fe0,0xe438
ABSENT = {0xf08c,0x1d58c,0x242f0,0x32626,0x13ace,0x28262,0x277a0,0xdc9c,
          0x1168a,0x246d0,0x27812,0x2745c}
FAILURE = {0x2b4f8,0x27744}
MOTION = {0x342f4,0x342fe,0x3432a,0x34a92}
HOT = {0xbdaa,0xbdbc,0xd0c2}
PAUSE = {0x1d57e,0x1d5cc,0x1d5ae,0x1d5c8}


CURVES = {
    'general': (449,451,453,454,458,461,463),
    'zeroE': (392,394,396,398,400,402,404),
    'bedOff': (368,370,372,374,376,378,380),
    'bothOff': (329,331,333,335,337,339,341),
    'noHeater': (300,301,316,317,321,323,325),
}


def bound(j,mode='bedOff'):
    """Own foreground time to selection with j intervening occupied slots."""
    if type(j) is not int or not 0<=j<7 or mode not in CURVES:
        raise ValueError('Expected 0..6 displaced admissions and a reviewed mode')
    return CURVES[mode][j]+6


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(p,*items):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(0x342ee,'cpi r24, 0x1c','cpc r25, r1','brne .+2','rjmp .+1122','brcc .+50',
        'cpi r24, 0x02','cpc r25, r1','brcs .+74')
    row(0x34a90,'sbrs r18, 1','rjmp .+8')
    row(0xb040,'movw r26, r16','ld r14, x+','ld r15, x','movw r10, r14','eor r10, r10',
        'ldi r27, 0x02','and r11, r27','movw r12, r14','eor r12, r12','ldi r30, 0x04',
        'and r13, r30','mov r4, r1','mov r5, r1','movw r6, r4','sbrs r15, 2','rjmp .+14',
        'movw r26, r16','adiw r26, 0x1e','ld r4, x+','ld r5, x+','ld r6, x+','ld r7, x')
    row(0xbd9e,'eor r14, r14','ldi r31, 0x08','and r15, r31','cp r12, r1','cpc r13, r1',
        'brne .+4','jmp 0xd0ae','cp r4, r1','cpc r5, r1','cpc r6, r1','cpc r7, r1',
        'breq .+4','jmp 0xd0ba')
    row(0xd0ba,'or r14, r15','brne .+4','jmp 0xbdda','jmp 0xbdbe')
    row(0x1d556,'lds r24, 0x0a6a','cpi r24, 0x04','breq .+110','brcc .+30',
        'cpi r24, 0x01','breq .+74','cpi r24, 0x02','breq .+96')
    row(0x2b4f8,'cli ','lds r24, 0x06b9','ori r24, 0x04','sts 0x06b9, r24')
    row(0x27744,'cli ','lds r29, 0x0aa2')
    row(0xa046,'call 0x2eeb0')
    row(0x2eeb4,'ldi r25, 0x00','ldi r24, 0x00','call 0x2ee78',
        'lds r28, 0x0a35','lds r29, 0x0a36','ldi r24, 0x01','sbiw r28, 0x00',
        'brne .+2','ldi r24, 0x00','sts 0x0a43, r24','sbiw r28, 0x00','breq .+14')
    row(0x2ee78,'lds r18, 0x0a37','lds r19, 0x0a38','movw r20, r24','sub r20, r18',
        'sbc r21, r19','breq .+38')
    row(0x9fe6,'lds r24, 0x168f','cpse r24, r1','rjmp .+156')


def routes(ins,g,r,c):
    anchors(ins)
    ack.anchors(ins)
    fault.reject_changes(anchors,ins,{0xb052:'r30, 0x08',0xd0bc:'.+2',0x342f8:'r24, 0x01',
        0x9fe6:'r24, 0x168b',0x1d556:'r24, 0x0a6b'})
    assert 0x2eeae in g[0x2ee86] and 0x2eee2 in g[0x2eed2]
    assert c[0xa046]==0x2eeb0 and c[0x2eeb8]==0x2ee78
    assert {p:r[p] for p in MOTION|HOT|PAUSE}=={
        0x342f4:{0x342f2},0x342fe:{0x342fc},0x3432a:{0x342f6},0x34a92:{0x34a90},
        0xbdaa:{0xbda8},0xbdbc:{0xbdb6},0xd0c2:{0xd0bc},0x1d57e:{0x1d55e},
        0x1d5cc:{0x1d55c},0x1d5ae:{0x1d562},0x1d5c8:{0x1d566}}
    assert ascii_job.a.EXPECTED[1:]==((1026,6,104),(2,6,105),(292,8,1),
                                      (268,8,1),(2,6,400),(2,6,114),(3,6,110))
    assert ascii_job.a.fields(1)[30]==bytes((210,0,0,0))
    graph = ins,g,r,c
    op = partial(fault.dms.axes.op,ins)
    assert {m:d.dispatch(op,g,m) for m in d.ENTRY}==d.ENTRY
    roots = {d.HEAD,*d.ENTRY.values()}
    def paths(extra):
        return ack.paths(graph,roots,ack.NORMAL|extra)
    callers = r[0x9f90]
    assert callers&paths({0x342f4})=={0xb34e,0xbdc6,0x346e2,0x14b9e}
    normal = paths(MOTION|HOT|PAUSE|FAILURE)
    assert callers&normal=={0xb34e} and WAIT in normal
    assert {WAIT,HEAT,0x32fe2,*sense.FIRST}<=normal
    assert not normal&ABSENT
    assert 0xbdc6 in paths(MOTION|PAUSE|FAILURE)
    assert 0x1d58c in paths(MOTION|HOT|FAILURE)
    assert 0x2b4f8 in paths(MOTION|HOT|PAUSE)
    assert 0x9f90 not in ack.paths(graph,roots-{0xb346},ack.NORMAL|MOTION|HOT|PAUSE|FAILURE)
    return len(normal)


def combine(rows,arcs,stop,prices):
    """Propagate site bounds backwards only across proven open instructions."""
    @cache
    def cost(p,n):
        if not n or p in stop:
            return 0
        t = rows[p][n-1]
        if p in prices:
            t = min(t,prices[p][n-1])
        if p in arcs:
            t = min(t,max(w+cost(v,n-1) for w,v in arcs[p]))
        return t
    summary = []
    for n in range(1,8):
        best = max(cost(p,n) for p in rows)
        summary.append((best,[hex(p) for p in sorted(rows) if cost(p,n)==best]))
    cost.cache_clear()
    return summary


def collect(ins,labels,contexts,closed,sites,cost,target,cumulative):
    args = ins,labels,contexts,closed,sites,cost,target,cumulative
    rows = wrap.foreground(*args,extended=True)[0]
    service = contexts[sense.SERVICE]['graph']
    sense.validate(ins,contexts,nx.DiGraph((u[0][0],v[0][0]) for u,v in service.edges),target)
    still,_ = dms.foreground(rows,*args)
    prior,drain = grants.evaluate,[]
    def exercise(ins,sites,cost,target,solve,snapshots,duties):
        drain.append(solve({0x2ee86:0x2eeae,0x2eed2:0x2eee2})[WAIT])
        return prior(ins,sites,cost,target,solve,snapshots,duties)
    with patch.object(grants,'evaluate',exercise):
        plain,_,_,split = q.heater.rows(ins,contexts,closed,sites,cost,target,cumulative,
                                       warm=0xe0c8,split=True)
    idle, = drain
    assert idle==(208,210,212,213,215,220,222)
    nodes = [(u[0][0],u[1]) for ctx in contexts.values() for u in ctx['graph']]
    arcs = {}
    def observe(edges,blocked,charge,limit):
        assert len(edges)==len(nodes)==107545
        omit = set()
        for i,(p,on) in enumerate(nodes):
            if not on:
                continue
            if blocked[i] or not edges[i] or any(blocked[j] for j in edges[i]):
                omit.add(p)
                continue
            arcs.setdefault(p,set()).update((charge[i]+4*(p in sites),nodes[j][0]) for j in edges[i])
        for p in omit:
            arcs.pop(p,None)
        return []
    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    assert set(arcs)<=rows.keys() and ABSENT|FAILURE<=rows.keys()
    def cases(wait,bed=1,hot=1,skip=False):
        prices = dict(still)
        if wait:
            prices[WAIT] = wait
        modes = [a[0][HEAT] for (c,h,b,sole),a in split.items() if not sole and b<=bed and h<=hot]
        prices[HEAT] = tuple(map(max,zip(*modes,strict=True)))
        return combine(rows,arcs,ABSENT|FAILURE|({HEAT} if skip else set()),prices)
    return dict(general=cases(None),zeroE=cases(idle),bedOff=cases(idle,0),
                bothOff=cases(idle,0,0),noHeater=cases(idle,skip=True),
                noHeaterQueued=cases(plain[WAIT],skip=True),idleWait=idle,queuedWait=plain[WAIT])


def linked(root,archive):
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = fault.prepare(archive,root)
    count = routes(ins,g,r,c)
    assert count==39736
    src = root/'tools/task0034'
    mask = runpy.run_path(str(src/'foreground-irq-masks.py'))
    ctx = runpy.run_path(str(src/'contextual-stack-diagnostic.py'))
    results = []
    def inspect(ins,labels,contexts,cost,terminal,source,sites):
        def price(ins,contexts,cost,closed):
            results.append(collect(ins,labels,contexts,closed,sites,cost,irq['target'],mask['cumulative']))
            return mask['cumulative'](ins,contexts,cost,closed)
        with patch.dict(mask['analyze'].__globals__,cumulative=price):
            return mask['analyze'](ins,labels,contexts,cost,terminal,source,sites)
    z = q.steady.Image(archive)
    with z.z,patch.dict(mask['inventory'].__globals__,analyze=inspect):
        report = mask['inventory'](z,q.steady.BOARD,ctx['fg'],irq,price_eeprom=True)
    assert report['eepromAdmission']['maxInFlightInstructionCycles']==6
    row, = results
    return count,row


def run(root,archive,folder):
    if not __debug__:
        raise ValueError('Enable assertions')
    with redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()):
        count,rows = linked(root,archive)
    assert {k:tuple(t for t,pcs in rows[k]) for k in CURVES}==CURVES
    assert rows['noHeater']==rows['noHeaterQueued']
    seeds = []
    poll.host.methods()
    for ms,(pin,_) in poll.host.actual.PINS.items():
        data = poll.host.actual.load(folder/f'pause-{ms}.json',pin)
        seed = poll.seed(data)
        state = data['states'][2]
        assert state['at']==seed['origin']-10000==114628895
        assert state['e']==state['lines']==state['terminal']==0
        assert data['published'][794][:2]==[25440,114544460]
        assert seed['wraps'][0]<114544460<state['at']<seed['origin']+poll.SPAN<seed['wraps'][1]
        seeds.append(seed)
    assert len(seeds)==4 and seeds==[seeds[0]]*4
    assert seeds[0]['wraps']==[110994688,127771904]
    return dict(build=2995,routes=count,curves=rows,wraps=seeds[0]['wraps'],conditional=True,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXFRONT',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
