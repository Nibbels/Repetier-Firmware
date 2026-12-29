"""X44 #2995, priority and the signed Z deadline after an old WAIT.

Use on the verified joint cases with the regular CTC and ownership premises.
Rebuild the linked checks with check() or use linked() on the same graph.
"""
from functools import partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_phase
import solo_tx_slots
from joint import timer, timer_phase, timer_retire

WAIT = {0xec24,0xec26}
# These are foreground addresses, not TX return sites. Keep the more
# conservative estimates where we have not checked an earlier opening.
EARLIER = frozenset((
    0x90ee,0x90f0,0x92a8,0x92aa,0xa70c,0xa70e,0xa710,0xa958,0xa95a,
    0xb8fe,0xb900,0xdc9a,0xdc9c,0xe40a,0xe40c,0xe432,0xe434,0xe436,
    0xe438,0xef22,0xef24,0xef26,0xf086,0xf08a,0xf08c,0x11684,0x11688,
    0x1168a,0x15684,0x15686,0x1f412,0x1f414,0x22b14,0x22b16,0x246d0,
    0x24710,0x24712,0x24786,0x24788,0x247b8,0x247ba,0x2779e,0x277a0,
    0x2780e,0x27810,0x27812,0x29b14,0x29b16,0x2b4f4,0x2b4f6,0x2b4f8,
    0x32624,0x32626,0x32fe0,0x32fe2,0x33072,0x33266,0x376d8,0x376da,0x37caa))


def earlier(code,ins,irq):
    # The instruction before p is itself an opening. A CALL into p is
    # allowed. A return to p is not, since the instruction before RET
    # could defer interrupts. A return to q is safe: RET has no delay.
    _,_,rev,_ = timer.timer_wait.entry.fg.graph(code)
    simple = set('cpse breq eor and cpi lds cp brcc jmp sbiw sbrs push call sbrc '
                 'mov brne ldd sts std brge movw or ldi pop rjmp in'.split())
    for p in EARLIER:
        assert rev[p]
        for q in rev[p]:
            assert ins[q][1] in simple and rev[q]
            if ins[q][1]=='call':
                assert irq['target'](ins[q][2])==p
            assert all(ins[r][1] in simple for r in rev[q])
    assert timer_phase.H+4+5+10+390 < 61000


def arithmetic(ins,irq):
    op = partial(timer_phase.uart.dms.axes.op,ins)
    # At 3108e, the zero-extended first TCNT1 in r12..15 is strictly
    # smaller than a signed 32-bit difference of (uint16 period) - base.
    assert [op(0x31014+4*i) for i in range(4)]==[
        ('lds',f'r{8+i}, 0x{0x208+i:04x}') for i in range(4)]
    assert [op(p) for p in (0x31008,0x3100c,0x31024,0x31026,0x31078,0x3107a)]==[
        ('lds','r12, 0x0084'),('lds','r13, 0x0085'),('mov','r15, r1'),
        ('mov','r14, r1'),('ldi','r25, 0x00'),('ldi','r24, 0x00')]
    assert [op(0x3107c+2*i) for i in range(4)]==[
        ('sbc' if i else 'sub',f'r{22+i}, r{8+i}') for i in range(4)]
    assert [op(0x31084+2*i) for i in range(4)]==[
        ('cpc' if i else 'cp',f'r{12+i}, r{22+i}') for i in range(4)]
    assert ins[0x3108c][1]=='brge' and irq['target'](ins[0x3108c][2])==0x31090
    assert ins[0x3108e][1]=='rjmp' and irq['target'](ins[0x3108e][2])==0x30f96
    # base = period - difference, also as a signed representative modulo
    # 2**32. Even the largest increment at e6c2 cannot saturate at e6d8.
    assert -(1<<31) < -0x7fffffff <= 65535-1 < 65535-1+65536 < 1<<24


