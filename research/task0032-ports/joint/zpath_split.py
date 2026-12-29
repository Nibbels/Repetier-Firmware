"""X44 #2995, exclude a split old wait before a zero-remainder entry."""
from functools import cache, partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_reentry_clock as clock
from joint import zpath_four
retry=zpath_four.zpath_retry
PAIRS={(0xe7f4,0x93a8):506,(0xe7f6,0x92a6):505}


def section(ins,irq,p,end):
    from pwm_sample_state import edge_cycles,SKIP
    cost=partial(edge_cycles,ins,irq['cost'],irq['target'])
    visited=set()
    @cache
    def walk(p,stack):
        if p==end:
            assert not stack
            return 0
        visited.add(p)
        width,m,arg=ins[p]
        assert m not in ('icall','eicall','ijmp','eijmp','reti')
        q=p+width
        if m=='ret':steps=[(stack[-1],stack[:-1])]
        elif m in ('rcall','call'):steps=[(irq['target'](arg),stack+(q,))]
        elif m in ('rjmp','jmp'):steps=[(irq['target'](arg),stack)]
        else:
            steps=[(q,stack)]
            if m.startswith('br'):steps.append((irq['target'](arg),stack))
            if m in SKIP:steps.append((q+ins[q][0],stack))
        return max(cost((p,),(q,))+walk(q,s) for q,s in steps)
    return walk(p,()),visited

def linked(g,start,ins,irq,*args,archive):
    if not __debug__:
        raise RuntimeError('Assertions required')
    build=retry.timer.builds.inspect(archive)
    assert build.info['archiveSha256']==retry.timer.m.ARCHIVE
    op=partial(clock.dms.axes.op,ins)
    _,_,rev,_=retry.timer.timer_wait.entry.fg.graph(build.flash[:build.text_size])
    assert set(rev[0x93a8])=={0x9dde,0x93a4,0x99ee,0x92a6}
    for p,q in ((0x9dde,0x9ddc),(0x93a4,0x93a0),(0x99ee,0x99ec),
             (0x92a6,0x92a4),(0x92a4,0x92a2),(0x9d1c,0x9d1a)):
        assert set(rev[p])=={q}
        assert ins[p][1] in ('rjmp','sts','sbrs','in')
        assert ins[q][1] in ('out','brcc','sts','sbrs','ldd','std')
    # Include the entire masked predecessor in case SREG at 9ddc delayed
    # admission over 9dde. All ways to 9ddc originate in the same section.
    assert all(0x9d1c<=q<0x9dde for p in range(0x9d1e,0x9de0,2) for q in rev.get(p,()))
    assert op(0x9d1c)==('in','r17, 0x3f') and op(0x9ddc)==('out','0x3f, r17')
    t,before=section(ins,irq,0x9d1c,0x93a8)
    n,after=section(ins,irq,0x92a6,0x98b6)
    assert (t,n)==(245,497)
    assert op(0x93a8)==('in','r17, 0x3f') and op(0x9884)==('out','0x3f, r17')
    assert all(op(p)==('pop','r'+str(29-i)) for i,p in enumerate((0x9892,0x9894)))
    assert [ins[p][1] for p in range(0x9896,0x98b6,2)]==['pop']*16
    peers,_=clock.wait.nested(ins,irq,archive)
    for p in before|after|peers:
        m,arg=op(p)
        if p in before|after:
            assert m not in ('st','std','xch','lac','las','lat')
        if m in ('out','sbi','cbi','sts'):
            addr=int(arg.split(',')[0],16)+(0 if m=='sts' else 32)
            assert addr not in {0x36,0x6f,0x84,0x85,0x88,0x89,*range(0x4ff,0x503)}
    # Same 60,000-clock predecessor and 390-clock entry as timer_phase.
    assert 4+retry.timer_phase.H+t+5+10+390<61000
    assert max(32768,61000+2+128)<0xff00
    clock.timer(g,start,ins,irq,archive)
    mask=irq['admission_blocked_states'](g,ins)
    for u in g:
        if u[0]==0xe7f4:
            v,=g[u]
            assert v[0]==0xe7f6 and v not in mask and op(u[0])==('nop','')
    # A split followed by a set flag preserves the positive remainder
    # even with the +1, since e7f8 subtracts one from a nonzero uint32.
    assert op(0xe7f8)==('ldi','r18, 0x01')
    assert [op(0xe7fa+2*i)for i in range(4)]==[
        ('sbc' if i else 'sub',f'r{12+i}, r{1 if i else 18}')for i in range(4)]
    assert op(0xe862)==('sbis','0x16, 1') and op(0xed1c)[0]=='brcc'
    assert op(0xe83c)==('lds','r24, 0x0084')
    print('ZPATH_SPLIT',t,n,'releaseProof=False',flush=True)
    return t,n


class Proof(zpath_four.Proof):
    def timelines(self,case,key,split):
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            i,t=when
            if key in PAIRS and i in (2,3) and times[i]-t==170:
                assert case[10][key[0]]=={int(key[0]==0xe7f4):PAIRS[key]}
                times=times[:i]+tuple(x-4 for x in times[i:])
            yield prices,times,when,slots,a,o


if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:
        raise SystemExit('zpath_split.py SOURCE 2995.zip')
    root,archive=(Path(s).resolve() for s in sys.argv[1:])
    retry.solo_tx_phase.run(root,archive,follow=partial(linked,archive=archive))
