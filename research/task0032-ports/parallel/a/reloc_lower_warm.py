"""X44. Earliest regular M400 revocation after a running E pulse.
Same six inputs as reloc_lower_dir. No hardware or release claim.
"""
from functools import cache
from heapq import heappop, heappush
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from edge_floor import clocks as base_clocks
import reloc_lower_dir as cold


def clocks(d,pc,dst):
    if d[pc][1] in ('clt','set','clc','sec','bset','bclr'):return 1
    if d[pc][1] in ('muls','mulsu'):return 2
    return base_clocks(d,pc,dst)

# Count only these function bodies. Other direct calls cost just the call
# instruction. An indirect transfer ends a sub-bound at zero extra cost.
HELPERS={
    0x2e1ae,0x18346,0x1830e,0x1047c,0x2c9fa,0x2cc84,0x2b69e,
    0x2b692,0x1c96a,0xeb88,0x1d3be,0x1c814,0xea0e,0xf2b2,
    0xc216,0xc2d4,0xc686,0xc2fa,0xc694,0xc818,0xc28c,
    0xe83e,0x2cad0,0x2c9ca,0xe826,0x104fc,0x1001c,0x19b52,0x1b610,
}
# Processing, queue empty, settled Z at first drain, h=1, p=0 before
# setLeadSteps(0), enabled timer, no pause or emergency. Other branches
# are free even where the cheapest choices are mutually inconsistent.
CHOICE={
    0x114b2:0x114b6,0x114ba:0x114be,0x114c4:0x114ca,0x114cc:0x11506,
    0x1150a:0x1150e,0x1831c:0x1831e,0x1833e:0x18344,0x1835e:0x18362,
    0x18368:0x1836a,0x1836e:0x18370,0x1837c:0x1837e,0x114d6:0x114e0,
    0x114e0:0x114e4,0x114f2:0x114f4,0x114f8:0x114fc,0x11498:0x1149c,
    0x112d2:0x112e8,0x11314:0x11316,0x11320:0x11324,0x1133c:0x1133e,
    0x1138c:0x11390,0x11398:0x1139c,0x113aa:0x113ae,0x113c0:0x113c4,
    0x11412:0x11416,0x11422:0x11426,0x1143a:0x1143e,
    0xebd0:0xebd4,0xebda:0xebde,0xf0ca:0xf0cc,
}

def next_pc(d,pc):
    w,op,arg=d[pc]
    fall=pc+w
    if op in ('jmp','rjmp'):return [cold.target(arg)]
    if op.startswith('br') and op!='break':return [fall,cold.target(arg)]
    if op in ('sbrc','sbrs','sbic','sbis','cpse'):return [fall,fall+d[fall][0]]
    return [fall]

def distances(d):
    # Exclusive end. For an ordinary function include RET and follow tail
    # jumps. Depth truncation can only decrease the time we charge.
    @cache
    def shortest(start,end=-1,depth=7):
        todo=[(0,start)]
        seen=set()
        while todo:
            t,pc=heappop(todo)
            if pc==end:return t
            if pc==-1 or pc in seen:continue
            seen.add(pc)
            w,op,arg=d[pc]
            if op in ('ret','reti'):
                heappush(todo,(t+clocks(d,pc,-1),-1))
                continue
            if op in ('icall','eicall','eijmp','ijmp','break','sleep') or op.startswith('.'):
                heappush(todo,(t,-1))
                continue
            if op in ('call','rcall'):
                dest=cold.target(arg)
                if dest in HELPERS and depth and dest!=pc+w:
                    t+=shortest(dest,-1,depth-1)
            for dst in next_pc(d,pc):
                if pc in CHOICE and CHOICE[pc]!=dst:continue
                heappush(todo,(t+clocks(d,pc,dst),dst))
        raise AssertionError((hex(start),hex(end)))
    return shortest

def bound(d):
    for pc,dst in CHOICE.items():
        paths=next_pc(d,pc)
        assert len(paths)==2 and dst in paths,hex(pc)
    for pc,dst in [(0x114b6,0x2e1ae),(0x1150e,0x18346),(0x1834e,0x1830e),
            (0x11500,0x112ba),(0x11390,0xeb96),(0xee68,0x1d3be),(0xed96,0x1d3be),
            (0x1d3f4,0x1c814),(0x1d402,0x1c814),(0x1d468,0xea0e),
            (0x1d4be,0xea0e),(0x1d4ce,0xea0e),(0x1149c,0x1cd96)]:
        cold.call(d,pc,dst)
    for pc,text in [(0x2b28e,'reti'),(0x114a8,'cli'),(0x114fc,'ldi r24, 0x01'),
            (0x114fe,'ldi r25, 0x00'),(0x11494,'lds r24, 0x0AAA'),
            (0x11498,'cpse r24, r1'),(0x1cd96,'lds r24, 0x0AAA'),
            (0x1cd9a,'subi r24, 0x01'),(0x1cd9c,'cpi r24, 0x06')]:
        cold.require(d,pc,text)
    cold.jump(d,0x11504,'rjmp',0x11494)
    cold.jump(d,0x2b214,'rjmp',0x2b26a)
    m=distances(d)
    # Separate calls with explicit gates. The body of 112ba and eb96
    # is charged once below, never in the caller's subtotal.
    assert not {0x112ba,0xeb96}&HELPERS
    pieces=[
        m(0x2b2fa),m(0x114a8,0x11512),m(0x11512,0x11504),
        m(0x112ba,0x11394),m(0x11394),m(0x11504,0x1149c)]
    def through(site):
        return m(0xeb96,site)+m(site,0xf120)+m(0xf120)
    calc=[through(site) for site in (0xee68,0xed96,0xf074)]
    total=[sum(pieces)+t for t in calc]
    assert [m(0x1c814),m(0xea0e),m(0x1d3be)]==[265,133,1150]
    assert pieces==[47,126,55,332,584,6] and calc==[1606,1599,251]
    assert total==[2756,2749,1401]
    return pieces,calc,total

