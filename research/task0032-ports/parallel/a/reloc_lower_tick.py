"""Both X44 images, ordinary Lower -> next publication or Timer5 compare.
Same inputs as reloc_drain_progress. No unconditional schedulability claim.
"""
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import networkx as nx
import reloc_drain_lower as lower

p=lower.progress
reg=p.reg
require=lower.require
call=lower.call
segment=lower.segment
stores=p.head.stores
TAKE=0x2b692
TICK=0x2b78e
CALC=0xeb96
LOAD=0xf074
PUBLISH=0xf120
FRAME=4096


def mandatory(g,start,end,pins):
    dominators=nx.immediate_dominators(g,start)
    path=[end]
    while path[-1]!=start:path.append(dominators[path[-1]])
    assert [pc for pc in reversed(path) if pc in pins]==list(pins)


def check_b(d):
    assert stores(d,0x201)=={0x2b76c,0x2b788}
    assert stores(d,0x505)=={0x2b77c}
    assert stores(d,0x504)=={0x2b698,TICK}
    g=segment(d,4*22,0x2b766,{})
    mandatory(g,4*22,0x2b766,[0x2b70a,0x2b760,0x2b762,0x2b764])
    for pc,text in [(0x2b760,'in r24, 0x28'),(0x2b762,'subi r24, 0xC0'),
                    (0x2b764,'out 0x28, r24'),(0x2b766,'lds r24, 0x0201'),
                    (0x2b76a,'subi r24, 0x01'),(0x2b76c,'sts 0x0201, r24'),
                    (0x2b770,'cpse r24, r1'),(0x2b774,'lds r24, 0x0505'),
                    (0x2b778,'ldi r25, 0x01'),(0x2b77a,'eor r24, r25'),
                    (0x2b77c,'sts 0x0505, r24'),(0x2b780,'and r24, r24'),
                    (0x2b786,'ldi r24, 0x3F'),(0x2b81a,'ldi r24, 0x3E'),
                    (0x2b788,'sts 0x0201, r24'),(0x2b78c,'ldi r24, 0x01'),
                    (TICK,'sts 0x0504, r24')]:
        require(d,pc,text)
    assert d[0x2b782][1]=='brne' and lower.target(d[0x2b782][2])==0x2b786
    for pc,dst in [(0x2b772,0x2b796),(0x2b784,0x2b81a),(0x2b81c,0x2b788)]:
        assert d[pc][1]=='rjmp' and lower.target(d[pc][2])==dst
    pulse=segment(d,0x2b766,0x2b796,{0x2b770:0x2b774})
    mandatory(pulse,0x2b766,0x2b796,[0x2b76c,0x2b77c,0x2b782,0x2b788,TICK])
    assert TICK not in segment(d,0x2b766,0x2b796,{0x2b770:0x2b772})
    assert not reg.walk(d,[0x2b796])&{0x2b766,0x2b76c,0x2b788,TICK}
    return len(g),len(pulse)


def handoff(d):
    # All direct entry sites for taking CMP and feeding the renewal chain.
    # This proof is restricted to regular PUMP calls, cf. progress.SKIP.
    groups={TAKE:{0x639e,0x104a8,0x11336,0x1dd18},
            p.TEMP:{0x6382,0x104b6,0x1139c,0x1dd00,0x1e5f2},
            reg.R:{0xe834},p.WDR:{0xb9b4,reg.WATCH}}
    sites={k:set() for k in groups}
    for pc,(_,op,arg) in d.items():
        if op in ('call','jmp','rjmp','rcall'):
            match=re.search(r';\s*0x([a-f0-9]+)',arg)
            if match and int(match[1],16) in sites:sites[int(match[1],16)].add(pc)
    assert sites==groups,sites
    regular=reg.walk(d,[p.PUMP],set(p.SKIP))
    assert regular&set.union(*groups.values())=={0x11336,p.SERVICE,p.CALL,reg.WATCH}
    assert reg.walk(d,reg.IRQ)&{TAKE,p.WRITE,p.TEMP,CALC}==set()
    assert not reg.walk(d,[0x1133a],set(p.SKIP))&{TAKE,p.PUMP}
    # A previous read of zero must not clear an interrupt's store.
    for pc,text in [(TAKE,'lds r24, 0x0504'),(0x2b696,'cpse r24, r1'),
                    (0x2b698,'sts 0x0504, r1'),(0x1133a,'and r24, r24')]:
        require(d,pc,text)
    assert d[0x2b69c][1]=='ret'
    assert d[0x1133c][1]=='breq' and lower.target(d[0x1133c][2])==0x11394
    call(d,0x11336,TAKE);call(d,0x11390,CALC)
    # Force nonterminal results. All other UI and thermal branches remain.
    pick={0x112d2:0x112e8,0x11320:0x11324,0x11398:p.SERVICE}
    g=segment(d,p.PUMP,p.SERVICE,{**pick,0x1133c:0x1133e,0x1138c:0x11390})
    mandatory(g,p.PUMP,p.SERVICE,[0x11336,0x1133a,0x1133c,0x11388,0x11390,0x11394])
    no=segment(d,p.PUMP,p.SERVICE,{**pick,0x1133c:0x11394})
    mandatory(no,p.PUMP,p.SERVICE,[0x11336,0x1133a,0x1133c,0x11394])
    assert 0x11390 not in no
    assert not reg.walk(d,[0x1133a],set(p.SKIP)|{p.SERVICE})&{p.WRITE,p.WDR}
    return len(g),len(no)


