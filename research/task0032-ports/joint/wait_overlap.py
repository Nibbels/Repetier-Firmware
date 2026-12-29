"""X44 functional regression for back-to-back input during prepared Z and E steps."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_erx as erx

g,pair = erx.g,erx.pair


def classify(read,offset,peripheral_first):
    """Check separately the two-slot deadline and the next detected start."""
    assert type(peripheral_first) is bool and 1<=offset<=84
    third = offset+2*640
    fourth_start = third+640-608
    if read<third:
        return 'strict'
    if read<fourth_start or read==fourth_start and not peripheral_first:
        return 'retained'
    return 'dropped'


def simulate(inputs,timer,rx,tx,before,order):
    _,img,ins,irq,edge = inputs
    positions = dict(strict=[],retained=[],dropped=[])
    digest = sha256()
    def stream(events):
        start,end,_ = events[-1]
        return rx([*events,(start+640,end+640,0x34)],peripheral_first=order)
    first = tx+611+392+33+(0 if before else 231+2)
    for offset in range(1,tx+1):
        cpu = erx.Active(img)
        paths,row = cpu.serve(timer,stream,'step',before,offset,duration=tx)
        view = SimpleNamespace(**(vars(cpu)|dict(cy=cpu.start_tx+tx+611)))
        g.wait_train.verify_tx(view,ins,irq,edge)
        for path in paths:
            for (p,t),(q,u) in zip(path,path[1:]):
                assert u-t==edge(ins,irq['cost'],irq['target'],(p,),(q,))
        wire = cpu.rx
        assert wire.reads[0]['readComplete']==640+first and row['reads'][0]==first
        assert not wire.pending and wire.shift is None and wire.pending_read is None
        assert wire.max_fifo==2 and wire.frames[3]['complete']>640+row['end']
        assert wire.frames[3]['start']<=640+row['end']
        kind = classify(first,offset,order)
        loss = kind=='dropped'
        n = 2 if loss else 3
        assert wire.dropped==([(wire.frames[3]['start'],2)] if loss else [])
        assert wire.dor is loss and [r['id'] for r in wire.reads]==list(range(n))
        assert not any(r['status'] for r in wire.reads)
        assert tuple(cpu.mem[0x526:0x526+n])==g.THREE[:n] and cpu.get(0x626)==n
        assert wire.max_shift_hold==max(0,min(32,first-offset-1280))
        assert row['end']==tx+611+392+231+n*(2+82)
        positions[kind].append(offset)
        proof = [offset,paths,cpu.trace,cpu.tx_trace,cpu.prior_trace,cpu.edges,
                 row,wire.reads,wire.dropped,wire.dor,wire.max_shift_hold]
        digest.update(json.dumps(proof,sort_keys=True,separators=(',',':')).encode()+b'\n')
        digest.update(bytes(cpu.r)+bytes(cpu.mem))
    return dict(firstRead=first,positions=positions,trace=digest.hexdigest())


def evaluate(root,inputs):
    erx.early.e.evaluate(root,inputs)
    path = root/'tools/task0032/avr_peripherals.py'
    g.base.verify(path,g.wait_window.c.TIMER)
    timer = runpy.run_path(str(path))['NormalTimer']
    rx = g.receiver(root)
    rows = {}
    for tx in (74,84):
        for before in (0,1):
            for order in (False,True):
                row = simulate(inputs,timer,rx,tx,before,order)
                lost = tx-44+int(order) if before==0 else 0
                assert row['positions']['dropped']==list(range(1,lost+1))
                assert row['positions']['strict']==list(range(1 if before else tx-10,tx+1))
                rows[f'{tx}-before-RX{1+before}-'+('event' if order else 'read')] = row
    return rows


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert sum(len(v) for row in first.values() for v in row['positions'].values())==632
    assert {0xe438,0xec26,0x29f80,0xe7b2,0xd8cc,0xda80}.issubset(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                prepared=True,conditional=True,firstGapOnly=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
