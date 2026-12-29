"""X44: can the numbered ACK shift and five-slot start coexist after a foreground return?"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import runpy
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_ack as ack, wait_packet as packet, wait_eprev as prev

g,pair,pkt = ack.g,ack.pair,packet.pkt
B = (192+1-213)*64
START = 40+114-640
TX = START-42
FRAME = 640
RETURNS = range(-1659,-1459)


def bounds(x,r,gap=5,*,start=START):
    """The two exact release alternatives of the non-idling sender."""
    if type(x) is not int or not 1<=x<=74 or not 1<=gap<=14:
        raise ValueError('Expected a normal TX offset and a positive service gap')
    # S is the beginning of N21. D is the latest ACK16-LF end.
    s = start+x
    d = s-FRAME
    # If TX loses the first three opportunities to successful RX handlers.
    third = r+3*gap+2*82
    oldest = third-2*FRAME
    # If D controls release, LF must have been supplied by this TX selection.
    lower,upper = d-2*FRAME-42,d-FRAME-42
    # If N20 controls release, fourth is at latest its penultimate byte.
    penultimate = s-FRAME
    fourth_start = penultimate-608
    common = d<start and d-FRAME<r and third<min(B,start-42)
    return dict(third=third,oldest=oldest,lf=[lower,upper],fourth=fourth_start,
                ready=d-FRAME,common=common,
                credit=common and oldest<lower<=upper<r,
                adjacent=common and third<penultimate and fourth_start<r)


def exhaustive():
    assert (B,START,TX)==(-1280,-486,-528)
    assert pkt.plan(74,1)['shift']==114
    rows = []
    for x in range(1,75):
        assert pkt.credit(x)==(START+x-FRAME-40,FRAME-x)
        for r in RETURNS:
            row = bounds(x,r)
            assert row['credit'] and row['adjacent']
            rows.append(row)
    assert not bounds(74,RETURNS.start-1)['adjacent']
    assert not bounds(1,RETURNS.stop)['common']
    assert all(bounds(x,r,14)['credit'] and bounds(x,r,14)['adjacent']
               for x in (1,74) for r in (-1555,-1488))
    return dict(pairs=len(rows),latestThird=max(z['third'] for z in rows),
                latestOldest=max(z['oldest'] for z in rows),latestReady=max(z['ready'] for z in rows),
                lfRange=[min(z['lf'][0] for z in rows),max(z['lf'][1] for z in rows)],
                latestFourth=max(z['fourth'] for z in rows))


class Hotend(ack.Controller):
    channels = 1

    def setup(self,history):
        super().setup(history)
        self.put(0x71,2)
        self.put(0x4fe,1)
        self.put(0x7ed,0)
        self.put(0x45c,0,2)
        self.put(0x880,107*4,2)
        self.mem[0x2be+10:0x2be+14] = struct.pack('<f',210)
        self.mem[0x358+10:0x358+14] = struct.pack('<f',0)
        if history!='first':
            self.mem[0x2be+46:0x2be+50] = struct.pack('<f',190)


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    path = root/'tools/task0032/avr_peripherals.py'
    g.base.verify(path,g.wait_window.c.TIMER)
    device = runpy.run_path(str(path))['NormalTimer']
    def reprice(trace):
        for (p,t),(q,u) in zip(trace,trace[1:]):
            assert u-t==edge(ins,irq['cost'],irq['target'],(p,),(q,))
    # For adjacent packets the last three bytes of N20 before its
    # penultimate byte cannot all remain unread until the chosen return.
    # Replay the latest possible fourth start on a real model FIFO.
    receiver = g.receiver(root)
    origin = 4096
    for x in range(1,75):
        last = origin+START+x
        frames = [(last-i*FRAME-608,last-i*FRAME,b)
                  for i,b in zip(range(4,-1,-1),packet.QUEUED[-5:],strict=True)]
        for order in (False,True):
            wire = receiver(frames,peripheral_first=order)
            wire.advance(origin+RETURNS.start)
            assert wire.dropped==[(origin+bounds(x,RETURNS.start)['fourth'],2)]
            assert wire.dor and len(wire.fifo)==2
    for direction in (-1,1):
        trace,row = prev.Pulse(img).replay(device,185,225,direction=direction)
        reprice(trace)
        assert row['reti']==-1496 and row['nextFlag']==832
    # From the programmed compare value and the observed sample-to-RETI
    # delay. Enlarge both ends to allow the adjacent tick at the read.
    first_sample = (225-37-213)*64
    ends = [first_sample+delta+231-184 for delta in (-1,64)]
    assert ends==[-1554,-1489] and all(x in RETURNS for x in ends)
    assert -1555<=ends[0]<=ends[1]<=-1488
    results = []
    for cls in (Hotend,ack.Controller):
        for history in ('first','steady','slope'):
            c = cls(img)
            trace = c.profile(history)
            reprice([(p,t) for p,t,f in trace])
            choices = set(ack.eligible(img,trace))
            for ch,cli in enumerate(c.starts):
                start = cli-40
                points = [(p,t) for p,t,f in trace if start+RETURNS.start<=t<=cli]
                assert points[0][1]<=start+RETURNS.start+4
                assert points[-1]==(g.CLI,cli) and (g.BEGIN,start) in points
                assert all(t in choices for _,t in points)
                gap = max(u-t for (_,t),(_,u) in zip(points,points[1:]))
                assert gap==5
                results.append(dict(channel=ch,channels=cls.channels,history=history,
                                    own=cli,count=len(points),gap=gap,duty=c.callsizes[ch][1],
                                    suffix=sha256(json.dumps(points).encode()).hexdigest()))
    return dict(paths=results,previous=row,range=ends)


def check(root,*paths,jobs=4):
    proof = exhaustive()
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {ack.START,ack.INIT,g.BEGIN,g.CLI,0xda80,0xd996,0xd99a,0xda16}<=set(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                proof=proof,conditional=True,prepared=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
