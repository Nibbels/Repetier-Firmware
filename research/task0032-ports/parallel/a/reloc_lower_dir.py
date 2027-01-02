"""Both X44 images. Can a new CMP publication revoke the last step before DIR?
Same six inputs as reloc_lower_tick. Restrict to ordinary active compensation,
one opposite step, zero remaining chunk and the regular Timer1 entry.
"""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import networkx as nx
import reloc_lower_tick as tick

p=tick.p
require,call,segment,target=tick.require,tick.call,tick.segment,tick.lower.target
READY=0x18378
WINDOW=0xf14e

def jump(d,pc,op,dst):
    assert d[pc][1]==op and target(d[pc][2])==dst,hex(pc)

def minimum(d,start,end,picks,include=False):
    # All omitted callees take zero time. Even CALL/RET use only four
    # cycles here. Never charge for branch direction or a skipped opcode.
    def weight(pc):
        op=d[pc][1]
        if op in ('call','ret'):return 4
        if op in ('push','pop','lds','sts','adiw','sbiw','ld','st','ldd','std','rjmp'):return 2
        return 1
    g=segment(d,start,end,picks)
    return nx.shortest_path_length(g,start,end,weight=lambda a,b,c:weight(a))+(weight(end) if include else 0)

def path(d):
    call(d,0x1150e,0x18346)
    call(d,0x11500,p.PUMP)
    call(d,0x11390,tick.CALC)
    for pc,text in [(0x18384,'ret'),(0x11512,'mov r17, r24'),(0x114d2,'out 0x3f, r11'),
                    (0x114d4,'and r16, r16'),(0x114e0,'cpse r17, r1'),
                    (0xf0c0,'in r18, 0x3f'),(0xf120,'out 0x3f, r18'),
                    (0xf124,'in r0, 0x3f'),(0xf126,'cli'),(0xf12a,'out 0x3f, r0'),
                    (0xf12c,'out 0x3d, r28'),(0xf152,'ret')]:
        require(d,pc,text)
    for n,r in enumerate([29,28,*range(17,1,-1)]):
        require(d,0xf12e+2*n,'pop r'+str(r))
    jump(d,0x11514,'rjmp',0x114d2)
    jump(d,0x114d6,'breq',0x114e0)
    # The ordinary pump must reach the compensation call. Include both
    # interpolation and fallback, with active target publication.
    costs=[
        minimum(d,READY,0x18384,{},True),
        minimum(d,0x11512,0x11500,{0x114d6:0x114e0,0x114e0:0x114e4},True),
        minimum(d,p.PUMP,0x11390,{0x112d2:0x112e8,0x11320:0x11324,
                                  0x1133c:0x1133e,0x1138c:0x11390},True),
        minimum(d,tick.CALC,tick.LOAD,{0xebd0:0xebd4,0xebda:0xebde}),
        minimum(d,tick.LOAD,tick.PUBLISH,{0xf0ca:0xf0cc}),
        minimum(d,tick.PUBLISH,WINDOW,{})]
    assert costs==[11,24,73,73,58,40]
    assert sum(costs)==279
    return costs

