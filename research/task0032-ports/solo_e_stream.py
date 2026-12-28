"""X44 #2995, conditional sustained E service. CHECKOUT CI2995_ZIP."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import networkx as nx

import solo_adc_grid as grid
import solo_adc_idle as idle
import solo_adc_queue as queue
import solo_booking as book
import solo_e_reserve as reserve
from solo_tx_foreground import axes


def timing(archive):
    import advance_service
    with ZipFile(archive) as z:
        q, t = book.timing(z)
        fore = json.loads(z.read('a73-linked.json'))['boards'][book.BOARD]['foregroundMask']
        fore['continuousForegroundHeaterResponseCycles'] = t['foreground']
        report = advance_service.pending_admission_upper(q, fore)
    cases = report['byInterruptedContextUpperCycles'].copy()
    assert cases.pop('afterLowerThenReturn') == 3963
    c = report['charges']
    lower = c['oneNonTimer1CarryIn']
    assert (lower,c['oneForegroundBlackout'],c['twoResumedInstructions']) == (1567,1002,10)
    # AfterLowerThenReturn only. A is pending so no other lower
    # selection fits between the old carry and this RETI.
    pending = max(*cases.values(), lower + 676 + 1002 + 206 + 10)
    response = pending + 262 + 9
    B = 38*64 + response
    wake = 2*64 + response + 2*(42*64 + response) + 1
    F, D = 1378 + wake, 323 + wake
    print('E_STREAM_SERVICE',pending,response,B,F,D)
    assert (pending,response,B,F,D) == (3461,3732,6164,18079,17024)
    return B,F,D


def slot(g, start, ins, gates):
    # Lower costs only. Ignore IRQ entry, RETI, skip/branch surcharges
    # and all preemptions. Each productive invocation has one X rise.
    def cost(u, v, data):
        op = ins[u[0]][1]
        if op in ('push','pop','ld','ldd','lds','st','std','sts',
                  'rjmp','sbi','cbi','adiw','sbiw','mul'):
            return 2
        if op in ('call','ret'):
            return 4
        return 3 if op == 'jmp' else 1

    v = nx.subgraph_view(g, filter_edge=lambda u,w: gates.get(u[0],w[0]) == w[0])
    h = nx.DiGraph(v.subgraph(nx.descendants(v,start)|{start}))
    rise = {u for u in h if u[0] == 0x2d65e}
    ends = {u for u in h if ins[u[0]][1] == 'reti'}
    assert rise and ends and all(not (nx.descendants(h,u) & rise) for u in rise)
    pre = nx.single_source_dijkstra_path_length(h,start,weight=cost)
    post = nx.multi_source_dijkstra_path_length(h.reverse(copy=False),ends,
                                                weight=lambda a,b,d:cost(b,a,d))
    low = min(pre[u] for u in rise),min(post[u] for u in rise)
    print('E_STREAM_SLOT',len(gates),len(h),len(rise),low)
    return sum(low)


def envelope(prices, B, F, D):
    unit, ratio = book.UNIT, book.AUTO
    assert (unit,ratio) == (1 << 23,419431)
    prefixes = suffixes = inside = 0
    for name,rows,total in reserve.profiles():
        weights, positions = [], []
        for n,d,gain in rows:
            assert 0 <= d <= n and 0 <= gain <= book.GAIN == 152
            due = {j*n//d for j in range(d)}
            for i in range(n):
                if i in due:
                    positions.append(len(weights))
                weights.append(100*B*(unit+ratio)*(i in due) - 99*unit*prices[bool(d)])
        assert (len(weights),len(positions)) == total and sum(weights) < 0
        # Exact prefix, suffix and internal maxima, allowing an empty span.
        ps = [0]
        lo = high = 0
        for w in weights:
            ps.append(ps[-1]+w)
            lo = min(lo,ps[-1])
            high = max(high,ps[-1]-lo)
        # Independent check. Both ends of any strictly positive optimum
        # must be due slots because all other weights are negative.
        assert high == max(ps[r+1]-ps[l] for r in positions for l in positions if l <= r)
        inside = max(inside,high)
        prefixes = max(prefixes,max(ps))
        suffixes = max(suffixes,ps[-1]-lo)
        print('E_STREAM_PROFILE',name,total,'slack99',-ps[-1]//(100*unit))
    # Every complete intervening profile has negative weight. Both
    # boundary invocations may be partial. ECMP costs one carry per span.
    excess = max(inside,prefixes+suffixes)
    C = excess//unit + 99*2*max(prices) + 100*B
    U = 1+(C+99*F)//(100*B)
    for speed in (65535,31250,book.V_MAX):
        L = speed*book.GAIN//65536
        assert U+L+2 < reserve.CAP
        print('E_STREAM_BOUND',speed,'C',C,'q',-L,U,'p',-L,U+L,
              'lag1',F+(U+L-2)*B,'drain',D+(max(U,L)-1)*B)


def linked(archive,g,start,ins,irq,*args):
    reserve.linked(g,start,ins,irq,*args)
    assert grid.finish(g,ins,irq,grid.MOVING)[0] == (1127,676)
    assert idle.idle(g,ins,irq) == (662,676)
    queue.fresh(g,start,ins,irq['cost'],irq['target'])
    assert axes.op(ins,0x2d65e) == ('sbi','0x11, 0')
    assert [axes.op(ins,p) for p in (0x2d35e,0x2d802,0x2dbfa,0x2dc8e)] == [
        ('sbrs','r24, 5'),('sbrs','r24, 6'),('brne','.+2'),('sbrs','r18, 7')]
    xe = axes.queue.PRIMARY | {0x2d35e:0x2d360,0x2d802:0x2d804,
                               0x2dbfa:0x2dbfe,0x2dc8e:0x2dc92}
    prices = slot(g,start,ins,{}),slot(g,start,ins,xe)
    assert prices == (644,770)
    envelope(prices,*timing(archive))


def run(root,archive):
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    reserve.limits()
    reserve.phase.run(root, archive, follow=lambda *a:linked(archive,*a))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
