"""X44 #3007/#1443. M400 through an ordinary Processing pump.
Upper foreground gap while Timer5 has not expired, NOT a proof of
non-expiry. Arguments: exact 64cd6eef checkout, objdump, 3006 1442 3007 1443.
"""
import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import reloc_drain_variation as drain
import reloc_reg_head as head
import reloc_watchdog_cost as cost

reg=head.reg
TICK=256
PERIOD=12500
LIVE=(PERIOD+1)*TICK
G=2*LIVE
WRITE=0x2c846
WAIT=0x11458
LOCK=0x114a8
PUMP=0x112ba
CHECK=0x11500
SERVICE=0x1139c
TEMP=0xe826
CALL=0xe834
WDR=0x2c794
# Assumptions of the regular print path. A blocked callee's return
# continuation is STILL walked. No cut at a generic UI/feature pump.
SKIP={0x104a4:'serviceThermalEmergency',0x1e758:'resetFromSerial',
      0x177ca:'renderEmergencyRow',0x3544a:'active thermal emergency ledger',
      0x13844:'executeAction',0x6ea2:'prepareDirectMove',0x28658:'servicePanelJog',
      0x2dbf4:'readFromSerial',0x1b610:'handleScanWorkTasks',
      0x3bbd4:'dispatchPendingMotion',0x24bac:'disableAllSteppersNow',
      0x1b67a:'Calibration::moveZ'}


def timer(d):
    assert head.stores(d,0x128)=={0x6236,WRITE}
    assert head.stores(d,0x129)=={0x6232,0x2c842}
    assert head.stores(d,0x124)=={0x5ab4,0x622a}
    assert head.stores(d,0x125)=={0x5ab0,0x6226}
    assert head.stores(d,0x120)=={0x5aa8,0x5aba,0x621e}
    assert head.stores(d,0x122)=={0x5aac,0x6222}
    assert head.stores(d,0x121)=={0x5aa4,0x5abe,0x621a,0x6240}
    assert head.stores(d,0x73)=={0x5aa0,0x6216}
    assert not head.stores(d,0x3a)
    assert {pc for pc,(_,op,args) in d.items() if op in ('out','sbi','cbi')
            and args.startswith('0x1a,')}=={0x5ab8,0x623c}
    for pc,s in ((0x622e,'ldi r24, 0xD4'),(0x6230,'ldi r25, 0x30'),
                 (0x623e,'ldi r24, 0x04'),(0x6240,'sts 0x0121, r24'),
                 (0x2c81c,'lds r20, 0x0124'),(0x2c820,'lds r21, 0x0125'),
                 (0x2c83a,'sbic 0x1a, 1'),(0x2c83e,'subi r20, 0x2C'),
                 (0x2c840,'sbci r21, 0xCF'),(0x2c842,'sts 0x0129, r21'),
                 (WRITE,'sts 0x0128, r20')):
        assert (d[pc][1]+' '+d[pc][2]).startswith(s),hex(pc)
    assert 0x30d4==PERIOD==65536-0xcf2c
    assert cost.proof(d)==(331,79,25)
    assert WRITE in reg.walk(d,[WDR]) and WRITE not in reg.walk(d,[WRITE+4])


