"""X44 #2995, nominal 3000 on the actual queue wait via 0xecda.

Conditional on a running unmodified CTC clock and both final flags clear.
Run with the clean source and Arduino archive passed to solo_tx_phase.
"""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_uart as uart
import solo_tx_cmp_wait as wait
import solo_tx_dms_tail as dms_tail
import solo_tx_phase
import solo_tx_slots as slots
import solo_tx_timer_compare as compare
from joint import step_third_z as stamp

NOMINAL, SKEW = 3000,4
TX_MIN, WAIT_MIN, FUTURE_MIN = 61,199,384


def ticks(level):
    """Two byte products and the low word subtraction at 0x31064."""
    assert 0<=level<=15
    word = level*0xb9 + ((level*0x0b & 255)<<8)
    return (word-0xe88e) & 65535


def cadence():
    # Inverse image of the unsigned comparison at 0x2842e. The
    # early return on zero matters: a brake value of 16 is impossible.
    inverse = [((y-15+(1<<31)) % (1<<32))-(1<<31) for y in range(31)]
    assert inverse==list(range(-15,16))
    levels = {15} | {state&15 for state in range(256)}
    for pending in inverse:
        if pending:
            magnitude = (-pending if pending<0 else pending)&255
            assert 1<=magnitude==abs(pending)<=15
            levels.update(max(current,16-magnitude) for current in range(16))
    assert levels==set(range(16))
    periods = [ticks(i) for i in sorted(levels)]
    assert periods==[(i+2)*3001 for i in range(16)]
    assert 0<periods[0]==6002 and periods[-1]==51017<65536
    assert -(1<<31)<periods[0]-stamp.MAX<periods[-1]+65535<1<<31
    return periods


def retry(age,phase,level):
    """Nonzero deadline in r22..25. age is the signed word at 0x0208."""
    assert -65535<=age<=stamp.MAX and 0<=phase<=65535
    due = ticks(level)-age
    return due if phase<due else phase+1


def first(correction):
    assert 0<=correction<1<<31
    return min(NOMINAL,correction) if correction else NOMINAL


def bound(earliest):
    """Upper bounds on TCNT1 for an absolute Timer1 floor from TX."""
    assert 1<=earliest<=NOMINAL-SKEW
    tx = NOMINAL-earliest-SKEW
    return dict(earliest=earliest,tx=tx,sample=tx+TX_MIN+WAIT_MIN,
                deadlineSample=tx+TX_MIN+FUTURE_MIN)


def limits():
    return dict(recent=bound(1387),broad=bound(1408))


def age_limit(counter,earliest,level=0):
    """Signed age sufficient at TX, allowing a shortened first TOP."""
    assert 0<=counter<=bound(earliest)['tx']
    return ticks(level)-(counter+earliest+SKEW)


def anchors(ins,irq):
    stamp.anchors(ins,irq)
    uart.z_anchors(ins,irq)
    op = partial(slots.axes.op,ins)
    def line(p,q,items):
        assert [op(k) for k in sorted(k for k in ins if p<=k<q)]==items
    assert op(0x311e8)==('sbi','0x11, 3')
    assert op(0x31010)==('sbic','0x16, 1')
    line(0x31014,0x31024,[('lds',f'r{i+8}, 0x{0x208+i:04x}') for i in range(4)])
    line(0x283ee,0x283f6,[('cpc' if i else 'cp',f'r{i+22}, r1') for i in range(4)])
    line(0x28412,0x28416,[('mov','r19, r30'),('andi','r19, 0x0f')])
    line(0x28430,0x2843c,[('mov','r18, r22'),('sbrc','r25, 7'),('neg','r18'),
         ('ldi','r25, 0x10'),('sub','r25, r18'),('cp','r19, r25')])
    line(0x2843e,0x28442,[('mov','r19, r25'),('mov','r24, r19')])
    assert op(0x2844c)==op(0x28450)==('ldi','r19, 0x0f')
    assert op(0x2844a)==('ret','')
    for pc,name,dest in ((0x283f6,'breq',0x28450),(0x28406,'rjmp',0x2844c),
                         (0x28410,'brcc',0x2844c),(0x2843c,'brcc',0x28440),
                         (0x2844e,'rjmp',0x28416),(0x28452,'rjmp',0x28440),
                         (0x31012,'rjmp',0x30f90),(0x31076,'breq',0x31090),
                         (0x3108e,'rjmp',0x30f96),(0x3109c,'rjmp',0x30f96)):
        assert op(pc)[0]==name and irq['target'](ins[pc][2])==dest
    # The clamped age+phase argument in r18..21 affects the level.
    # The final subtraction still uses the original signed r8..11.
    for p in ins:
        if 0x31024<=p<0x3107c or 0x283e6<=p<0x28454:
            assert op(p)[1].split(',')[0] not in {'r8','r9','r10','r11'}
    line(0x31064,0x31076,[('ldi','r18, 0xb9'),('ldi','r19, 0x0b'),
         ('mul','r24, r18'),('movw','r22, r0'),('mul','r24, r19'),
         ('add','r23, r0'),('eor','r1, r1'),('subi','r22, 0x8e'),('sbci','r23, 0xe8')])
    line(0x31078,0x31084,[('ldi','r25, 0x00'),('ldi','r24, 0x00'),
         *(('sbc' if i else 'sub',f'r{i+22}, r{i+8}') for i in range(4))])


