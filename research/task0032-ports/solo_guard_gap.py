"""One delayed byte at the remaining local four-probe queue origin.
Run as solo_guard_wake. Require its linked image and startup conditions.
"""
from pathlib import Path
import sys
import solo_guard_wake as wake

axes = wake.axes


def limit(seq,price,a,delay,quiet):
    # All paths without a second A already pass solo_guard_wake.
    # A pair requires a disabling service at index zero. RX has
    # already won or is waiting at every subsequent selection.
    assert seq[0] == 2 and len(seq) == 5
    worst = [0,0,0,0]
    for second in range(1,len(seq)):
        paid = price['T'] + a[True]
        reads = 0
        for k,x in enumerate(seq[1:],1):
            t = paid+x
            if t >= quiet:
                return
            worst[0] = max(worst[0],t)
            if k == second:
                paid += a[False]
                continue
            read = t + price['read']
            if read >= (reads+2)*640+delay:
                return
            worst[reads+1] = max(worst[reads+1],read)
            reads += 1
            paid += price['R']
            if x+paid < reads*640+delay:
                break
        else:
            return

    # Recheck by branching on every possible RX before A2, including
    # histories that already reach a gap before a second A is taken.
    def visit(i,n,total,again):
        assert i < len(seq)
        tick = total+seq[i]
        assert tick < quiet and tick+price['read'] < (n+2)*640+delay
        if again:
            visit(i+1,n,total+a[False],False)
        if tick+price['R'] >= (n+1)*640+delay:
            visit(i+1,n+1,total+price['R'],again)
    visit(1,0,price['T']+a[True],True)
    return tuple(worst)


def verify(g,entry,ins,irq,name,price):
    wake.verify(g,entry,ins,irq,name,price)
    h = axes.queue.queue(g,entry,ins,irq)
    mask = irq['admission_blocked_states'](g,ins)
    link = axes.arms(h,ins,irq)
    charges = axes.advance(ins,irq)
    rows = axes.profiles(h,ins,irq,mask,link,wake.LAST,wake.COLD | {0x1e0ac:0x1e0de})
    seq, = (seq for arm,seq in rows if arm)
    assert seq == (2,881,892,893,895)
    assert (price['T'],price['R'],price['read'],charges) == (84,82,33,{True:168,False:234})
    for quiet,delay,peak in ((1532,264,(1461,1411,1494,0)),(1546,132,(1545,1411,1494,1578))):
        assert limit(seq,price,charges,delay,quiet) == peak
        assert limit(seq,price,charges,delay-1,quiet) is None
        print('GUARD_GAP',quiet,delay,peak,'releaseProof=False',flush=True)
    assert limit(seq,price,charges,132,1545) is None


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    root,folder = (Path(x).resolve() for x in sys.argv[1:])
    wake.initial(folder)
    axes.queue.paths.run(root,folder,follow=verify)
