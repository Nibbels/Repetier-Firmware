"""X44 #2995, shared Timer0/Timer3 phase at the second sample-clock test.

Run linked after the ticket, WAIT, zpath and timer checks.  The shared
synchronous divider is the one in task0032/peripheral_fixture.py.
"""
from functools import cache, partial
from pathlib import Path
from hashlib import sha256
from types import SimpleNamespace
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_ticket as ticket
from joint import grant_clock, pwmprice, rx_tail, zpath

KEY = 0xec24,0x1f412
CLI = 0x1f414
TESTS = 0xde54,0xde66
TIMES = (1,627,1139,1140,1141,1159,1160)
WHEN = (2,938)
RATES = pwmprice.tighten(pwmprice.timer.B[1])


def shared(root):
    """Check the selected synchronous clock model, independent of ADC timing."""
    if not __debug__:
        raise RuntimeError('Assertions required')
    tools = Path(root).resolve()/'tools/task0032'
    hashes = {
        'avr_peripherals.py':'1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636',
        'peripheral_fixture.py':'8fa953c2453a279eaadce85c02bddbd0ad7378a5d2a25936986c27e0dbffd1e9',
        'nested_e_linked.py':'a8238a788ec6b3295cf3c2b76e37af61bf3ffe6198350e584488cae87ca521eb'}
    for name,digest in hashes.items():
        assert sha256((tools/name).read_bytes()).hexdigest()==digest
    fixture = tools/'peripheral_fixture.py'
    source = fixture.read_text()
    assert 'self.t0 = NormalTimer(8, 64, timer_phase % 64,' in source
    assert 'self.t3 = NormalTimer(16, 256, timer_phase, timer3_counter,' in source
    saved = sys.path[:]
    sys.path.insert(0,str(tools))
    try:
        model = runpy.run_path(str(fixture))
        path = Path(sys.modules['avr_peripherals'].__file__)
        assert sha256(path.read_bytes()).hexdigest()==hashes['avr_peripherals.py']
    finally:
        sys.path[:] = saved
    timer,device = model['NormalTimer'],model['WarmPeripherals']
    count = 0
    for phase in range(256):
        wrap = 256-phase
        for offset in (6,7):
            flag = wrap+64*offset
            ticks = (phase%64+flag)//64
            for vector in (22,23):
                # Isolate the fixture's clock, read, and selection methods.
                # Place the desired flag one edge after the last plateau.
                initial = ((65 if vector==22 else 0)-ticks)%256
                w = device.__new__(device)
                w.c = SimpleNamespace(mem={0x6e:5})
                w.t0 = timer(8,64,phase%64,initial,(0,64))
                w.t3 = timer(16,256,phase,65535,(0,0,0))
                w.t5 = timer(16,256,phase)
                w.adc = model['WarmAdc'](0)
                assert not w.read(0x38,wrap-1,wrap-1,'sbic',0xde54)&1
                assert w.read(0x38,wrap,wrap,'sbic',0xde66)&1
                assert w.read(0x38,wrap+1,wrap+1,'sbic',0xde72)&1
                # A pending TOV3 also remains visible to a later first
                # test. Changing the timer count does not acknowledge it.
                assert w.read(0x38,flag-1,flag-1,'sbic',0xde54)&1
                assert w.t3.pending[1]==wrap and w.select() is None
                w.advance(flag)
                assert w.select()==vector and w.t0.pending[model['VECTOR_BIT'][vector]]==flag
                count += 1
    assert count==1024
    return count


def section(ins,irq,gates):
    """Price CLI through the instruction after SREG restoration, by test times."""
    from pwm_sample_state import edge_cycles
    target = irq['target']
    cost = partial(edge_cycles,ins,irq['cost'],target)
    @cache
    def paths(pc,stack):
        if pc in (0x1f4a6,0x1f522):
            assert not stack
            return {(None,None):0}
        width,name,arg = ins[pc]
        assert name not in ('sei','icall','eicall','ijmp','eijmp','rcall','reti')
        assert name!='out' or pc in (0xd1fa,0x1f4a2,0x1f51e)
        q = pc+width
        if name=='call':
            assert pc in (0x1f46a,0xde56,0xde74)
            choices = [(target(arg),stack+(q,))]
        elif name=='ret':
            choices = [(stack[-1],stack[:-1])]
        elif name in ('jmp','rjmp'):
            choices = [(target(arg),stack)]
        else:
            choices = [(q,stack)]
            if name.startswith('br'):
                choices.append((target(arg),stack))
            elif name in irq['SKIP']:
                choices.append((q+ins[q][0],stack))
        result = {}
        for p,s in choices:
            if gates.get(pc,p)!=p:
                continue
            d = cost((pc,),(p,))
            for pair,t in paths(p,s).items():
                key = tuple(0 if pc==test else None if n is None else n+d
                            for test,n in zip(TESTS,pair,strict=True))
                result[key] = max(result.get(key,0),d+t)
        assert result
        return result
    return paths(CLI,())