def target(d):
    call(d,0xebd4,0x1c96a)
    for pc,op in [(0xebd0,'brne'),(0xebda,'brne'),(0xf0ca,'breq'),
                  (0xf0fe,'brne'),(0xf118,'brne')]:
        assert d[pc][1]==op
    for pc,text in [(0xebca,'lds r24, 0x0490'),(0xebce,'and r24, r24'),
                    (0xebd8,'and r24, r24'),(0xf0c2,'cli'),
                    (0xf0c4,'lds r19, 0x0490'),(0xf0c8,'and r19, r19'),
                    (0xf0cc,'movw r14, r10'),(0xf0ce,'movw r12, r8'),
                    (0xf0f8,'lds r24, 0x0444'),(0xf0fc,'cpi r24, 0x01'),
                    (0xf11a,'ldi r24, 0x02'),(0xf11c,'sts 0x0444, r24'),
                    (PUBLISH,'out 0x3f, r18')]:
        require(d,pc,text)
    # Keep both the flat fallback and all interpolation paths.
    front=segment(d,CALC,LOAD,{0xebd0:0xebd4,0xebda:0xebde})
    mandatory(front,CALC,LOAD,[0xebca,0xebd0,0xebd4,0xebda,0xebde,0xebe4])
    assert {0xebe8,0xf1e2}<=set(front)
    both=segment(d,LOAD,PUBLISH,{0xf0ca:0xf0cc})
    mandatory(both,LOAD,PUBLISH,[0xf080,0xf0c2,0xf0c4,0xf0ca,0xf0d8,0xf0e4,0xf0e8,0xf0f4,0xf0f8])
    matched=segment(d,LOAD,PUBLISH,{0xf0ca:0xf0cc,0xf0fe:0xf100,0xf118:0xf11a})
    mandatory(matched,LOAD,PUBLISH,[0xf0f8,0xf100,0xf110,0xf118,0xf11c])
    for i in range(4):
        require(d,LOAD+4*i,f'lds r{8+i}, 0x{0x90b+i:04X}')
        require(d,0xf0d0+2*i,('adc' if i else 'add')+f' r{12+i}, r{4+i}')
        require(d,0xf0d8+4*i,f'sts 0x{0x472+i:04X}, r{12+i}')
        require(d,0xf0e8+4*i,f'sts 0x{0x7e2+i:04X}, r{22+i}')
        require(d,0xf100+4*i,f'lds r{24+i}, 0x{0x445+i:04X}')
        require(d,0xf110+2*i,('cpc' if i else 'cp')+f' r{8+i}, r{24+i}')
    for pc in nx.descendants(both,0xf0c2)-{PUBLISH}:
        assert d[pc][1] not in ('sei','call','rcall','out')
    assert not reg.walk(d,[CALC])&{p.WRITE,p.SERVICE,TAKE}
    return len(front),len(both)


def clocks():
    # Examine each countdown/phase pair and every integer delay to
    # the next B. The B that posts the bit finishes before its successor.
    upper=0
    for initial in range(1,64):
        for long in (0,1):
            count=initial
            for event in range(1,initial+1):
                count-=1
                if count==0:
                    long^=1;count=62+long
                    assert event==initial
            for lag in range(1,FRAME+1):
                upper=max(upper,lag+(initial-1)*FRAME+FRAME)
    assert upper==64*FRAME
    # First post-reset SET occurs before LDS, between LDS and conditional
    # clear, after clear or just before the eligible temperature service.
    # Initial one denotes an earlier pending tick. Further SETs are
    # idempotent and can only bring the next positive read forward.
    misses=0
    for old in (0,1):
        for phase in range(4):
            bit=old
            if phase==0:bit=1
            sampled=bit
            if phase==1:bit=1
            if sampled:bit=0
            if phase==2:bit=1
            if sampled:continue  # publication dominates the service
            if phase==3:bit=1
            assert bit
            misses+=1
    assert misses==3
    p.clocks()
    return upper,p.G,upper+p.G


def run(fw,dump,oa,on,fa,fn):
    p.drain.source_check(fw,fa)
    p.head.archive_pair(dump,(oa,on),(fa,fn))
    for f in (fa,fn):
        with ZipFile(f) as z,TemporaryDirectory() as tmp:
            image=Path(tmp)/'X44.elf'
            image.write_bytes(z.read('RF2000-X44/build/Repetier.ino.elf'))
            data=subprocess.check_output([dump,'-s','-j','.data',image],text=True)
            assert re.search(r'^\s*800200 [0-9a-f]{2}3e',data,re.M)
            d=reg.parse(subprocess.check_output([dump,'-zCd',image],text=True))
        p.timer(d);p.chain(d);lower.proof(d)
        print('B entry/set, pump taken/empty, calculation before/after offset',check_b(d),handoff(d),target(d))
        for test,site,wrong in [
            (check_b,0x2b786,(2,'ldi','r24, 0x40')),
            (check_b,TICK,(4,'sts','0x0504, r1')),
            (handoff,0x2b696,(2,'cpse','r1, r1')),
            (handoff,0x1133c,(2,'brne','; 0x11394')),
            (handoff,0x11390,(4,'call','; 0xe826')),
            (target,0xebde,(4,'jmp','; 0xf074')),
            (target,0xf0c2,(2,'sei','')),
            (target,0xf0e4,(4,'sts','0x0475, r14')),
            (target,0xf11a,(2,'ldi','r24, 0x01'))]:
            bad=dict(d);bad[site]=wrong
            try:test(bad)
            except AssertionError:continue
            raise AssertionError(hex(site))
    print('B deadline, two Timer5 horizons, total',clocks())
    print('negative controls 18 releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