def protected(d):
    # The last pulse cannot be inserted between the wait CLI and
    # setLeadSteps. needsCMPwait saves an already masked SREG and
    # correctionSettledLocked returns on equality of actual and target.
    for pc,text in [(0x2b2ca,'cbi 0x02, 4'),(0x2b302,'cpi r20, 0xFF'),
                    (0x2b314,'sub r20, r24'),(0x2e1b0,'in r28, 0x3f'),
                    (0x2e1b2,'cli'),(0x2e1d6,'out 0x3f, r28'),
                    (0x1e5de,'ldi r24, 0x00'),(0x1e5e0,'ret'),
                    (0x1831a,'sbc r21, r19'),(0x1833e,'sbrs r22, 1')]:
        cold.require(d,pc,text)
    cold.call(d,0x2e1d2,0x1e59c)
    cold.jump(d,0x1e5c4,'breq',0x1e5de)
    cold.jump(d,0x2b2e4,'brne',0x2b2fe)
    cold.jump(d,0x2b30a,'brcs',0x2b314)
    for i in range(4):
        cold.require(d,0x2b2cc+i*4,f'lds r{20+i}, 0x{0xa42+i:04X}')
        cold.require(d,0x2b31c+i*4,f'sts 0x{0xa46+i:04X}, r{20+i}')
    for a,b,extra,calls,outs in [
          (0x114a8,0x11512,{},[0x114b6,0x1150e],[]),
          (0x2e1ae,0x2e1da,{},[0x2e1d2],[0x2e1d6]),
          (0x1e59c,0x1e5e0,{0x1e5c4:0x1e5de},[],[]),
          (0x18346,0x18384,{},[0x1834e],[]),
          (0x1830e,0x18344,{},[],[])]:
        g=cold.segment(d,a,b,{pc:n for pc,n in {**CHOICE,**extra}.items()
                             if a<=pc<b and not 0x114d2<=pc<0x11506})
        assert sorted(i for i in g if d[i][1] in ('sei','call','rcall'))==calls
        assert sorted(i for i in g if d[i][1]=='out')==outs

def run(fw,dump,oa,on,fa,fn):
    p=cold.p
    p.drain.source_check(fw,fa)
    p.head.archive_pair(dump,(oa,on),(fa,fn))
    for f in (fa,fn):
        with ZipFile(f) as z,TemporaryDirectory() as tmp:
            image=Path(tmp)/'X44.elf'
            image.write_bytes(z.read('RF2000-X44/build/Repetier.ino.elf'))
            d=p.reg.parse(subprocess.check_output([dump,'-zCd',image],text=True))
        p.chain(d);cold.tick.handoff(d);cold.tick.target(d)
        cold.path(d);cold.arm(d);cold.gates(d);cold.direction(d)
        protected(d)
        pieces,calc,total=bound(d)
        _,last=cold.clocks()
        assert min(total[:2])-last==61
        # The same opening suffices without the mesh call if enough
        # time is already known between RETI and the first wait CLI.
        assert last+1-total[2]==1288
        print(f.name,'pieces',pieces,'calc',calc,'total',total,'latest',last)
        for test,pc,value in [
               (protected,0x2e1d6,(2,'sei','')),
               (protected,0x2b302,(2,'cpi','r20, 0x20')),
               (protected,0x1833e,(2,'sbrc','r22, 1')),
               (bound,0x2b28e,(2,'ret','')),
               (bound,0x114fc,(2,'ldi','r24, 0x00')),
               (bound,0x1cd96,(2,'cli','')),
               (bound,0xee68,(4,'call','; 0xe826')),
               (bound,0xed96,(4,'call','; 0xe826')),
               (bound,0x1d402,(4,'call','; 0xea0e')),
               (bound,0x2b26c,(2,'nop',''))]:
            bad=dict(d);bad[pc]=value
            try:test(bad)
            except AssertionError:continue
            raise RuntimeError('unexpected pass',hex(pc))
    print('negative controls 20 releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
