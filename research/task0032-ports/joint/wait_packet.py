"""X44: repeated hotend grant with the bed off, three queued V2 moves and an E return."""
from argparse import ArgumentParser
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_inflight as pkt, wait_reverse as signed

g,pair = pkt.g,pkt.pair
QUEUED = b''.join(pkt.packets()[3:6])


class Queue(pkt.Arrival,signed.Signed):
    state = 'reverse'
    rx_tail,backlog = 68+3*22,QUEUED
    channel,mask = 0,1
    deadlines = (7000,7000)


def timing(channel,mask):
    if (channel,mask) not in ((0,1),(0,3),(1,3)):
        raise ValueError('Expected positive renewal')
    first = 74+611+g.COSTS[channel][mask]+231+2+33
    tie = first-(3*640-608)
    assert 1<tie<74
    return first,tie


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    assert img.addr('UsbSerial::rx_')==0x526
    assert len(QUEUED)==66 and Queue.rx_tail==134
    assert [int.from_bytes(QUEUED[i+4:i+6],'little') for i in (0,22,44)]==[18,19,20]
    path = root/'tools/task0032/avr_peripherals.py'
    g.base.verify(path,g.wait_window.c.TIMER)
    timer = runpy.run_path(str(path))['NormalTimer']
    rx = g.receiver(root)
    @lru_cache(None)
    def cycles(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    rows = []
    digest = sha256()
    for channel,mask in ((0,1),(0,3),(1,3)):
        first,tie = timing(channel,mask)
        for order in (False,True):
            positions = dict(strict=[],retained=[],dropped=[])
            for x in range(1,75):
                cpu = Queue(img)
                cpu.channel,cpu.mask = channel,mask
                if mask==3:
                    cpu.deadlines = (14400,7000)
                paths,kind = cpu.sequence(timer,rx,74,x,order)
                pkt.check_cost(cpu,paths,cycles)
                assert cpu.reads[0]==first and cpu.get(0x627)==134
                assert cpu.get(0x626)==(203 if kind=='dropped' else 204)
                assert cpu.get(0x7ec+channel)==144 and cpu.get(0x71)==2*mask
                assert cpu.get(0x7ed)==(144 if channel else 91*(mask>>1))
                assert cpu.get(signed.E,2)==0 and cpu.get(signed.E+13,1,True)==-1
                positions[kind].append(x)
                traces = paths+[cpu.lead,cpu.trace,cpu.prior_trace,cpu.tx_trace]
                digest.update(json.dumps([channel,mask,order,x,kind,traces,cpu.edges,cpu.minsp],
                                         separators=(',',':')).encode()+b'\n')
                digest.update(bytes(cpu.r)+bytes(cpu.mem))
            assert positions['dropped']==list(range(1,tie+int(order)))
            assert positions['strict']==list(range(first-1280+1,75))
            rows.append(dict(channel=channel,mask=mask,eventFirst=order,first=first,tie=tie,
                             gap=pkt.credit(tie-1)[1],counts={k:len(v) for k,v in positions.items()}))
    return dict(cases=len(rows)*74,rows=rows,trace=digest.hexdigest())


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {0xe438,0xec26,0x29f80,0xe7b2,0xd8cc,0xda80,pkt.FIRST,pkt.FIRST+2}<=set(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                prepared=True,conditional=True,firstGapOnly=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