def paths(g,start,ins,irq):
    """Shortest CLI to final sample. Keep zero correction in the first run."""
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    rules = slots.axes.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    node = partial(compare.dms.retire.node,h)
    begin,sample,future = map(node,(0xec26,0xe83c,0x3108e))
    # Dispatch reaches the same timer tail. Only the wait has nominal 3000.
    idle = nx.restricted_view(h,[u for u in h if u[0]==0xebf0],[])
    span = nx.descendants(idle,begin)&nx.ancestors(idle,sample)|{begin,sample}
    assert span-irq['admission_blocked_states'](g,ins)=={begin}
    m = nx.DiGraph(idle.subgraph(span))
    assert nx.is_directed_acyclic_graph(m)
    assert not nx.has_path(nx.restricted_view(m,[node(0xecda)],[]),begin,sample)
    for u,v in m.edges:
        m[u][v]['ticks'] = cost(u,v)
    def low(a,b):
        return nx.shortest_path_length(m,a,b,weight='ticks')
    assert low(begin,sample)==WAIT_MIN
    assert low(begin,future)+low(future,sample)==FUTURE_MIN


def linked(g,start,ins,irq,*_,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    anchors(ins,irq)
    uart.reject_changes(partial(anchors,irq=irq),ins,{
        0x311e8:'0x11, 2',0x31014:'r8, 0x0209',0x28414:'r19, 0x1f',
        0x28436:'r25, 0x11',0x28450:'r19, 0x10',0x31064:'r18, 0xb8',
        0x31074:'r23, 0xe9',0x3107c:'r22, r12'})
    paths(g,start,ins,irq)
    table = slots.bounds(g,start,ins,irq,unrestricted=True)
    dms_tail.bounds(g,start,ins,irq,table)
    tail,_ = compare.audit(g,start,ins,irq,table)
    assert tail['positive']==tail['zero']==113
    def observe(ins,irq,price,pos,homed):
        # The other exits in wait.bounds have unconditional caps 409,522,592.
        assert [price(gates|{0x31090:-1}) for gates in (pos,homed)]==[617,618]
    assert wait.bounds(g,start,ins,irq,table,archive,observe=observe)=={
        0xec24:{1:626},0xec26:{0:625}}
    periods = cadence()
    age = periods[0]-NOMINAL
    assert age==3002 and stamp.account(0,NOMINAL,False)<=age
    assert first(retry(age,0,0))==NOMINAL and first(retry(age+1,0,0))==NOMINAL-1
    for row in limits().values():
        # 0xec26 has no further opening before RETI. Even the whole
        # original suffix fits strictly before the smallest allowed due.
        t,c = row['earliest'],row['tx']
        assert c+84+625+SKEW<c+t+SKEW==NOMINAL
        assert age_limit(c,t)==age
        assert row['deadlineSample']<NOMINAL-128
    return dict(minTicks=periods[0],maxTicks=periods[-1],age=age,old=625,
                withoutFallback=618,limits=limits(),conditional=True,releaseProof=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('wait_deadline.py SOURCE 2995.zip')
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    def inspect(*args):
        print('WAIT_DEADLINE',linked(*args,archive=archive),flush=True)
    solo_tx_phase.run(root,archive,follow=inspect)
