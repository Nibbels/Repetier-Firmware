"""X44 #2995, two occupied openings before THIRD and no earlier A.

Use with step_peers, step_third, step_terminal, the regular compare
conditions of step_clock and an autonomous Timer0 through the RX gap.
"""
from functools import partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_peers as peers, step_third as third

s,f,g = peers.s,peers.f,peers.g
SITES = (0xe438,0xf08c,0x2b4f8)
PRE = 312
WITH_B = 929
CLOCK = 1233


def linked(ins,irq,archive):
    """Three openings before each CLI, including two before the IN."""
    timer = peers.capacity.s.pwmprice.timer
    build = timer.builds.inspect(archive)
    assert build.info['archiveSha256']==timer.m.ARCHIVE and build.parts['elf']==timer.m.ELF
    _,_,rev,_ = timer.timer_wait.entry.fg.graph(build.flash[:build.text_size])
    op = partial(peers.late.op,ins)
    results = {}
    for p in SITES:
        assert op(p)==('cli','') and rev[p]=={p-2} and op(p-2)[0]=='in'
        paths = peers.step_terminal.prior(rev,ins,p)
        for q,a,b in paths:
            u,v,w = (int(t,16) for t in (q,a,b))
            assert rev[w] and all(ins[t][1] in ('ldi','sbrs','rjmp','eor') for t in rev[w])
            cost = lambda x,y: peers.late.cycles(ins,irq,(x,),(y,))
            assert cost(u,p)==1 and cost(w,v)+cost(v,u)<=4
        results[hex(p)] = paths
    # Extra opportunity at e7ba if the COMPA mask and flag are visible.
    assert [op(p) for p in (0xe7a8,0xe7aa,0xe7ae,0xe7b2,0xe7b6,0xe7b8,0xe7ba)]==[
        ('cli',''),('lds','r0, 0x006e'),('sbrs','r0, 1'),('sbis','0x15, 1'),
        ('sei',''),('nop',''),('cli','')]
    assert ins[0xe7b0][:2]==ins[0xe7b4][:2]==(2,'rjmp')
    return dict(predecessors=results,**limits(),releaseProof=False)


def limits():
    assert (s.A,s.O,s.R,s.B)==(231,85,82,(728,837,797,797))
    assert peers.clocks(1,4)['pwmSpan']<4096 and third.limits()['withA']>84+175
    # No T1 just before IN under the regular positive spacing rule.
    # B immediately before IN leaves only O and R in the current T1.
    # In that case the last B is the one paired with O, hence row zero.
    assert 1<13 and 64<67<=s.O
    short = 1+196+4+max(s.O,s.R,84,111)
    other = 1+196+4+s.B[0]
    assert (short,other)==(PRE,WITH_B)
    both = max(s.B[0]+s.O,max(s.B)+s.R)
    assert max(short+2+both,other+2+s.O+s.R)==CLOCK
    assert CLOCK+84+177+s.A+s.R+52+4+512<3000
    return dict(beforeB=short,afterB=other,atTx=CLOCK)


def intervals(age):
    """Next B, when the two earlier jobs at the NOPs included a B."""
    limits()
    assert 0<=age<=s.BO_AGE and s.tx.pwm.order.B_MIN==232
    for q,b in enumerate(s.B):
        other = max(s.R,s.O if q==0 else 0)
        yield q,4096-min(age,PRE)-2-b-other,4096-232-1


def histories(rx,age,*,top=None):
    """The optional TOP is an inclusive lower bound in the predecessor."""
    assert 0<=age<=s.BO_AGE and 0<=rx<=s.LONG_RX and (rx<=s.RX_AGE or age<=s.SHORT_BO)
    assert top is None or 0<=top<65536
    grid = f.cost.geometry()
    result = 0
    def add(q,lo,hi):
        if lo>hi:
            return 0
        return grid[(q+1)%4] & s.phase.visible(2,hi) & ~s.phase.visible(2,lo-1)
    if top is None or top<=PRE:
        for q,lo,hi in intervals(age):
            result |= add(q,lo,hi)
    # O + R at the NOPs. B already finished before the first NOP.
    # Even if the flag had been visible for an arbitrary period, the
    # earliest possible B-to-TX span includes an instruction and T1 entry.
    if top is None or top<=WITH_B:
        if rx+2+s.O+s.R+84>=s.BYTE:
            result |= add(0,4096+64-age-2-s.O-s.R,4096-232-1-118-2-2*66)
    return result & g.possible(s.THIRD,age)


def unresolved(rx,age,*,z_age=None,top=None):
    """Retain non-flagged Z retries unless an independent age proof exists."""
    if z_age is None or z_age<0:
        top = None
    return histories(rx,age,top=top)


def at_step(tx):
    """Earliest A already admitted at e7ba, or RX itself at STEP."""
    assert 61<=tx<=84
    # The flag is sampled no earlier than CLI, LDS, SBRS with skip.
    # Keep four clocks of uncertainty, even at the shortest TX.
    low = 61+1+2+2-4
    assert tx+177+s.A+s.R<s.BYTE and tx+175+s.R<s.BYTE
    return low,tx+175


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    for args in peers.wire.AGES:
        print(args,[histories(*args,top=t).bit_count() for t in (None,313,930)],
              at_step(84),'releaseProof=False')
