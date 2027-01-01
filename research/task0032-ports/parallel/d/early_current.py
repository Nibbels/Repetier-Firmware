"""Re-run the same prepared time slice after the ECMP change, on both X44 builds."""
from collections import Counter
from copy import copy
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from parallel.d import current, early_b as replay, first_e


MOVE = 'long StepExecutor::performMove<(unsigned char)1>(PrintLine*)'
START, AFTER, SHIFT = 0x2d1f8, 0x2ddaa, 102
OLD_REPORT = '0e7ddaff17b7adf32eba97b9f92e161f92b36e6eb4e42301191889419310082f'


def original(pc):
    if START <= pc < AFTER-SHIFT:
        raise ValueError('No transfer inside the changed queue executor')
    return pc if pc<START else pc+SHIFT


def sram(img):
    return Counter((re.sub(r'\.lto_priv\.\d+', '.lto_priv', name), addr, img.sizes[name])
                   for name,addr in img.symbols.items() if 0x800000 <= addr < 0x810000)


def mapped(old,new,pc):
    """Compare reached instructions. Only direct transfers may change encoding."""
    p = original(pc)
    width,op,args,_ = new.code[pc]
    if op in ('jmp','call'):
        args = (hex(original(int(args[0],0))),)
    else:
        assert old.flash[p:p+width] == new.flash[pc:pc+width]
    assert old.code[p][:3] == (width,op,args)
    return p


def replay_image(img,ref,hw):
    irq,edge,*devices = hw
    ins = {p:(n,op,','.join(args)+' ; '+c) for p,(n,op,args,c) in img.code.items()}
    img.code = replay.ack.pair.Instructions(img,ref)

    @lru_cache(None)
    def cost(i,j):
        return edge(ins,irq['cost'],irq['target'],(i,),(j,))

    stream = replay.wire()
    for cls in (replay.Trial,replay.Settled):
        for d in (True,False):
            for o in (True,False):
                for g in ((0,) if cls==replay.Settled else (0,26+2*d,27+2*d,28+2*d)):
                    cpu = cls(img)
                    row = cpu.measure((cost,*devices),stream,d,o,g)
                    yield row,cpu


def report(rows,used):
    assert len(rows)==20 and rows[16:]==[rows[16]]*4
    data = dict(prepared=rows[:16],fetched=len(used),settled=rows[16],
                runHistory=False,releaseProof=False)
    assert sha256((json.dumps(data,sort_keys=True)+'\n').encode()).hexdigest()==OLD_REPORT


def check(source,old_path,*images):
    current.bind(images)
    assert sha256(Path(old_path).read_bytes()).hexdigest()==first_e.PINS[0]
    hw = replay.peripherals(Path(source).resolve())
    load = replay.base.cold_boot.linked.Image
    old,a,n = (load(p,first_e.BOARD) for p in (old_path,*images))
    assert old.initial==a.initial==n.initial and sram(old)==sram(a)==sram(n)
    assert all(im.symbols[MOVE]==START for im in (old,a,n))
    assert old.sizes[MOVE] == AFTER-START and a.sizes[MOVE]==n.sizes[MOVE]==AFTER-START-SHIFT
    assert a.symbols==n.symbols
    rows = []
    events = 0
    runs = [replay_image(img,ref,hw) for img,ref in ((old,copy(old)),(a,copy(a)),(n,copy(a)))]
    for (row,prev),(ar,art),(nr,nat) in zip(*runs,strict=True):
        assert row==ar==nr
        assert art.trace==nat.trace
        assert prev.trace==[(original(pc),t) for pc,t in art.trace]
        assert prev.services==[(v,t,c,original(pc)) for v,t,c,pc in art.services]
        assert prev.rx.reads==art.rx.reads==nat.rx.reads
        assert prev.rx.dropped==art.rx.dropped==nat.rx.dropped
        assert prev.adc.reads==art.adc.reads==nat.adc.reads
        assert prev.timer.clears==art.timer.clears==nat.timer.clears
        events += len(prev.trace)
        rows.append(row)
    assert a.code.used==n.code.used
    assert old.code.used=={mapped(old,a,p) for p in a.code.used}
    report(rows,a.code.used)
    return dict(sha=current.CURRENT, equivalent=OLD_REPORT,
                addresses=len(a.code.used), shifted=sum(original(p)!=p for p in a.code.used),
                instructionBoundaries=events, cases=len(rows),
                runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
