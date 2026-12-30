"""X44 #2995. ADC sample data cannot change selection of the first idle continuation."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpublish as pub, wait_rxphase as z

poll,tick,phase = pub.poll,pub.tick,pub.phase
fault = tick.fault
COUNT,SUM = 0x4cd,0x4ce
SAMPLE,RESTART,END = 0xe022,0xe138,0xe142
DIES = {14:{0xe1e4,0xe260},15:{0xe1e8,0xe25e},25:{0xe162,0xe24a}}


def window(count,through):
    """Cover even a selection delayed after F12. Each B adds at most one."""
    if type(count) is not int or count!=23 or type(through) is not int or through<z.F12:
        raise ValueError('Expected the pinned count and at least the continuation flag')
    table = poll.calendar(63)
    before = [r for r in table['b'] if r['flag']<=through]
    if count+len(before)>=32:
        raise ValueError('ADC publication no longer excluded')
    assert [r['n'] for r in before]==list(range(25464,25472))
    assert [r['count'] for r in before]==list(range(count,31))
    assert (before[-1]['flag'],table['b'][8]['flag'])==(32145,36241)
    return count+len(before)


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xe016,'lds r24, 0x007a','andi r24, 0xd0','cpi r24, 0x90','breq .+2',
        'rjmp .+288','lds r14, 0x0078','lds r15, 0x0079','lds r24, 0x04ce',
        'lds r25, 0x04cf','add r14, r24','adc r15, r25','lds r24, 0x04cd',
        'subi r24, 0xff','cpi r24, 0x20','brcc .+2','rjmp .+768')
    row(0xe342,'sts 0x04cf, r15','sts 0x04ce, r14','sts 0x04cd, r24','rjmp .-536')
    row(RESTART,'lds r24, 0x007a','ori r24, 0x50','sts 0x007a, r24')
    row(0xe162,'lds r25, 0x0109')
    row(0xe1e4,'lds r14, 0x0c27','lds r15, 0x0c28')
    row(0xe24a,'pop r25')
    row(0xe25e,'pop r15','pop r14')


def direct(ins,code,graph):
    """Check all direct accesses, startup exclusion, and other vector owners."""
    op = partial(fault.dms.axes.op,ins)
    watched = {0x78,0x79,COUNT,SUM,SUM+1}
    sites = set()
    for pc in ins:
        name,arg = op(pc)
        if name in ('lds','sts') and int(arg.split(',')[name=='lds'],0) in watched:
            sites.add(pc)
    group = {SAMPLE,0xe026,0xe02a,0xe02e,0xe036,0xe0fa,0xe0fe,0xe102,0xe342,0xe346,0xe34a}
    assert sites==group|{0x35ece,0x35ed2,0x35ed6,0x35f30,0x35f34}
    d = tick.poll.direct
    assert not sites&d.reach(graph,d.HEAD,{d.ACTION})
    for v in phase.timer.raw.VECTORS:
        found = phase.timer.raw.audit(code,v)[1]&sites
        assert found==(group if v==22 else set())
    assert all(not watched&s for s in tick.poll.marker.objects.expected().values())


def live(g,op,reg):
    """On every possible tail, the first mention must replace the entire byte."""
    ends = DIES[reg]
    h = nx.subgraph_view(g,filter_edge=lambda u,v:u[0] not in ends)
    part = nx.descendants(h,(RESTART,()))|{(RESTART,())}
    assert {u[0] for u in part if not h[u]}==ends
    assert nx.is_directed_acyclic_graph(h.subgraph(part))
    for pc,_ in part:
        name,arg = op(pc)
        # No implicit pair, indirect address, arithmetic carry or callee use.
        assert name in {'ori','sbic','pop','sts','brcs','sbrs','in','sbis',
                        'rjmp','subi','ldi','cpi','cli','sbrc','lds'}
        if pc in ends:
            assert name in ('pop','lds') and arg.split(',')[0]==f'r{reg}'
        else:
            assert f'r{reg}' not in arg.split(', ')
    return len(part)


def linked(root,archive):
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,*rest = fault.prepare(archive,root)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    anchors(ins)
    fault.reject_changes(anchors,ins,{0xe026:'r15, 0x0078',0xe034:'r14, r25',
        0xe036:'r24, 0x04ce',0xe03c:'r24, 0x1f',0xe34a:'0x04cd, r14',
        0xe1e4:'r15, 0x0c27',0xe24a:'r24'})
    direct(ins,code,(ins,*rest))
    assert tick.pwm(code,ins,irq['cost'])==206
    g,_ = phase.irq_graph(code,22)
    assert phase.count(g,{SAMPLE})==phase.count(g,{0xe102,0xe34a})==1
    route = [SAMPLE,0xe026,0xe02a,0xe02e,0xe032,0xe034,0xe036,0xe03a,0xe03c,
             0xe03e,0xe040,0xe342,0xe346,0xe34a,0xe34e,RESTART,0xe13c,0xe13e,END]
    for a,b in zip(route,route[1:]):
        assert set(g[a,()])=={(b,())}|({(0xe042,())} if a==0xe03e else set())
    assert set(g.pred[SAMPLE,()])=={(0xe01e,())}
    op = partial(fault.dms.axes.op,ins)
    lengths = [live(g,op,r) for r in DIES]
    assert lengths==[99,99,32]
    img = pub.batch.a.tx.w.cold_boot.linked.Image(archive,pub.batch.a.tx.w.image.BOARD)
    return lengths,slices(img,route)


def slices(img,route):
    """Independent linked checks including carry across the low byte."""
    cpu = pub.batch.Piece(img)
    total = 0
    for n in range(23,31):
        for prior in (0xff,n*1023):
            for value in range(1024):
                cpu.put(0x78,value,2)
                cpu.put(0x7a,0x97)
                cpu.put(COUNT,n)
                cpu.put(SUM,prior,2)
                cpu.sreg = 0
                t = cpu.cy
                cpu.part(SAMPLE,END)
                assert cpu.steps==route[:-1] and cpu.cy-t==30
                assert cpu.get(COUNT)==n+1 and cpu.get(SUM,2)==prior+value
                assert cpu.get(0x7a)==0xd7 and cpu.sreg==0x15
                total += 1
    cpu.put(COUNT,31)
    cpu.part(SAMPLE,0xe342,0xe042)
    assert cpu.pc==0xe042
    return total


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Active assertions required')
    assert z.start(z.SEED)==40153 and z.F12==34861 and z.CUT==114638883
    cut = z.F12+z.pair.FG[0]+6+z.pair.t.RX
    assert cut==35157 and 32145+1919<z.F12<cut<36177
    rows = [poll.seed(poll.host.actual.load(traces/f'pause-{ms}.json',pin))
            for ms,(pin,_) in poll.host.actual.PINS.items()]
    assert len(rows)==4 and all(s==rows[0] for s in rows)
    seed = rows[0]
    assert (seed['lastReturn'],seed['lastPublication'])==(-290,25440)
    maximum = window(seed['priorSamples'],cut)
    lengths,cases = linked(root,archive)
    return dict(build=2995,start=z.CUT,flag=z.F12,selectionBy=cut,lastB=25471,
                maxCount=maximum,firstPublicationFlag=36241,liveNodes=lengths,cases=cases,
                cycles=30,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXSUM',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
