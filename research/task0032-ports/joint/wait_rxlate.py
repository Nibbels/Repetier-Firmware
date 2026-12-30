"""X44 #2995. B26912 and arbitrary RX phases after the first five V2 credits."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnext as n, wait_rxpublish as pub

v,w,h,poll = n.v,n.w,n.h,pub.poll
NUMBER,END = 26912,109839
FLAG = v.BP+(NUMBER-v.B-1)*poll.GRID
OFLAG = FLAG-64
PRICE = 495


def price(g,start,ins,cost,target):
    """Reuse the verified B25472 cuts except its special PWM count 254."""
    from pwm_sample_state import edge_cycles
    normal,quiet = poll.paths(g,start,ins,cost,target)
    assert (normal,quiet)==(poll.NORMAL,poll.QUIET)
    assert (2*(NUMBER-1)%256,NUMBER%32,(NUMBER//32-1)%3)==(62,0,0)
    assert NUMBER%391 not in (0,196) and NUMBER%39 and NUMBER%125 not in (0,62)
    keys = [0xe158,0xe166,0xe170,0xe17e,0xe18c,0xe19a,0xe1b8,0xe1c4,0xe1d0,0xe1dc]
    hush = {0xdf9c,0xe1a8,0xe1f2,0xe22e,0xe150,*(p+4 for p in keys)}
    base = h.q.STOP|h.q.SYNC|{0xde68,0xdefc,0xe020}
    order = list(nx.topological_sort(g))
    assert len(order)==17013
    def longest(exclude):
        assert exclude<={u[0] for u in g}
        best,returns = {start:8},[]
        for u in order:
            if u not in best or u[0] in exclude:
                continue
            if not g[u]:
                assert ins[u[0]][1]=='reti'
                returns.append(best[u]+cost('reti'))
            for z in g[u]:
                best[z] = max(best.get(z,0),best[u]+edge_cycles(ins,cost,target,u,z))
        return max(returns)
    cuts = pub.cuts(25472,1)|{0xe10a,0xe122}
    assert cuts=={0xdf26,0xe14a,0xe040,0xe000,0xe2da,0xe010,0xe10a,0xe122}
    rows = [longest(base|hush|e) for e in (pub.cuts(25472,0),pub.cuts(25472,1),cuts)]
    assert rows==[517,501,PRICE],rows
    return rows


def publication(root,archive):
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    results = []
    def visit(g,start,ins,cost,target):
        pub.anchors(ins)
        pub.flow(code,ins,cost)
        results.append(price(g,start,ins,cost,target))
        return []
    img = h.q.steady.Image(archive)
    with img.z, redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()),patch.object(h.q,'prices',visit):
        h.q.linked(root,img)
    row, = results
    return row


def timer(root,archive,sources):
    """Count even uncertain admissions before a full RETI."""
    actual,entries = w.curves,[]
    def measured(g,op,cost):
        row = actual(g,op,cost)
        enabled,slots = {},{}
        for u in nx.topological_sort(g):
            available = any(enabled[p] and op(p[0])[0]!='sei' for p in g.pred[u])
            slots[u] = int(available)+max((slots[p] for p in g.pred[u]),default=0)
            name = op(u[0])[0]
            enabled[u] = name=='sei' or (name!='cli' and any(enabled[p] for p in g.pred[u]))
        assert {u[0] for u in g if op(u[0])[0]=='out' and op(u[0])[1].startswith('0x3f,')}=={0xe69c,0x8b68,0x30cbe}
        # Two more OUTs restore SREG values read with I already clear.
        for load,store,reg in ((0x8b54,0x8b68,'r18'),(0x30cb0,0x30cbe,'r17')):
            assert op(load)==('in',reg+', 0x3f') and op(store)==('out','0x3f, '+reg)
            for u in g:
                if u[0]!=store:
                    continue
                start = load,u[1]
                before = nx.ancestors(g,u)
                assert start in before and not enabled[start]
                assert u not in nx.descendants(nx.restricted_view(g,[start],[]),w.START)
                region = nx.descendants(g,start)&before
                assert not any(reg in op(t[0])[1] or (op(t[0])[0]=='movw' and op(t[0])[1].startswith('r16,'))
                               for t in region)
        assert [op(p) for p in (0xe5be,0xe5c0,0xe69a,0xe69c)]==[
            ('in','r0, 0x3f'),('push','r0'),('pop','r0'),('out','0x3f, r0')]
        assert [op(p) for p in (0xe78a,0xe78c,0xe78e,0xe792)]==[
            ('ldi','r24, 0x48'),('ldi','r25, 0xee'),('sts','0x0089, r25'),('sts','0x0088, r24')]
        entries.append(slots[w.END])
        return row
    with patch.object(w,'curves',measured):
        paths,_ = n.linked(root,archive,sources)
    assert entries==[10,10,36,17],entries
    return paths,max(entries)


def horizon(paths,slots):
    # Until a first deviation. At most one B or O of the respective
    # grid is still due at a time, independently of any incoming bytes.
    b = v.RX+n.latency(paths,0)+PRICE
    o = v.RX+n.latency(paths,1)+PRICE+80
    assert b<poll.WRITE and poll.GRID-b>poll.WARM and o<poll.WRAP-64
    assert max(b,o)+1919<poll.GRID-64
    cap = 6144
    bs = 2+cap//poll.GRID
    own = max(row['full'] for row in paths.values())
    wall = own+slots*v.RX+bs*(PRICE-v.RX)
    assert wall<cap
    # An old Timer1 may span the triggering flag. Every other service
    # is shorter. From its return the foreground admits the highest IRQ.
    lag = wall+n.null.CURVE[0]+6
    assert lag+wall+128<32768
    earliest = n.FIRST_MOVE-lag+w.batch.WARM+1
    assert earliest>END and 32769-lag>wall+1919
    return dict(b=b,o=o,wall=wall,lag=lag,firstWaitPaidEarliest=earliest)


def samples(archive):
    img = w.batch.a.tx.w.cold_boot.linked.Image(archive,w.batch.a.tx.w.image.BOARD)
    # Remaining includes the last count. Even the last funded
    # continuation programs a period of at least 32769.
    steps = []
    rem = w.batch.WARM+1
    while rem:
        top = 32768 if rem-1>=65280 else rem-1
        for phase in (0,10646,32640):
            for pending in (False,True):
                cpu = w.batch.Piece(img)
                cpu.put(0x84,phase,2)
                cpu.put(0x36,2*pending)
                cpu.put(0x46a,0,4)
                cpu.put(0x46e,0,4)
                cpu.word(12,rem if steps else rem-1,4)
                cpu.part(0xe7f8 if steps else 0xe802,0xe61c)
                assert cpu.get(0x88,2)==top and cpu.get(0x6f)&2
                assert cpu.get(w.batch.WAIT,4)==w.batch.remaining(rem,top,pending)
        steps.append([rem,top])
        rem = w.batch.remaining(rem,top,False)
    assert steps==[[100001,32768],[67232,32768],[34463,34462]]
    return steps


def response(paths,price=PRICE):
    """Only a live resume or a fresh Timer1 can affect the first RX at B26912."""
    if type(price) is not int or price<=0:
        raise ValueError('Positive B price required')
    fees = [n.latency(paths,m) for m in range(5)]
    # Before admission of B, at most the overflow can interfere.
    cutoff = FLAG-(h.TX+fees[1]+80)
    old = paths['resume']
    fg = n.null.CURVE
    initial = max(fg[j]+row['fresh'][2-j] for j in range(3) for row in paths.values())
    tail = max(old['old'][2],max(old['ret'][i]+fg[2-i] for i in range(3)))
    extra = h.TX+price+80+v.READ
    by = [max(initial,tail)+extra,fees[3]+extra+v.RX,fees[4]+extra+2*v.RX]
    return dict(cutoff=cutoff,withoutOld=initial+extra,withoutFresh=tail+extra,
                byRun=by,unrestrictedFirst=fees[2]+extra)


def run(root,archive,sources,traces,extra):
    if not __debug__:
        raise ValueError('Assertions required')
    with patch.object(v,'END',END):
        cuts = [v.seed(h.host.actual.load(traces/f'pause-{ms}.json',pin),
                       h.host.actual.load(extra/f't5-{ms}.json',v.tick.lease.PINS[ms]))
                for ms,(pin,_) in h.host.actual.PINS.items()]
    assert len(cuts)==4 and all(c==cuts[0] for c in cuts)
    assert (FLAG,OFLAG)==(99034,98970) and cuts[0]['lastPublication']==NUMBER-32
    assert w.batch.retirements(END-n.FIRST_MOVE)==3<w.batch.slots.WARM
    assert v.BP-v.OP==64 and poll.WRAP==4*poll.GRID
    count = 0
    for i,f in enumerate(range(v.BP,END+1,poll.GRID),v.B+1):
        assert (i%32==0)==(i==NUMBER) and i%128!=1 and i%125 not in (0,62)
        if (f-v.BP)%poll.WRAP==0:
            assert not (2*i)&4
        count += 1
    assert count==27
    assert all((i-1)*3%125<122 for i,_ in enumerate(range(v.OP,END+1,poll.WRAP),v.O+1))
    paths,slots = timer(root,archive,sources)
    limits = horizon(paths,slots)
    answer = response(paths)
    assert answer['byRun'][0]<=1279 and max(answer['byRun'][1:])<1920
    assert response(paths,PRICE+2)['byRun'][2]==1920
    return dict(build=2995,b=NUMBER,flag=FLAG,overflow=OFLAG,through=END,seed=cuts[0],
                prices=publication(root,archive),slots=slots,limits=limits,steps=samples(archive),
                **answer,conditional=True,retirementProved=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXLATE',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