def arm(d):
    assert tick.stores(d,0xa4b)=={0x5bb6,0x114ce,0x11526,0x11c4c,0x18362}
    for pc,text in [(0x114ce,'sts 0x0A4B, r1'),(0x1835a,'ldi r24, 0x01'),
                    (0x1835c,'sbiw r28, 0x00'),(0x18362,'sts 0x0A4B, r24'),
                    (0x1836a,'lds r22, 0x006E'),(0x1836e,'sbrc r22, 1'),
                    (0x182a4,'ldi r24, 0x02'),(0x182a6,'out 0x15, r24'),
                    (0x182a8,'in r18, 0x26'),(0x182aa,'in r24, 0x27'),
                    (0x182ac,'sub r24, r18'),(0x182ae,'cpi r24, 0x02'),
                    (0x182c2,'ldi r24, 0x02'),(0x182fe,'add r24, r18'),
                    (0x18300,'out 0x27, r24'),(0x18302,'ldi r24, 0x02'),
                    (0x18304,'out 0x15, r24'),(0x18306,'ori r19, 0x02'),
                    (0x18308,'sts 0x006E, r19'),(0x1830c,'ret'),
                    (0x2b32c,'subi r24, 0xFF'),(0x2b2f8,'in r25, 0x26'),
                    (0x2b2fa,'add r24, r25'),(0x2b20e,'out 0x27, r24'),
                    (0x2b210,'ldi r24, 0x02'),(0x2b212,'out 0x15, r24')]:
        require(d,pc,text)
    call(d,0x18374,0x18242)
    for pc,op,dst in [(0x1835e,'brne',0x18362),(0x18370,'rjmp',READY),
                      (0x182b0,'brcs',0x18306),(0x182cc,'breq',0x182fe),
                      (0x2b32e,'rjmp',0x2b2f8),(0x2b2fc,'rjmp',0x2b20e)]:
        jump(d,pc,op,dst)
    for i in range(4):
        require(d,0x182b2+4*i,f'lds r{20+i}, 0x{0xa46+i:04X}')
        require(d,0x182c4+2*i,('cpc' if i else 'cp')+f' r{20+i}, r1')
    cold=segment(d,0x182a8,0x1830c,{0x182b0:0x182b2,0x182cc:0x182fe})
    assert nx.is_directed_acyclic_graph(cold)
    assert sum(2 if d[x][1] in ('lds','sts') or d[x][1].startswith('br') else 1
               for x in cold if x!=0x1830c)<65
    near=segment(d,0x182a8,0x1830c,{0x182b0:0x18306})
    assert 0x18304 not in near and 0x18308 in near

def gates(d):
    # Ordinary M400, intact thermal leases, zero machine fault, no
    # braking, direct move or pause. Include both stepperWait outcomes.
    jump(d,17*4,'jmp',0x2be32)
    jump(d,21*4,'jmp',0x2b144)
    regular=segment(d,17*4,0x2c01c,{0x2be7a:0x2be80,0x2be88:0x2be96,
             0x2beb0:0x2beb2,0x2bf94:0x2bf98,0x2bf9c:0x2bfa0,0x2bfa6:0x2bff8})
    tick.mandatory(regular,17*4,0x2c01c,[0x2be80,0x2beaa,0x2bf76,
             0x2bff8,0x2bffc,0x2bffe,0x2c018,0x2c01a])
    assert {pc for pc in regular if d[pc][1]=='call'}=={0x2bf90}
    call(d,0x2bf90,0x18228)
    for pc,text in [(0x2bff8,'lds r24, 0x006F'),(0x2bffc,'andi r24, 0xFD'),
                    (0x2bffe,'sts 0x006F, r24'),(0x2b190,'lds r18, 0x0A4D'),
                    (0x2b1a8,'lds r18, 0x0811'),(0x2b1b0,'lds r18, 0x0AAA')]:
        require(d,pc,text)
    for i in range(4):
        require(d,0x2b1c0+4*i,f'lds r{24+i}, 0x{0xa46+i:04X}')
    # No extra cooldown chunk is due when this COMPA is selected.
    ready=segment(d,21*4,0x2b290,{0x2b174:0x2b190,0x2b1a4:0x2b1a8,
                 0x2b1ac:0x2b1b0,0x2b1b4:0x2b1b8,0x2b1be:0x2b1c0,0x2b1d6:0x2b1d8})
    tick.mandatory(ready,21*4,0x2b290,[0x2b190,0x2b1a8,0x2b1b0,0x2b1c0,0x2b1d8])
    assert not any(d[v][1] in ('sei','call','rcall') for v in ready)
    return len(regular),len(ready)