def linked(ins,irq):
    if not __debug__:
        raise RuntimeError('Assertions required')
    op = partial(grant_clock.late.op,ins)
    assert [op(p) for p in (KEY[1],CLI,0x1f4a2,0x1f4a4,0x1f51e,0x1f520)]==[
        ('in','r10, 0x3f'),('cli',''),('out','0x3f, r10'),('movw','r18, r12'),
        ('out','0x3f, r10'),('mov','r15, r1')]
    assert all(op(pc)==('sbic','0x18, 0') for pc in (*TESTS,0xde72))
    assert op(0xde84)==('sbis','0x18, 0')
    assert [op(p) for p in (0xde5a,0xde5e,0xde62,0xde64)]==[
        ('lds','r24, 0x0094'),('lds','r25, 0x0095'),('std','y+1, r25'),('st','y, r24')]
    assert op(0xde68)[0]=='rjmp' and irq['target'](ins[0xde68][2])==0xde72
    assert [op(p) for p in (0xd1f8,0xd1fa)]==[('ldi','r24, 0x01'),('out','0x18, r24')]
    # Both old flag probes and the first probe after the new TOP.
    assert all(op(pc)==('sbis','0x16, 1') for pc in (0xe858,0xe862,0xe796))
    assert [op(p) for p in (0xe83c,0xe840,0xe844,0xe846,0xe850,0xe854)]==[
        ('lds','r24, 0x0084'),('lds','r25, 0x0085'),('subi','r24, 0x80'),
        ('sbci','r25, 0xff'),('sts','0x0089, r25'),('sts','0x0088, r24')]
    assert [op(p) for p in (0xe78a,0xe78c,0xe78e,0xe792)]==[
        ('ldi','r24, 0x48'),('ldi','r25, 0xee'),('sts','0x0089, r25'),('sts','0x0088, r24')]
    assert all(op(p)==('sbrs','r24, 3') for p in (0xd206,0xd216,0xd226))
    assert irq['target'](ins[0x1f46a][2])==0xde4e
    assert all(irq['target'](ins[p][2])==0xd13e for p in (0xde56,0xde74))
    # As in solo_auto_ticket, before reserving this sample both controller
    # channels and the diagnostic slot are free. Keep both batch states.
    empty = grant_clock.FREE[0]|grant_clock.FREE[1]
    result = []
    for state in ({0xd1ec:0xd1f0},
                  {0xd1ec:0xd1ee,0xd1fe:0xd200,0xd20e:0xd210,0xd21e:0xd220}):
        rows = [section(ins,irq,snap|empty|state) for snap in grant_clock.SNAPS]
        assert all(pair==(65,76) or ticks<=296 for pair,ticks in rows[2].items())
        result.append([max(r.values()) for r in rows])
    assert result==[[167,296,311],[167,295,310]]
    # Both synchronizations must take the inactive arm, and neither
    # reservation nor bit zero can survive both updates.
    dual = grant_clock.SNAPS[2]|{0xde54:0xde56,0xd17c:0xd180,
                                0xd1a8:0xd1aa,0x1f47a:0x1f47c}
    assert max(section(ins,irq,dual).values())==297
    assert ticket.cap(CLI)[0]==311 and KEY[1] in zpath.EARLIER
    return dict(single=result,dual=297,tests=[65,76],distance=list(distance()))


def distance():
    """Necessary distance from the newly visible TOV3 to a winning B or O."""
    # At the critical opening exactly A and one RX have run. Charge the
    # full new timer first, even dropping the one-clock joint WAIT credit.
    start = 84+231+626+1+82
    assert start==1024 and start+297+202<1532
    # A winning B/O requires at least 620 ticks from ec26 to RETI.
    # RX won after RETI, so the sticky flag was clear. As in zpath
    # the long old exit implies a final sample +128 and no silent wrap.
    old = 1532-(84+231+1+1+82+311+202)
    assert old==620 and old>618
    top = old-113-2+128
    # Only RX could have won at the IN. No second match is possible
    # before the new temporary TOP, dropping the two-clock surcharge.
    assert 312+82+204-13 < top==633
    new = 202-2
    # Even include a tie at the first SBIC and allow the second test
    # to observe the flag through the end of its instruction.
    lower = 1532-start-(76+3)
    upper = 311+new-65
    assert 6*64<lower<=upper<7*64
    return lower,upper


def settled(prices,times,when,slots,a,o):
    """A complete certificate for this one timeline, including the late RXs."""
    assert (prices,times,when,slots,a,o)==(RATES,TIMES,WHEN,7,231,85)
    assert prices==(582,691,651,651)
    # First opening: RX retires before the second byte, or A wins.
    # Second opening: only RX remains. Timer1 enters after that RX.
    t0 = 84+times[0]
    t1 = 84+a+times[1]
    assert t0+82<640 and t1+33<1280 and t1<1532
    # B/O at opening three would need a new TOV3 and a Timer0 flag
    # separated by a nonmultiple of the common /64 tick.
    low,high = distance()
    assert not any(d%64==0 for d in range(low,high+1))
    second = 84+a+82+times[2]
    third = 84+a+2*82+times[5]+max(prices)+o
    assert second+33<1920 and third+33<2560 and third<2531
    # Both B and O are allowed after RX2. Retain the full B price
    # and both possible A services in the original late window.
    assert all(rx_tail.window(KEY[0],times,when,84,z) for z in range(4))
    return second,third


class Proof:
    """Pass every other timeline unchanged to rx_tail.rectangles."""
    def __init__(self,base):
        self.base = base

    def timelines(self,case,key,split):
        for row in self.base.timelines(case,key,split):
            if key==KEY and row[1]==TIMES and row[2]==WHEN and row[0]==RATES:
                assert case[1]==84 and not case[3][key] & ~rx_tail.f.chain.COMMON
                assert case[10][key[0]]=={1:626} and case[12]==13
                assert case[4][key[1]]==ticket.cap(key[1])
                assert key[1] not in case[5] and key[1] not in split
                assert settled(*row)==(1536,2414)
                continue
            yield row


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('grant_sensor.py SOURCE 2995.zip')
    assert shared(sys.argv[1])==1024
    def check(g,start,ins,irq,*_):
        print('GRANT_SENSOR',linked(ins,irq),'releaseProof=False')
    grant_clock.late.ready.phase.run(*(Path(s).resolve() for s in sys.argv[1:]),follow=check)
