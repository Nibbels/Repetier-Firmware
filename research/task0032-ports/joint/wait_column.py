"""X44. When is UDRE already disabled before the heater grant CLI?"""
from argparse import ArgumentParser
from functools import lru_cache
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_chain as chain

ack,pair,tx = chain.ack,chain.pair,chain.g.tx
FRAME,WRITE,TX = chain.FRAME,42,74
MODES = ('wait','mixed')
SPAN = (FRAME-(TX-WRITE),FRAME-TX)
LIMIT = 30


def demand(t,mode):
    """Conditional arrival budgets from a foreground boundary, no live ISR."""
    if type(t) is not int or t<0 or mode not in MODES:
        raise ValueError('Bad prefix or mode')
    mixed = mode=='mixed'
    jobs = ((2+t//3001,1570 if mixed else 1046),
            (1+mixed+t//2470,231),(2+t//4096,691),
            (2+t//16384,85),(4+t//FRAME,82))
    # One longer Timer1 is allowed inside the mixed count.
    return sum(k*c for k,c in jobs)+mixed*146,sum(k for k,c in jobs)


@lru_cache(None,typed=True)
def bound(own,n,mode):
    """The first fixed point suffices. The prefix cannot contain more work."""
    if type(own) is not int or own<0 or type(n) is not int or not 0<=n<=63:
        raise ValueError('Bad foreground duration or TX count')
    base = own+n*TX
    t = base
    while True:
        ticks,calls = demand(t,mode)
        if t==base+ticks:
            return t,calls
        assert t<base+ticks<10000000
        t = base+ticks


def consecutive(points,end,n,mode,missing):
    """Stronger shifter recurrence, for exactly n writes before the CLI.

    With a byte ready by TX RETI, one interval reduces to a singleton.
    Otherwise every write must have kept the shift register running.
    No later foreground point past the cutoff can be hidden by UDRE.
    """
    _,total = bound(end,n,mode)
    if missing[n]>total:
        return True
    if not n or missing[n-1]<=total+1:
        return False
    cutoff = FRAME+n*SPAN[1]
    if cutoff>=end:
        return False
    _,remaining = bound(end-cutoff,0,mode)
    return sum(t>cutoff for t in points)>remaining


def thresholds(available,end):
    if type(end) is not int or end<=FRAME:
        raise ValueError('Expected a long foreground path')
    points = [t for t in available if FRAME<t<end]
    loose,tight = (ack.missed(points,LIMIT,span) for span in SPAN)
    report = {}
    for mode in MODES:
        first = next(n for n,v in enumerate(loose) if v<=bound(end,n,mode)[1])
        exact = next(n for n in range(LIMIT+1) if not consecutive(points,end,n,mode,tight))
        assert 0<first<=exact<=LIMIT
        t,calls = bound(end,first-1,mode)
        report[mode] = dict(offThrough=first-1,continuousOffThrough=exact-1,
                            prefix=t,calls=calls,missed=loose[first-1],nextMissed=loose[first],
                            missedAt14=loose[14],callsAt14=bound(end,14,mode)[1])
    return dict(own=end,points=len(points),**report)


def vectors(img,ins,irq,edge):
    """Reprice all instructions through RETI. The resumed CLI is separate."""
    assert (FRAME,SPAN)==(640,(608,566))
    for p,op in ((0xe7a4,'nop'),(0xec24,'nop'),(0xec26,'cli'),(0xe438,'cli'),
                 (0x29f30,'reti'),(0x29f3c,'sts'),(0x29f18,'sts')):
        assert img.code[p][1]==op
    assert int(img.code[0x29f3c][2][0],0)==tx.UDR
    assert int(img.code[0x29f18][2][0],0)==tx.B
    for duration in (61,TX,78,84):
        cpu = tx.Nested(img)
        row = cpu.run_case('negative',duration)
        tx.verify_tx(cpu,ins,irq,edge)
        sequence = [(pc,t-cpu.start_tx) for pc,t in cpu.tx_trace]
        assert sequence[-1]==(0x29f30,duration-5)
        assert (0xec26,cpu.start_tx+duration) in cpu.trace
        assert (0xec24,cpu.start_tx-1) in cpu.trace
        if duration==61:
            assert row['udrAt'] is None and not cpu.get(tx.B)&tx.READY
        else:
            assert row['udrAt']==WRITE and cpu.get(tx.B)&tx.READY
            i = sequence.index((0x29f3c,WRITE-2))
            assert sequence[i+1]==(0x29f40,WRITE)


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    vectors(img,ins,irq,edge)
    rows,begins = {},{}
    columns = set()
    for cls in (chain.prior.Hotend,ack.Controller):
        for state in ('first','steady','slope'):
            c = cls(img)
            trace = c.profile(state)
            assert trace[0]==(ack.START,0,1)
            for u,v in zip(trace,trace[1:]):
                assert v[1]-u[1]==edge(ins,irq['cost'],irq['target'],u,v)
            assert [(t,on) for pc,t,on in trace if pc==chain.g.CLI]==[(t,1) for t in c.starts]
            available = list(ack.eligible(img,trace))
            for ch,end in enumerate(c.starts):
                name = ('solo' if c.channels==1 else ('bed' if ch else 'dual'))
                assert (chain.g.BEGIN,end-40,1) in trace
                assert (0xe436,end-1,1) in trace
                columns.update(pc for pc,t,on in trace if end-40<=t<=end and t in available)
                begins[name+'-'+state] = thresholds(available,end-40)
                rows[name+'-'+state] = thresholds(available,end)
            if c.channels==2:
                # The second sensor access is after the first grant, too.
                for pc in (0x1f412,0x1f414):
                    pairtimes = [t for p,t,on in trace if p==pc and t in available]
                    assert len(pairtimes)==2 and pairtimes[0]<FRAME<c.starts[0]<pairtimes[1]<c.starts[1]
            if cls is chain.prior.Hotend and state=='first':
                assert (0x3ba38,5051,1) in trace
                entry = thresholds(available,5051)
                assert len(b'ok 16\r\nok 17\r\n')==14 and len(b'\nok 17\r\n')==8
                for mode in MODES:
                    assert entry[mode]['offThrough']==6 and entry[mode]['missed']==394
    assert len(rows)==len(begins)==9
    assert columns==set(range(0xe3de,0xe40a,2))|set(range(0xe430,0xe43a,2))
    for mode,expected in zip(MODES,((8,9,18,21),(7,8,17,19))):
        values = tuple(min(row[mode][key] for name,row in rows.items()
                           if name.startswith('bed')==bed)
                       for bed in (False,True) for key in ('offThrough','continuousOffThrough'))
        assert values==expected,values
        assert all(r[mode]['offThrough']>=(17 if key.startswith('bed') else 7)
                   for key,r in begins.items())
    return dict(rows=rows,grantEntries=begins,eligiblePCs=sorted(columns),
                earlierEntry=entry,write=WRITE,tx=TX,spans=list(SPAN))


def check(root,*paths,jobs=4):
    rows = pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(pair.ORDER) and all(row==rows[0] for row in rows)
    first,pcs = rows[0]
    assert {ack.START,0x3ba38,0xe438,0xec24,0xec26,0x29f3c,0x29f30}<=set(pcs)
    return dict(builds=list(pair.ORDER),distinctFetchedAddresses=len(pcs),perImage=first,
                conditional=True,prepared=True,runHistory=False,physicalAcceptance=False,
                releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
