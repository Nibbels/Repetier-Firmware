"""X44 #2995, awake Timer0 COMPA through RETI for five non-pulse paths."""
from itertools import product
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_tx
import solo_handoff as hand

PRICES = dict(wait=156,idle=145,zeroUnknown=133,zeroWaiting=149,zeroArmed=152)
VECTOR = 4*21
E = 0xa35


def select(interval,remaining,direction,pending,*,armed,expiry,inhibit,lease_failed,fault):
    """Classify the operands at their actual loads. None retains the full bound."""
    for v,lo,hi in ((interval,0,2**32-1),(remaining,0,2**32-1),
                    (direction,-1,1),(pending,-32768,32767)):
        if type(v) is not int or not lo<=v<=hi:
            raise ValueError('Bad E state')
    if armed is not True or any(x is not False for x in (expiry,inhibit,lease_failed,fault)):
        return None
    if not interval:
        if not direction:
            return 'zeroUnknown'
        return 'zeroWaiting' if remaining else 'zeroArmed'
    if remaining:
        return 'wait' if remaining<255 else None
    return 'idle' if not pending else None


def gates(kind):
    """The expiry, inhibit, failed lease and machine fault checks are clear."""
    common = {0xd8fc:0xd918,0xd92c:0xd930,0xd934:0xd938,0xd93c:0xd940}
    if kind=='wait':
        return common|{0xd946:0xd948,0xd95e:0xd962,0xd96e:0xd978}
    if kind=='idle':
        return common|{0xd946:0xd948,0xd95e:0xd960,0xda22:0xda24}
    zero = common|{0xd946:0xd9a8}
    if kind=='zeroUnknown':
        return zero|{0xd9ae:0xd9d8}
    if kind=='zeroWaiting':
        return zero|{0xd9ae:0xd9b0,0xd9c6:0xd9d0}
    assert kind=='zeroArmed'
    return zero|{0xd9ae:0xd9b0,0xd9c6:0xd9c8,0xd9cc:0xd9d0}


def path(ins,irq,edge,kind):
    """Walk the pinned vector independently of the interpreter. No open branch."""
    pc,t = VECTOR,5
    choices = gates(kind)
    trace = []
    while True:
        assert len(trace)<160
        trace.append((pc,t))
        width,op,arg = ins[pc]
        if op=='reti':
            assert pc==0xda16 and not choices and trace[1]==(0xd8cc,8)
            return trace+[(hand.RETURN,t+irq['cost'](op))]
        if op in ('jmp','rjmp'):
            q = irq['target'](arg)
        elif op.startswith('br') or op in irq['SKIP']:
            q = choices.pop(pc)
        else:
            assert op not in ('sei','call','rcall','ret','ijmp')
            q = pc+width
        t += edge(ins,irq['cost'],irq['target'],(pc,),(q,))
        pc = q


def prices(ins,irq,edge):
    """Include the full vector, direction test, TIMSK0 update or new compare."""
    paths = {k:path(ins,irq,edge,k) for k in PRICES}
    assert {k:v[-1][1] for k,v in paths.items()}==PRICES
    return paths


def replay(img,paths):
    counts = dict.fromkeys(PRICES,0)
    clear = dict(armed=True,expiry=False,inhibit=False,lease_failed=False,fault=False)
    for i,w,d,p in product((0,36,1<<24),(0,1,36,40,254,255,1<<24),(-1,0,1),(-1,0,1)):
        kind = select(i,w,d,p,**clear)
        if not kind:
            continue
        c = hand.Cpu(img,q=p,direction=d,armed=True)
        c.put(E+5,i,4)
        c.put(E+9,w,4)
        assert not (c.get(0x38)&c.get(0x71)&6 or c.get(E+16) or c.get(0x809) or c.get(0xaa2))
        c.vector(21)
        # hand charges seven clocks before JMP. Only that entry is shortened.
        assert c.trace[:2]==[(VECTOR,7,0),(0xd8cc,10,0)] and c.trace[-1]==(hand.RETURN,c.cy,1)
        assert not any(bit for _,_,bit in c.trace[:-1])
        assert [(a,t-2) for a,t,_ in c.trace]==paths[kind]
        assert not any(a==0x22 for _,a,_,_ in c.events)
        wait = kind=='wait'
        rest = 40 if not i and d else 0
        assert c.state()==(p,0,0,rest,d,0,7 if wait else 5)
        if wait:
            assert (c.get(0x47)-c.get(0x46))%256==w+1
            assert [a for _,a,_,_ in c.events if a in (0x47,0x35)]==[0x47,0x35]
        counts[kind] += 1
    assert all(counts.values())
    return counts


def controls(img,paths):
    """Cross the wait boundary, request a step or trigger one guard at a time."""
    scenarios = [({E+9:255},159),({},231),({E+16:1},144),({0x809:1},148),
                 ({0xaa2:1},152),({0x38:2,0x71:2},162)]
    for fields,expected in scenarios:
        c = hand.Cpu(img,q=1,direction=1,armed=True)
        for a,v in fields.items():
            c.put(a,v)
        c.vector(21)
        assert c.cy-2==expected
        assert [(a,t-2) for a,t,_ in c.trace] not in paths.values()
        if E+9 in fields:
            assert c.get(E+9,4)==1
        if not fields:
            assert c.get(E,2)==0 and [v for _,a,v,_ in c.events if a==0x22]==[80,64]
        if 0x38 in fields:
            assert c.get(0x809)==1 and c.get(0x71)==0
    return len(scenarios)


def evaluate(root,inputs):
    """Use only the verified result of wait_tx.inputs for Arduino #2995."""
    if not __debug__:
        raise ValueError('Run with assertions')
    root = Path(root)
    wait_tx.w.verify(root/'Repetier/HAL.cpp',
        '854d750277444aa849055d4e57768ff2ce4964b34dfe21ecd80cdef3b25601a5')
    wait_tx.w.verify(root/'Repetier/ExtrusionOutput.h',
        'ee2a36b444032f5aa1cc4af5dbad35a6d1ab37272508bcabc2e96cb26cda2cae')
    _,img,ins,irq,edge = inputs
    assert img.find('__vector_21')==0xd8cc
    assert img.addr('Printer::extrusionOutput')==hand.E==E
    assert img.addr('Printer::printJob')+5==0xaa2
    assert [img.addr(s) for s in img.symbols if 'heaterLeaseFailed' in s]==[0x809]
    paths = prices(ins,irq,edge)
    return dict(prices=PRICES.copy(),probes=replay(img,paths),controls=controls(img,paths),
                conditional=True,runHistory=False,releaseProof=False)


def check(root,archive):
    return evaluate(root,wait_tx.inputs(root,archive))


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('wait_eprice.py SOURCE 2995.zip with assertions')
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
