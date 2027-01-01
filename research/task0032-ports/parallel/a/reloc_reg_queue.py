"""X44 #3007/#1443. Controller before watchdog service and all seven IRQs.
Arguments: avr-objdump, Arduino zip, Native zip, C's current_reg.md.
"""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import reloc_resume as ref

R=0x3516a
WATCH=0x3543c
IRQ=[4*k for k in (17,21,22,23,25,26,32)]
STORES={0x1697:{0xbbdc,0x151ba,0x30e30,0x31eaa},
        0x16f4:{0xbbe8,0x2cc58,0x2d914,0x2db14},
        0x0672:{0x33a54,0x33ac8,0x33b1e}}


def parse(src):
    d={}
    for line in src.splitlines():
        m=re.match(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*([a-z0-9.]+)\s*(.*)',line)
        if m:
            pc=int(m[1],16)
            assert pc not in d
            d[pc]=len(bytes.fromhex(m[2])),m[3],m[4]
    return d


def walk(d,starts,block=()):
    # Overapproximate every direct call by including its target AND
    # continuation. No speculative continuation of an indirect jump.
    todo=list(starts)
    seen=set()
    while todo:
        pc=todo.pop()
        if pc in seen or pc in block:continue
        seen.add(pc)
        w,op,args=d[pc]
        assert w in (2,4) and not op.startswith('.')
        assert op not in ('ijmp','eijmp','icall','eicall','sleep','break')
        if op in ('ret','reti'):continue
        if op in ('call','jmp','rcall','rjmp') or op.startswith('br'):
            t=re.search(r';\s*0x([a-f0-9]+)',args)
            assert t
            todo.append(int(t[1],16))
            if op in ('rjmp','jmp'):continue
        if op in ('sbic','sbis','sbrc','sbrs','cpse'):
            todo.append(pc+w+d[pc+w][0])
        todo.append(pc+w)
    return seen


def check(d):
    assert d[WATCH][1]=='call' and d[WATCH][2].startswith('0x2c794')
    assert all(d[p][1]=='cli' for p in (0x2bcb0,0x2c07a,0x2c49e))
    assert d[0x151b8][2].startswith('r25, 0xFF') and d[0x31ea8][2].startswith('r24, 0x01')
    for address,stores in STORES.items():
        assert {k for k,(_,op,ad) in d.items() if op=='sts' and
                int(ad.split(',')[0],16)==address}==stores
    regs=walk(d,[R],{WATCH})
    irqs=walk(d,IRQ)
    assert {0x2bcb0,0x3543a}<=regs and {0x2c07a,0x2c49e,0x3396a}<=irqs
    all_stores=set.union(*STORES.values())
    assert regs&all_stores=={0x30e30} and irqs&all_stores=={0x31eaa}
    assert d[0x30e30][2].startswith('0x1697, r1')
    assert not (regs|irqs)&{0x1f410,0x28968,0x2dbf4}
    assert (len(regs),len(irqs),len(regs&irqs))==(4584,8646,407)
    # Admitting any publisher at controller entry destroys the exclusion.
    for target in (0x151ba,0x2db14,0x33a54,0x33ac8):
        changed=dict(d)
        changed[R]=(4,'jmp','; '+hex(target))
        assert target in walk(changed,[R],{WATCH,target+4})
    print('reachable',len(regs),len(irqs),'common',len(regs&irqs))


def run(dump,a,n,table):
    assert sha256(dump.read_bytes()).hexdigest()=='13c4ffa412cee486da9b4a55293e5db5800f1f3984b277165de98e3120b977a2'
    for path,pin in zip((a,n),ref.FINAL,strict=True):
        assert sha256(path.read_bytes()).hexdigest()==pin
        with TemporaryDirectory() as tmp,ZipFile(path) as z:
            p=Path(tmp)/'X44.elf'
            p.write_bytes(z.read('RF2000-X44/build/Repetier.ino.elf'))
            check(parse(subprocess.check_output([dump,'-zCd',p],text=True)))
    assert sha256(table.read_bytes()).hexdigest()=='7671bdab2b3586fd4bc72bf8258d08da61e9893146af91f1effb9465cf8a74fa'
    rows=[s.replace('.','').split(' | ') for s in table.read_text().splitlines() if s.startswith('| ')]
    idle=[row for row in rows if len(row)==8 and row[0].startswith('| 156')]
    assert len(idle)==5
    for row in idle:
        _,r,ack,g,rx,tx,limit,x=row
        assert int(r)>145990040 and int(g)+int(tx)+2==84
        assert int(ack)+5==int(limit.split()[-1][1:])
    assert [int(row[6].split()[0]) for row in idle]==[4,11,17,20,9]
    assert [int(row[2]) for row in idle]==[58,59,58,58,58]
    assert all(g+tx+2==84 for g,tx in ((71,11),(69,13)))
    assert (len(b'ok 59\r\n')+2)*640==5760>4084
    print('five empty histories, new credit >=5760 if ACK wholly unpublished')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
