"""Linked counterchecks, same arguments as solo_tx_balance."""
from functools import partial
from pathlib import Path
import sys

import solo_tx_balance as timer
import solo_tx_balance_cut as cut


def spacing(ins,tools):
    # sample_lower() in solo_tx_phase has already checked 101 body
    # cycles, read through flag clear <64 cycles, and prescale 64.
    op = partial(timer.service.revoke.drain.idle.operation,ins)
    assert op(0xd962)==('movw','r20, r24') and op(0xd964)==('movw','r22, r26')
    assert tools['target'](ins[0xd96e][2])==0xd978
    assert [op(p) for p in (0xd970,0xd972,0xd974,0xd976)]==[
        ('ldi','r20, 0xfe'),('ldi','r21, 0x00'),('ldi','r22, 0x00'),('ldi','r23, 0x00')]
    assert [op(0xd978+2*i) for i in range(4)]==[
        ('sbc' if i else 'sub',f'r{24+i}, r{20+i}') for i in range(4)]
    assert [op(0xd980+4*i) for i in range(4)]==[
        ('sts',f'0x{0xa3e+i:04x}, r{24+i}') for i in range(4)]
    assert [op(p) for p in range(0xd990,0xd99c,2)]==[
        ('in','r24, 0x26'),('subi','r24, 0xff'),('add','r24, r20'),
        ('out','0x27, r24'),('ldi','r24, 0x02'),('out','0x15, r24')]
    # Counter at the sample and phase until the next timer tick.
    # Preserve the event semantics of the normal-mode Timer0 proof.
    for n in range(1,255):
        distances = {(((c+1+n)&255)-c) & 255 for c in range(256)}
        assert distances == {n+1}
        elapsed = min(101+(1+n)*64+edge for edge in range(1,65))
        assert (elapsed>=2470)==(n>=36)
        if n in (1,35,36,254):
            print('BALANCE_WAIT',n,elapsed,'from TX',elapsed+61,flush=True)


def check(archive,g,start,ins,tools,*extra):
    timer.timer(archive,g,start,ins,tools)
    spacing(ins,tools)
    assert cut.cap(ins,tools)==(188,164)
    # Mutations after image binding. Each instruction keeps its width.
    for p, arg in ((0xd8fe,'r24, 0x00'),(0xd900,'0x080a, r24'),(0xd934,'r18, r0')):
        w,op,old=ins[p]
        assert old!=arg
        try:
            cut.cap(ins | {p:(w,op,arg)},tools)
        except AssertionError:
            continue
        raise AssertionError(('accepted changed expiry',hex(p)))
    stores = timer.targets(archive)
    # A hypothetical E write right after the CLI would invalidate the
    # distance, even when the resumed CLI itself cannot select an IRQ.
    assert 0xec28 not in stores
    try:
        timer.distances(g,start,ins,tools,stores|{0xec28})
    except AssertionError:
        pass
    else:
        raise AssertionError('accepted early writer')
    print('BALANCE_CONTROLS',4,'releaseProof=False',flush=True)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    root, archive = (Path(s).resolve() for s in sys.argv[1:])
    timer.phase.run(root,archive,follow=partial(check,archive))
