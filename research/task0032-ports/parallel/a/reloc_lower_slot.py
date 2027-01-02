"""X44. Last ordinary slot releases h>0 before a flat M400 publication.
Run with checkout, objdump and the four ZIPs of reloc_lower_warm.
"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
import reloc_lower_rearm as rearm
import reloc_lower_sites as sites
import reloc_drain_bound as drain

warm=rearm.warm
cold=warm.cold
# Interrupt and slot paths are counted separately from the warm pump.
# Unlisted calls contribute only their instruction. JMP gates between
# the split spans are deliberately free.
BODIES=warm.HELPERS|{0x31e7e,0xc4a0,0x14c6e,0x2df9c,0x18228,0x1a4c8,0x1a2a0,
                     0x1a324,0x1a77e,0x1a27e,0x1a93e,0x1a2da}
SLOT={0x2be7a:0x2be80,0x2be88:0x2be96,0x2beb0:0x2beb2,0x2bf94:0x2bf98,
      0x2bf9c:0x2bfa0,0x2bfa6:0x2bff8,0x2c03c:0x2c03e,0x2c0fc:0x2c126,
      0x2c12a:0x2c12e,0x2c12e:0x2c132,0x2c138:0x2c13a}
# No active move, no scan or fault, Z driver ready. Both directions
# of the target and equality are free. The first idle ISR may see
# either the old target or the newly published one.
EMPTY={**SLOT,0x2c462:0x2c486,0x2c468:0x2c46c,0x2c4a4:0x2c4a8,
       0x2c4ac:0x2c4b0,0x2c4b4:0x2c4b6,0x1a4de:0x1a4e2,
       0x1a4e6:0x1a4ea,0x1a4ee:0x1a4f2}
# finishMove(true), newly empty queue, no scan, return 1000 < 3000.
CLOSE={0x363a6:0x363a8,0x36452:0x36456,0x3645a:0x3645e,0x2c16c:0x2c170}


def pins(d):
    for pc,dst in [(0x2c144,0x1a7f4),(0x36acc,0x1a6d2),(0x1a70c,0xc4a0),
                   (0x1a73e,0x1830e),(0x36ad4,0x3639a),(0x36478,0x31e7e),
                   (0x36456,0x2df9c),(0x3645e,0x1001c),(0x36462,0x14c6e),
                   (0x2c48e,0x1a4c8),(0x2c46c,0x1a2a0)]:
        cold.call(d,pc,dst)
    for pc,op,dst in [(0x1a93a,'jmp',0x36c22),(0x375f4,'jmp',0x369d0),
            (0x363a8,'rjmp',0x36478),(0x3647c,'rjmp',0x3644e),(0x36ad8,'rjmp',0x36b32),
            (0x36b3a,'rjmp',0x36a78),(0x2c148,'rjmp',0x2c15c),(0x2c16c,'brcs',0x2c170),
            (0x2c182,'brcc',0x2c186),(0x2c19a,'rjmp',0x2c1b6),
            (0x2c1bc,'rjmp',0x2be90),(0x2be94,'rjmp',0x2bede),
            (0x2c13a,'rjmp',0x2c458),(0x2c570,'rjmp',0x2c144)]:
        cold.jump(d,pc,op,dst)
    for pc,text in [
        (0x36ac6,'ldi r23, 0x00'),(0x36ac8,'ldi r22, 0x00'),(0x36ad0,'ldi r22, 0x01'),
        (0x1a6f2,'cli'),(0x1a742,'sei'),(0x1a74c,'ret'),(0x31e7e,'cli'),
        (0x31ea4,'lds r24, 0x1697'),(0x31ea8,'subi r24, 0x01'),(0x31eaa,'sts 0x1697, r24'),
        (0x31eae,'ret'),(0x3644e,'lds r24, 0x1697'),(0x36452,'cpse r24, r1'),
        (0x36b32,'ldi r22, 0xE8'),(0x36b34,'ldi r23, 0x03'),
        (0x36b36,'ldi r24, 0x00'),(0x36b38,'ldi r25, 0x00'),(0x36a8a,'ret'),
        (0x2c15c,'movw r12, r22'),(0x2c15e,'movw r14, r24'),
        (0x2c160,'ldi r20, 0xB8'),(0x2c164,'ldi r20, 0x0B'),(0x2c170,'cli'),
        (0x2c172,'lds r24, 0x0084'),(0x2c176,'lds r25, 0x0085'),
        (0x2c17a,'subi r24, 0x60'),(0x2c17c,'sbci r25, 0xFF'),
        (0x2c17e,'cp r24, r12'),(0x2c180,'cpc r25, r13'),(0x2c184,'movw r24, r12'),
        (0x2c186,'sts 0x0089, r25'),(0x2c18a,'sts 0x0088, r24'),
        (0x2c1b6,'lds r24, 0x006F'),(0x2c1ba,'ori r24, 0x02'),
        (0x2be90,'sts 0x006F, r24'),(0x2bf1a,'reti'),(0x2c468,'cpse r24, r1'),
        (0x2c4b4,'sbrc r24, 2'),(0x114a0,'mov r17, r24'),(0x114a6,'in r11, 0x3f')]:
        cold.require(d,pc,text)
    for pc,text in [
        (0x1831e,'sts 0x0A40, r25'),(0x18322,'sts 0x0A3F, r24'),
        (0x18326,'lds r24, 0x0A3D'),(0x1832a,'lds r25, 0x0A3E'),
        (0x1832e,'add r24, r20'),(0x18330,'adc r25, r21'),
        (0x18332,'sts 0x0A3E, r25'),(0x18336,'sts 0x0A3D, r24'),
        (0x1833a,'lds r22, 0x006E'),(0x2c034,'cp r12, r1')]:
        cold.require(d,pc,text)
    for pc,dest in {**CLOSE,**EMPTY}.items():
        assert len(warm.next_pc(d,pc))==2 and dest in warm.next_pc(d,pc)
    exit_choices={0x2c16c:0x2c170}
    queued={pc:v for pc,v in CLOSE.items() if pc>=0x3639a}
    empty_entry={pc:v for pc,v in EMPTY.items() if 0x2be32<=pc<=0x2c462}
    for start,stop,mandatory,choices in [
        (0x31e7e,0x31eae,[0x31ea4,0x31ea8,0x31eaa],{}),
        (0x2c148,0x2bf1a,[0x2c170,0x2c172,0x2c18a,0x2c1ba,0x2be90],exit_choices),
        (0x3639a,0x363ba,[0x36478,0x3644e,0x36456,0x3645e,0x36462],queued),
        (0x2be32,0x2c48e,[0x2bffe,0x2c018,0x2c03c,0x2c458,0x2c486],empty_entry)]:
        graph=cold.segment(d,start,stop,choices)
        cold.tick.mandatory(graph,start,stop,mandatory)


def bound(d):
    first,retry,maximum=rearm.bound(d)
    assert retry==1336 and first==1401 and maximum==2688
    assert not {0x3639a,0x1a7f4,0x1a6d2,0x36c22,0x369d0}&BODIES
    with patch.object(warm,'HELPERS',BODIES):
        with patch.dict(warm.CHOICE,CLOSE):
            m=warm.distances(d)
            finish=[m(0x1a6f2,0x1a73e),m(0x1a73e),m(0x36ad0),m(0x3639a),m(0x2c148)]
        with patch.dict(warm.CHOICE,EMPTY):
            idle=warm.distances(d)(0x2be32)
        with patch.dict(warm.CHOICE,{k:v for k,v in EMPTY.items() if k not in (0x2c4b4,0x1a4ee)}):
            any_motor=warm.distances(d)(0x2be32)
        with patch.dict(warm.CHOICE,SLOT):
            m=warm.distances(d)
            prefix=[m(0x2be32,0x2c148),m(0x1a7f4,0x1a93a),m(0x36c22,0x375f4),
                    m(0x369d0,0x36ad0),m(0x1a6d2,0x1a6f2)]
            nested=[m(0x2c034,0x2c148)+sum(prefix[1:]),sum(prefix[2:]),
                    m(0x36e7e,0x375f4)+sum(prefix[3:]),m(0x36f22,0x375f4)+sum(prefix[3:])]
    assert nested==[394,263,217,213] and any_motor==439
    assert finish==[49,51,38,138,105] and idle==470 and prefix==[212,45,174,67,22]
    # One clean short TOP must expire before the end of the pump.
    # No counter wrap between reading TCNT1 and committing OCR1A.
    assert max(max(1000,count+160)-count+1 for count in range(65280))==1001<retry
    suffix=47+sum(finish)+retry
    assert suffix==1764 and suffix+retry>maximum
    operating=suffix+idle
    earlier=operating+sum(prefix)
    assert operating==2234 and earlier==2754 and earlier>maximum
    need=[]
    for interval in range(36,41):
        extra=(interval+2)*64+1-operating
        need.append(extra)
        for phase in range(64):
            delay=(interval+2)*64-phase
            assert delay<operating+extra and delay<earlier
    assert need==[199,263,327,391,455]
    assert suffix+any_motor+sum(prefix)==2723
    assert [max(i for i in range(36,41) if (i+2)*64<operating+r) for r in nested]==[39,37,36,36]
    # The release subtracts h irrespective of which prior base bookings
    # or positive steps produced p=h-1 at the masked transaction.
    for h in range(1,16384):
        negative=(-h)&65535
        assert negative!=0 and (h-1+negative)&65535==65535
    return suffix,operating,earlier,need,nested


def cancelled(d,suffix):
    # From the first open commandsBlocked to the next one after
    # cancelDrain. A successful retry cannot skip this Processing pump.
    cold.jump(d,0x114bc,'rjmp',0x11552)
    cold.jump(d,0x11558,'breq',0x1155c)
    cold.jump(d,0x1155c,'rjmp',0x114ce)
    cold.jump(d,0x1133c,'breq',0x11394)
    cold.require(d,0x114ce,'sts 0x0A4B, r1')
    cold.require(d,0x114e0,'cpse r17, r1')
    cold.call(d,0x11500,0x112ba)
    cancelled={0x114a2:0x114a6,0x114ba:0x114bc,0x11558:0x1155c}
    with patch.dict(warm.CHOICE,cancelled):
        g=cold.segment(d,0x1149c,0x11504,{k:v for k,v in warm.CHOICE.items()
                       if 0x1149c<=k<=0x114ba or 0x114ce<=k<0x11504 or k==0x11558})
        cold.tick.mandatory(g,0x1149c,0x11504,
                            [0x114a8,0x114b6,0x114bc,0x1155c,0x114ce,0x114d2,0x11500])
        parts=[]
        for branch in (0x11394,0x1133e):
            with patch.dict(warm.CHOICE,{0x1133c:branch}):
                m=warm.distances(d)
                parts.append([m(0x1149c,0x114ce),m(0x114ce,0x11504),m(0x112ba,0x11394),
                              m(0x11394),m(0x11504,0x1149c)])
    assert parts==[[51,54,261,584,6],[51,54,332,584,6]]
    fresh,old=cold.clocks()
    elapsed=suffix+min(map(sum,parts))
    assert elapsed==2720 and elapsed-old==32
    # The refusal masks OCIE0A, hence a new two-tick guard, DIR,
    # direction delay and one pulse. Start at the restored drain's
    # 0x18378. The wait for Z and for the pump is not included.
    service=drain.FOL-42*64
    pulse=fresh+service+drain.FOL+1
    # If DIR remains permitted, mask still set, charge the original
    # compare only for what is left at the first successful drain.
    _,pump,_=rearm.bound(d)
    since=suffix-pump
    first=old-since+service+drain.FOL+1
    assert (fresh,service,pulse,since,first)==(192,4234,11349,428,13417)
    return elapsed,pulse,first


def verify(d):
    pins(d)
    row=bound(d)
    return row,cancelled(d,row[0])


def run(fw,dump,oa,on,fa,fn):
    p=cold.p
    p.drain.source_check(fw,fa)
    p.head.archive_pair(dump,(oa,on),(fa,fn))
    drain.service(fw,fa)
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
        rearm.branches(d)
        sites.sites(d)
        print(f.name,'suffix, idle, earlier, extra, nested',verify(d))
        for pc,value in [
               (0x1a6f2,(2,'sei','')),(0x36ac8,(2,'ldi','r22, 0x01')),
               (0x36ad0,(2,'ldi','r22, 0x00')),(0x31eaa,(4,'sts','0x1696, r24')),
               (0x2c17a,(2,'subi','r24, 0x00')),(0x2c18a,(4,'sts','0x0089, r24')),
               (0x2c1ba,(2,'ori','r24, 0x00')),(0x2c48e,(4,'call','; 0x1a4ca')),
               (0x375f4,(4,'jmp','; 0x369d2')),(0x36a80,(2,'nop','')),
               (0x2c15c,(2,'nop','')),(0x31ea4,(4,'lds','r24, 0x1696')),
               (0x18330,(2,'add','r25, r21')),(0x18336,(4,'sts','0x0A3F, r24')),
               (0x1155c,(2,'rjmp','; 0x114d2')),(0x114ce,(4,'sts','0x0A4B, r24')),
               (0x1133c,(2,'breq','; 0x11398')),(0x114bc,(2,'rjmp','; 0x11506'))]:
            bad=dict(d)
            bad[pc]=value
            try:verify(bad)
            except AssertionError:continue
            raise RuntimeError('invalid slot timing accepted',hex(pc))
    print('negative controls 36 releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
