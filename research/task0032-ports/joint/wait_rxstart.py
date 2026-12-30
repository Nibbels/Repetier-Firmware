"""X44 #2995. First Stream grant through the four UDR reads of G28 LF."""
from contextlib import redirect_stdout
from functools import partial
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_adc_wrap as wrap
from joint import wait_activeascii_host as host, wait_activepath as active, wait_activequota as q

T = (940,3941,6942,9943,12944)
B = (1528,5624,9720,13816)
O = (1464,17848)
G,FRAME,READ,RX = 10000,640,33,82
IDLE = {0xe716:0xe780,0xe7c4:0xe7c6,0x310c4:0x310c6,0x31100:0x31114,
        0xec3c:0xec40,0xec46:0xebec,0x30f8e:0x30f90}


def timer(g,start,ins,irq,blocked):
    from pwm_sample_state import edge_cycles
    op = partial(q.steady.op,ins)
    for i in range(4):
        assert op(0xe6fe+4*i)==('lds',f'r{12+i}, 0x{0x4ff+i:04x}')
        assert op(0x30f66+4*i)==('lds',f'r{20+i}, 0x{0x46e+i:04x}')
        assert op(0x30f76+4*i)==('lds',f'r{24+i}, 0x{0x46a+i:04x}')
    assert op(0x310c0)==op(0xec38)==('lds','r24, 0x0673')
    assert op(0x310fa)==op(0xec40)==('lds','r24, 0x0487')
    assert [op(p) for p in (0x310c4,0xec3c)]==[('sbrs','r24, 2'),('sbrc','r24, 2')]
    assert [ins[p][1] for p in IDLE]==['breq','brne','sbrs','breq','sbrc','breq','brne']
    assert [ins[p][1] for p in range(0xe7a0,0xe7aa,2)]==['sei','nop','nop','nop','cli']
    rules = active.NORMAL | active.idle.IDLE | IDLE
    view = nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h = view.subgraph(nx.descendants(view,start)|{start}).copy()
    assert len(h)==379 and IDLE.items()<={(u[0],v[0]) for u,v in h.edges}
    assert [u[0] for u in h if not h[u]]==[0xe6a2] and ins[0xe6a2][1]=='reti'
    assert not {0x2ee72,0x2d216,0x31102}&{u[0] for u in h}
    edge = partial(edge_cycles,ins,irq['cost'],irq['target'])
    nx.set_edge_attributes(h,{(u,v):edge(u,v) for u,v in h.edges},'weight')
    gates,seen = active.openings(h,{start},blocked,edge,3)
    first, = (u for u in h if u[0]==0xe7a4)
    assert {u[0] for u in seen-blocked}=={0xe7a4,0xe7a6}
    assert {v[0] for u in h if u[0]==0xe7a6 for v in h[u] if v not in blocked}=={0xe7a8}
    # Use the hardware minimum of 8 for the lower bound and reserve 10 above.
    least = 8+nx.shortest_path_length(h,start,first,weight='weight')
    upper = 10+nx.dag_longest_path_length(h)+irq['cost']('reti')
    found = least,tuple(10+n for n in gates),upper
    assert found==(126,(172,173,174),596)
    return found


def linked(root,archive):
    # Reuse the linked interrupt and foreground inventories in one pass.
    src = root/'tools/task0034'
    sys.path[:0] = [str(src),str(root/'tools/task0032')]
    load,previous = runpy.run_path,q.steady.xgate
    irq = load(str(src/'irq-mask-cfg.py'))
    times,prices = [],[]
    def capture(g,start,ins,gate,blocked):
        times.append(timer(g,start,ins,irq,blocked))
        return previous(g,start,ins,gate,blocked)
    def observe(path,*args,**kwargs):
        module = load(path,*args,**kwargs)
        if Path(path)==src/'foreground-irq-masks.py':
            base = module['analyze']
            def inspect(ins,labels,contexts,cost,terminal,source,sites):
                def collect(ins,contexts,cost,closed):
                    prices.append(wrap.foreground(ins,labels,contexts,closed,sites,cost,
                                                  irq['target'],module['cumulative']))
                    return module['cumulative'](ins,contexts,cost,closed)
                with patch.dict(base.__globals__,cumulative=collect):
                    return base(ins,labels,contexts,cost,terminal,source,sites)
            module['inventory'].__globals__['analyze'] = inspect
        return module
    with patch.object(runpy,'run_path',observe),patch.object(q.steady,'xgate',capture):
        result = q.check(root,archive)
    assert prices==[[456,557,697]] and len(times)==1
    assert result['pwmBySync'][0]==[576,822] and result['perSlot'][2:]==(85,RX)
    return times[0],prices[0][0]+6,result['pwmBySync'][0][1]