def chain(d):
    for pc,dst in [(0x20c64,WAIT),(0x20c88,0xeb96),(0x20c8c,0x2e1ae),
                   (0x1150e,0x18346),(CHECK,PUMP),(SERVICE,TEMP),
                   (CALL,reg.R),(reg.WATCH,WDR),(0x11416,0x104fc)]:
        assert d[pc][:2]==(4,'call') and d[pc][2].startswith(hex(dst)+'\t')
    assert d[LOCK][1]=='cli' and d[0x11504][1]=='rjmp'
    assert d[0x35440][2].startswith('r24, 0x08C7') and d[0x35446][1]=='brne'
    assert d[0x35448][1]=='rjmp' and '0x35c98' in d[0x35448][2]
    # Prove at most one store between successive tests. Split a CALL
    # at its own PC, the entry of its callee and its return site.
    def walk(pc,*stop):
        return reg.walk(d,[pc],set(SKIP)|set(stop))
    outer=walk(0x20c5c,0x20910,WAIT)
    wait=walk(WAIT,PUMP)
    back=walk(CHECK+4,LOCK)
    assert {0x20c64,0x20c88,0x20c8c}<=outer
    assert {LOCK,0x1150e,CHECK}<=wait
    assert CHECK not in walk(WAIT,LOCK)
    assert CHECK not in back and 0x11494 in back
    assert not (outer|wait|back)&{PUMP,TEMP,WDR,WRITE}
    left=walk(PUMP,SERVICE)
    right=walk(SERVICE+4)
    assert 0x11390 in left and 0x11416 in right
    assert SERVICE in walk(PUMP) and SERVICE not in right
    assert not (left|right)&{TEMP,reg.R,WDR,WRITE}
    assert CALL in walk(TEMP) and CALL not in walk(CALL+4)
    assert not (walk(TEMP,CALL)|walk(CALL+4))&{reg.R,WDR,WRITE}
    assert not (walk(reg.R,reg.WATCH)|walk(reg.WATCH+4))&{WDR,WRITE}
    assert reg.WATCH in walk(reg.R) and reg.WATCH not in walk(reg.WATCH+4)
    irqs=reg.walk(d,reg.IRQ)
    assert not irqs&{WDR,WRITE}
    regular=walk(PUMP)
    assert {0x13ee6,0x1c7b8,0x19b52,0x11416,reg.R,reg.WATCH,WRITE}<=regular
    # A second hidden call from another PC would invalidate the cut.
    def callers(nodes,dst):
        return {p for p in nodes if d[p][1] in ('call','jmp','rcall','rjmp')
                and ('; '+hex(dst)+' ') in d[p][2]}
    assert callers(outer,WAIT)=={0x20c64}
    assert callers(wait,PUMP)=={CHECK}
    assert callers(regular,TEMP)=={SERVICE}
    assert callers(regular,reg.R)=={CALL}
    assert callers(regular,WDR)=={reg.WATCH}
    clock_ctrl={0x5ab8,0x623c}
    for addr in (0x73,0x120,0x121,0x122,0x124,0x125,0x128,0x129):
        clock_ctrl.update(head.stores(d,addr))
    assert (regular|wait|outer|irqs)&clock_ctrl=={0x2c842,WRITE}
    return tuple(map(len,(outer,wait,back,left,right,regular,irqs)))


def clocks():
    for phase in range(256):
        # Even allowing one extra timer tick for compare recognition,
        # counting from the write (later than the sampled TCNT5) is safe.
        assert (PERIOD+1)*256-phase<=LIVE
    for now in range(65536):
        ocr=(now+PERIOD)&65535
        assert (ocr-now)&65535==PERIOD
    assert G==6400512


def run(fw,dump,oa,on,fa,fn):
    drain.source_check(fw,fa)
    head.archive_pair(dump,(oa,on),(fa,fn))
    for f in (fa,fn):
        with ZipFile(f) as z,TemporaryDirectory() as tmp:
            p=Path(tmp)/'X44.elf'
            p.write_bytes(z.read('RF2000-X44/build/Repetier.ino.elf'))
            d=reg.parse(subprocess.check_output([dump,'-zCd',p],text=True))
        timer(d)
        print('outer wait back before after pump IRQ',chain(d))
        for test,pc,ins in [(timer,0x623e,(2,'ldi','r24, 0x05')),
                            (timer,0x2c83e,(2,'subi','r20, 0x2B')),
                            (chain,0x113a0,(2,'rjmp','; 0x1139c')),
                            (chain,0x11504,(2,'rjmp','; 0x11500'))]:
            bad=dict(d);bad[pc]=ins
            try:test(bad)
            except AssertionError:continue
            raise AssertionError(hex(pc))
    clocks()
    print('live horizon',LIVE,'two horizons',G,'negative controls 8 releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
