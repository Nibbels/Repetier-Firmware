"""X44 #2995, signed E service at bounded line density. CHECKOUT CI2995_ZIP."""
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx

import solo_booking as book
import solo_e_reserve as reserve
from solo_tx_foreground import axes

H, LAST = 1024, 970
UNIT = book.UNIT


def minimum(g,start,ins,choices):
    # Lower prices, no entry and no RETI. A merged branch to the next
    # instruction always gets one clock even if taken is possible.
    def lower(u,v,_):
        p,q = u[0],v[0]
        width,op,_ = ins[p]
        if op in ('push','pop','ld','ldd','lds','st','std','sts',
                  'rjmp','sbi','cbi','adiw','sbiw','mul'):
            return 2
        if op in ('call','ret'):
            return 4
        if op == 'jmp':
            return 3
        if op.startswith('br') and q != p+width:
            return 2
        if op in ('cpse','sbrc','sbrs','sbic','sbis'):
            assert width == 2 and q in (p+2,p+2+ins[p+2][0])
            return (q-p)//2
        return 1

    view = nx.subgraph_view(g,filter_edge=lambda u,v: choices.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    rise = {u for u in h if u[0] == 0x2d65e}
    ends = {u for u in h if ins[u[0]][1] == 'reti'}
    assert len(rise) == 3 and all(not (nx.descendants(h,u) & rise) for u in rise)
    pre = nx.single_source_dijkstra_path_length(h,start,weight=lower)
    tail = nx.multi_source_dijkstra_path_length(h.reverse(copy=False),ends,
                                                 weight=lambda a,b,d:lower(b,a,d))
    pair = min(pre[u] for u in rise),min(tail[u] for u in rise)
    print('E_DENSITY_SLOT',len(choices),len(h),pair)
    return sum(pair)


def linked(g,start,ins,irq,*args):
    reserve.linked(g,start,ins,irq,*args)
    assert axes.op(ins,0x2d65e) == ('sbi','0x11, 0')
    motion = axes.queue.PRIMARY | {0x2d35e:0x2d360, 0x2d802:0x2d804,
                                  0x2dbfa:0x2dbfe, 0x2dc8e:0x2dc92}
    # Advance enabled, no inhibit or fault, no queued overtravel.
    admission = {0x2dc96:0x2dc9a,0x2dc9e:0x2dca0,0x2d332:0x2d336,
                 0x2d33a:0x2d33e,0x2d342:0x2d346,0x2d34a:0x2d34e,
                 0x3151e:0x31520,0x3152a:0x3152c,0x31544:0x31546}
    # No nominal debt fence with Advance. Publish lead in the interior.
    # No stop, direct owner or pause if the completed rate is zero.
    continued = {0x2dc10:0x2dc14,0x312b8:0x312ba,0x312be:0x312c2,
                 0x312ce:0x312d2,0x312d6:0x312da,0x312de:0x312e2,
                 0x2d9b6:0x2d9ba,0x2d98a:0x2d98e}
    guards = motion | admission | continued
    for p,q in (guards | {0x2d99e:0x2d9a2}).items():
        assert any(v[0] == q for u in g if u[0] == p for v in g[u])
    assert [axes.op(ins,p) for p in (0x2d98a,0x2d99e,0x2d9b6,0x2dc10)] == [
        ('brne','.+2'),('brlt','.+2'),('cpse','r24, r1'),('cpse','r24, r1')]
    assert [irq['target'](ins[p][2]) for p in (0x2d346,0x2d9a6,0x2d9b2,0x2dc0c)] == [
        0x31514,0x312a8,0x30e54,0x30efa]
    assert minimum(g,start,ins,guards) == LAST
    assert minimum(g,start,ins,guards|{0x2d99e:0x2d9a2}) == H


def geometry():
    for name,rows,total in reserve.profiles():
        ratios = []
        for n,d,gain in rows:
            if d:
                assert n >= 7*d and gain <= 152
                cuts = [j*n//d for j in range(d+1)]
                ratios.extend(v-u for u,v in zip(cuts,cuts[1:]))
        print('E_DENSITY_INPUT',name,total,'min',min(ratios))
    f = reserve.blocks.f
    x = lambda mm: int(f(f(mm)*f(152.38))+.5)
    n = x(89.4)-x(9.4)
    d = int(f(f(3.2)*280)+.5)
    assert (x(9.4),n,d) == (1432,12191,896)
    # Check every subinterval of the 80 mm reference, including its
    # last, cheaper slot. Nominal period and feed never enter this test.
    cuts = [j*n//d for j in range(d+1)]
    for j in range(d+1):
        for i in range(j):
            assert cuts[j]-cuts[i] >= (j-i)*n//d
    return n,d


def ceil(a,b):
    return -(-a//b)


def certify(n,d,ratio,B,F,D):
    # Every active line has at least n/d primary slots per base.
    # A full inter-booking group can contain at most one final slot.
    # Across several lines, only the last prefix can lose a fraction.
    def elapsed(k):
        return max(0,H*((k-1)*n//d)-(H-LAST)*(k-1)-H)

    def bookings(k):
        return k + ceil(k*ratio,UNIT)

    # T = H*n/d - (H-LAST), excess = T-B*(1+ratio/UNIT).
    # If t >= T*(k-1)-2H, the signed balance excursion is
    # <= 2 + (T + 2H + F - k*excess)/B. This bound decreases.
    T = H*n - (H-LAST)*d
    excess = T*UNIT - d*B*(UNIT+ratio)
    assert excess > 0 and 0 <= ratio <= UNIT
    U = 1
    for k in range(1,100000):
        U = max(U,1+bookings(k)-max(0,ceil(elapsed(k)-F,B)))
        if k*excess >= UNIT*(T+d*(2*H+F+(2-U)*B)):
            break
    else:
        raise AssertionError('nonconvergent bound')
    print('E_DENSITY',n,d,ratio,'T_floor',T//d,'U',U,'cut',k)
    for L in (16383,151,34):
        W = L+U
        assert U <= 16382 and W <= 32765 and W+2 < 32768
        # A continuous |p| >= 2 epoch has the same upper bound plus L.
        kmax = (UNIT*(T+d*(2*H+F+L*B)))//excess
        epoch = F + (L+bookings(kmax)-1)*B
        print('E_DENSITY_LAG',L,'absP',W,'netForced',L+2*U+1,
              'lag1',F+(W-2)*B,'drain',D+(W-1)*B,'epoch',epoch)
    return U


def run(root,archive):
    sys.path[:0] = [str(root/x) for x in ('research/task0044-lookahead','tools/task0032','tools/task0034')]
    reserve.limits()
    n,d = geometry()
    with ZipFile(archive) as z:
        _,t = book.timing(z)
    prices = t['block'],t['first'],t['drain']
    assert prices == (6666,19585,18530)
    assert 5*H+LAST < prices[0]*(1+book.AUTO/UNIT) < 6*H+LAST
    for a,b,r in ((7,1,0),(7,1,book.AUTO),(n,d,UNIT),(14,1,UNIT)):
        certify(a,b,r,*prices)
    reserve.phase.run(root,archive,follow=linked)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