def direction(d):
    for pc,text in [(0x2c018,'sei'),(0x2c01a,'nop'),(0x2c01c,'nop'),(0x2c01e,'nop'),
                    (0x2b290,'lds r24, 0x0A3D'),(0x2b294,'lds r25, 0x0A3E'),
                    (0x2b2a6,'ldi r18, 0xFF'),(0x2b2a8,'lds r19, 0x0A4A'),
                    (0x2b2ac,'cpse r19, r18'),(0x2b330,'lds r19, 0x0A4C'),
                    (0x2b338,'adiw r24, 0x01'),(0x2b33a,'sbiw r24, 0x03'),
                    (0x2b33e,'lds r24, 0x0A4B'),(0x2b342,'and r24, r24'),
                    (0x2b346,'cp r1, r18'),(0x2b366,'cbi 0x02, 6'),
                    (0x2b34c,'sts 0x0A4A, r18')]:
        require(d,pc,text)
    for pc,op,dst in [(0x2b1d8,'rjmp',0x2b290),(0x2b2ae,'rjmp',0x2b330),
                      (0x2b344,'breq',0x2b36a),(0x2b348,'brge',0x2b366),
                      (0x2b368,'rjmp',0x2b34c)]:
        jump(d,pc,op,dst)
    route=segment(d,0x2b290,0x2b34c,{0x2b29a:0x2b29e,0x2b2a4:0x2b2a6,0x2b2ac:0x2b2ae,
                                    0x2b336:0x2b338,0x2b33c:0x2b33e,0x2b344:0x2b346,0x2b348:0x2b366})
    tick.mandatory(route,0x2b290,0x2b34c,[0x2b2a6,0x2b330,0x2b33e,0x2b366])
    assert not any(d[v][1]=='sei' for v in route)
    assert p.reg.IRQ==[4*i for i in (17,21,22,23,25,26,32)]

def clocks():
    # The first Timer0 edge can be 1..64 cycles away. The flag is
    # visible one timer tick after equality. Compare is not re-cleared
    # in the old-distance 0 and 1 cases.
    cold=0
    for now,old in product(range(256),repeat=2):
        delta=(old-now)&255
        word=old if delta<2 else (now+2)&255
        ticks=(word-now)&255
        if delta>=2:assert ticks==2 and ticks*64-63>=65
        cold=max(cold,(ticks+1)*64)
    assert cold==192
    warm=0
    for interval,phase in product(range(36,41),range(64)):
        warm=max(warm,(interval+2)*64-phase)
    assert warm==2688 and warm-256==2432
    # At 16 MHz, the bound for all cold starts and the retained
    # tail condition both leave more than one CPU clock before POP r3.
    assert cold<=256<279
    return cold,warm

def cases():
    host=Path(__file__).with_name('reloc_lower_resume.py')
    assert sha256(host.read_bytes()).hexdigest()=='1aeb1ab0a34f7dc8b09113a580a1806841f9e7d6026859590a99ec6b21c14e19'
    cases=Counter()
    for period,dist,armed,offset,mesh,delay,later in product(
            range(36,41),range(3),(False,True),(13,25,100,180),(-8,9),(1,3),(False,True)):
        # Only cuts==0. A simulated rejected compare masks its timer.
        if not armed:cases['first disabled']+=1
        elif later:cases['second disabled']+=1
        else:cases['active only']+=1
    assert cases=={'first disabled':480,'second disabled':240,'active only':240}
    return cases

def run(fw,dump,oa,on,fa,fn):
    p.drain.source_check(fw,fa)
    p.head.archive_pair(dump,(oa,on),(fa,fn))
    for f in (fa,fn):
        with ZipFile(f) as z,TemporaryDirectory() as tmp:
            image=Path(tmp)/'X44.elf'
            image.write_bytes(z.read('RF2000-X44/build/Repetier.ino.elf'))
            d=p.reg.parse(subprocess.check_output([dump,'-zCd',image],text=True))
        p.chain(d);tick.handoff(d);tick.target(d)
        costs=path(d)
        arm(d);direction(d)
        print('lower bound',costs,sum(costs),'timer',clocks(),'IRQ paths',gates(d))
        for test,pc,value in [
               (path,0x11390,(4,'call','; 0xe826')),
               (path,0xf12a,(2,'cli','')),
               (path,0xf14e,(2,'cli','')),
               (arm,0x182c2,(2,'ldi','r24, 0x07')),
               (arm,0x18306,(2,'ori','r19, 0x00')),
               (arm,0x2b32c,(2,'subi','r24, 0xFD')),
               (gates,0x2bffc,(2,'andi','r24, 0xFF')),
               (direction,0x2c018,(2,'cli','')),
               (direction,0x2b33e,(4,'lds','r24, 0x0A4C')),
               (direction,0x2b366,(2,'sbi','0x02, 6'))]:
            bad=dict(d);bad[pc]=value
            try:test(bad)
            except AssertionError:continue
            raise RuntimeError('unexpected pass',hex(pc))
    print(cases())
    print('negative controls 20 releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