def budget(timer=(126,(172,173,174),596),fg=462,pwm=822):
    """Fixed flag phase. Bound busy intervals, allowing either B/T priority order."""
    least,gates,whole = timer
    assert all(y-x==p for seq,p in ((T,3001),(B,4096),(O,16384)) for x,y in zip(seq,seq[1:]))
    assert 0<least<=gates[0] and gates==(gates[0],gates[0]+1,gates[0]+2)
    assert gates[-1]<whole and 0<fg and 232<=pwm
    # Until the last B flag, overcharge a separate foreground delay per IRQ.
    end = 0
    stops = []
    for t,price in ((T[0],whole),(O[0],85),(B[0],pwm),(T[1],whole),(B[1],pwm),(T[2],whole)):
        end = max(t,end)+fg+price
        stops.append(end)
    assert stops[2]<T[1] and stops[4]<T[2] and end<B[2]
    # Even the shortest B crosses the T flag. No idle gap before T.
    assert 0<T[3]-B[2]<232 and T[3]<G<T[3]+least
    common = B[2]-G+fg+pwm
    head = common+gates[1]
    assert head+RX<2*FRAME
    # Only B then RX, or RX directly, at the T gate. If RX2 was already
    # pending at RX1 selection, the next resumed NOP gives it a slot.
    tail = whole-least
    late = tail+RX+fg+READ
    second = max(head+RX+1+READ-FRAME,late)
    assert FRAME+second+RX-READ<3*FRAME
    # Before LF there are at most three RX. T must already have returned.
    t_end = common+whole+3*RX
    assert t_end<3*FRAME
    delays = [head+READ,second,late,RX+fg+READ]
    assert max(delays)<2*FRAME
    last = max(i*FRAME+n+RX-READ for i,n in enumerate(delays))
    assert G+last<min(T[4],B[3],O[1])
    # End of B to next ADC poll. A restart precedes RETI by at least 72.
    ends = [stops[2],stops[4],G+common+gates[0]]
    adc = [b+153-e+72 for b,e in zip(B[1:],ends,strict=True)]
    assert min(adc)>14*128 and all(e-b<4032 for b,e in zip(B,ends))
    return dict(pre=stops,lastTimer=t_end,udr=delays,lastRX=last,adc=adc)


def trace(d,events):
    s = d['states'][0]
    at = s['at']
    g = at+G
    assert at==11257800 and d['sender'][0]==[g,'G28\n']
    assert all(s[k]==0 for k in ('commands','edges','zref','cmp','active','lines','queued','terminal','loss','e'))
    assert s['z']==[0]*5 and d['timer3']<at<g+T[4]-G<d['wrap']
    assert d['received'][:4]==[[g+i*FRAME,b] for i,b in enumerate(b'G28\n')]
    assert d['received'][4][0]>d['commands'][0]>at+T[4]
    rows = {int(k):v for k,v in d['rows'].items()}
    assert set(rows)=={17,21,22,23,25,26}
    def arrivals(k):
        return [r[0]-at for r in rows[k] if r[0]>=at]
    assert arrivals(17)[:5]==list(T) and arrivals(22)[:4]==list(B) and arrivals(23)[:2]==list(O)
    assert all(r[-1]<at for v in rows.values() for r in v if r[0]<at)
    assert min(arrivals(21)[0],arrivals(26)[0])>T[4]
    assert rows[22][225]==[g-280,g-280,g-197,g+53]
    assert d['published'][6][:2]==[224,11259748] and d['published'][7][0]==256
    assert rows[17][312]==[g-57,g+57,g+689]
    assert d['deferred'][0][:2]==[g+56,0x2f034]
    assert rows[17][312][2]-rows[17][312][1]-RX==550
    lag = []
    for i,((due,selected,end),(a,t,b)) in enumerate(zip(rows[25][:4],d['reads'][:4],strict=True)):
        assert [a,b]==d['received'][i] and due==a and end-selected==RX and t-selected==READ
        lag.append(t-a)
    assert lag==[231,83,34,33]
    made,sent = host.actual.ring(d['tx'].encode('latin1'),events)
    assert s['tx']==103 and sent[102]==(10346319,10347478)
    assert made[103][0][0]==11277663 and sent[103][0]==11277716
    assert sent[102][1]<at<at+T[4]<made[103][0][0]
    return lag


def run(root,archive,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    host.methods()
    h = host.host()
    assert host.ascii_batch(h,1)==1+G+3*FRAME and h.batches[0]==b'G28\n'
    rows = []
    for ms,pins in host.actual.PINS.items():
        d,obs = (host.actual.load(traces/f'pause-{ms}.{ext}',pin)
                 for ext,pin in zip(('json','obs'),pins,strict=True))
        assert d['ms']==ms
        rows.append(trace(d,obs))
    assert len(rows)==4 and rows==[rows[0]]*4
    with redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()):
        prices = linked(root,archive)
    result = budget(*prices)
    assert all(a<=b for a,b in zip(rows[0],result['udr'],strict=True))
    return dict(prices=prices,observed=rows[0],runs=len(rows),bounds=result,
                conditional=True,physicalAcceptance=False,releaseProof=False,serverProof=False)


if __name__=='__main__':
    print('WAIT_RXSTART',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
