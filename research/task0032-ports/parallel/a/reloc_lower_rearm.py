"""X44. One positive E pulse cannot support two pre-DIR drain cancellations.
Same six inputs and ordinary handoff as reloc_lower_warm.
"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
import reloc_lower_warm as warm

cold=warm.cold

def branches(d):
    # With h=0, setLeadSteps(0) leaves p=-1 alone. Armed OCIE0A
    # bypasses startTimer and preserves the original compare.
    for pc,text in [
        (0x1834a,'ldi r25, 0x00'),(0x1834c,'ldi r24, 0x00'),
        (0x1830e,'lds r18, 0x0A3F'),(0x18312,'lds r19, 0x0A40'),
        (0x18316,'movw r20, r24'),(0x18318,'sub r20, r18'),
        (0x1831a,'sbc r21, r19'),(0x18344,'ret'),
        (0x18352,'lds r28, 0x0A3D'),(0x18356,'lds r29, 0x0A3E'),
        (0x18366,'sbiw r28, 0x00'),(0x1836e,'sbrc r22, 1'),
        (0x18372,'movw r24, r28'),(0x1837e,'ldi r24, 0x00'),
        (0x2b36a,'lds r24, 0x006E'),(0x2b36e,'andi r24, 0xFD'),
        (0x2b370,'sts 0x006E, r24'),(0x2b28e,'reti')]:
        cold.require(d,pc,text)
    cold.call(d,0x1834e,0x1830e)
    for pc,op,dst in [(0x1831c,'breq',0x18344),(0x18368,'breq',0x18378),
                      (0x18370,'rjmp',0x18378),(0x2b344,'breq',0x2b36a),
                      (0x2b374,'rjmp',0x2b26a)]:
        cold.jump(d,pc,op,dst)
    # Opposite singleton without draining. No DIR, pulse, balance,
    # cooldown or OCR write. Only TIMSK0 changes on this path.
    g=cold.segment(d,0x2b290,0x2b28e,{0x2b29a:0x2b29e,0x2b2a4:0x2b2a6,
        0x2b2ac:0x2b2ae,0x2b336:0x2b338,0x2b33c:0x2b33e,0x2b344:0x2b36a})
    cold.tick.mandatory(g,0x2b290,0x2b28e,[0x2b33e,0x2b344,0x2b36a,0x2b370])
    assert {pc for pc in g if d[pc][1] in ('sts','st','std','cbi','sbi','sei','call','rcall')}=={0x2b370}
    assert {pc for pc in g if d[pc][1]=='out'}=={0x2b284,0x2b288}
    cold.require(d,0x2b284,'out 0x3b, r0')
    cold.require(d,0x2b288,'out 0x3f, r0')

def bound(d):
    pieces,calc,total=warm.bound(d)
    with patch.dict(warm.CHOICE,{0x1831c:0x18344}):
        m=warm.distances(d)
        assert m(0x1830e)==14 and m(0x18346)==57
        retry=m(0x114a8,0x11512)
    assert retry==108
    # Disjoint intervals. Even the whole cancellation, its pump and
    # the wait for Z are charged zero. A later pump can supply the
    # publication if earlier pumps skipped it.
    second=retry+sum(pieces[2:])+calc[2]
    first=total[2]
    assert first==1401 and second==1336
    new,old=cold.clocks()
    assert first+second-old==49 and new<sum(cold.path(d))
    for interval in range(36,41):
        for phase in range(64):
            due=(interval+2)*64-phase
            assert due<first+second
    return first,second,old

def run(fw,dump,oa,on,fa,fn):
    p=cold.p
    p.drain.source_check(fw,fa)
    p.head.archive_pair(dump,(oa,on),(fa,fn))
    for f in (fa,fn):
        with ZipFile(f) as z,TemporaryDirectory() as tmp:
            image=Path(tmp)/'X44.elf'
            image.write_bytes(z.read('RF2000-X44/build/Repetier.ino.elf'))
            d=p.reg.parse(subprocess.check_output([dump,'-zCd',image],text=True))
        p.chain(d)
        cold.tick.handoff(d)
        cold.tick.target(d)
        cold.arm(d)
        cold.gates(d)
        cold.direction(d)
        warm.protected(d)
        branches(d)
        print(f.name,'first, retry, latest',bound(d))
        for test,pc,value in [
               (branches,0x1834a,(2,'ldi','r25, 0x01')),
               (branches,0x1831c,(2,'breq','; 0x1831e')),
               (branches,0x18370,(2,'rjmp','; 0x18372')),
               (branches,0x2b36e,(2,'andi','r24, 0xFF')),
               (branches,0x2b370,(4,'sts','0x0A3D, r24')),
               (branches,0x2b374,(2,'rjmp','; 0x2b20e')),
               (bound,0x18348,(2,'nop','')),
               (bound,0x18316,(2,'push','r20'))]:
            bad=dict(d)
            bad[pc]=value
            try:test(bad)
            except AssertionError:continue
            raise RuntimeError('invalid rearm accepted',hex(pc))
    print('negative controls 16 releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