class Audit(timer_phase.Audit):
    def __call__(self,ins,irq,price,pos,homed):
        super().__call__(ins,irq,price,pos,homed)
        clear = {0xe858:0xe85a,0xe862:0xe864,0x31090:-1}
        for limit,extra in ((625,{}),(618,{0xec8a:0xec8c,0x2842e:0x28440})):
            for choice,shift,short in ((pos,8,488),(homed,7,494)):
                gates = clear | extra | choice
                assert price(gates)==limit-shift
                assert price(gates | {0x3108e:-1})==short
            # Other dispatch <=522, cold <=409, electrical negative <=592,
            # disabled correction <=603. Keep full new cost for them.
            assert max(522,409,592,603)<=limit-10


def linked(g,start,ins,irq,*args,archive):
    if not __debug__:
        raise RuntimeError('Assertions required')
    audit = Audit(archive)
    slots = solo_tx_slots.bounds(g,start,ins,irq)
    audit.graph(g,start,ins,irq,slots)
    timer_phase.uart.wait.bounds(g,start,ins,irq,slots,archive,observe=audit)
    assert audit.ready
    build = timer.builds.inspect(archive)
    earlier(build.flash[:build.text_size],ins,irq)
    arithmetic(ins,irq)
    timer_phase.uart.reject_changes(partial(arithmetic,irq=irq),ins,{
        0x31008:'r12, 0x0085',0x31014:'r8, 0x0207',0x31024:'r15, r2',
        0x31078:'r25, 0x01',0x31082:'r25, r10',0x3108a:'r15, r24'})
    print('ZPATH',len(EARLIER),'releaseProof=False',flush=True)


def adjust(case,key,times,when):
    pc,p = key
    j = int(pc==0xec24)
    i,t = when
    if pc not in WAIT or p not in EARLIER:
        return times,when
    old = case[10][pc]
    if old not in ({j:625+j},{j:618+j}):
        return times,when
    assert i>=j and (not j or times[0]==1)
    assert not case[3][key] & ~timer.frontier.chain.COMMON
    if i>=j+2:
        # Two lower-priority selections after RETI exclude TOP=last+128.
        # Do not discount any prefix before both selections have happened.
        # From the new entry the earlier one-clock credit is replaced by
        # seven old and three new clocks. i==7 has no following entry.
        assert not t if i==7 else times[i]-t in (169,201)
        times = times[:j+2] + tuple(x-(7 if k<i else 9)
                    for k,x in enumerate(times[j+2:],j+2))
        when = i,t-7 if i<7 else 0
    elif times[i]-t in (169,201):
        # No previous foreground service, or only A/RX. Keep the old
        # selection time. Exclude a second comparison as in timer_phase.
        top = old[j]-j-2-113-2+128
        if i==j:
            peers = 0
        else:
            if case[1]+times[j]+j*231>=1532:
                return times,when
            peers = 231
        if t-old[j]+peers+204-13 < top:
            times = times[:i]+tuple(x-2 for x in times[i:])
    return times,when


class Proof(timer_retire.Proof):
    def timelines(self,case,key,split):
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            assert a==231 and o==85
            times,when = adjust(case,key,times,when)
            yield prices,times,when,slots,a,o


def check(root,observer,archive,directory):
    if not __debug__:
        raise RuntimeError('Assertions required')
    root,observer,archive,directory = (Path(s).resolve() for s in (root,observer,archive,directory))
    binding = timer_phase.cache.inputs(root,observer,archive)
    path = directory/(timer_phase.cache.builds.fingerprint(binding)+'.rx')
    timer_phase.cache.load(path)
    clock = timer.prepare(archive,root,observer)
    solo_tx_phase.run(root,archive,follow=partial(linked,archive=archive))
    assert binding==timer_phase.cache.inputs(root,observer,archive)
    return Proof(clock.caps)


if __name__=='__main__':
    if len(sys.argv)!=5 or not __debug__:
        raise SystemExit('zpath.py SOURCE OBSERVER 2995.zip CACHE')
    check(*sys.argv[1:])
