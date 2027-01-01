"""Reconcile both UARTs, software rings, FIFO and motion at every refill.

Run as parallel.c.transport with assertions, one or more refill trace files.
--events DIR also exports the per-byte ledger for a timing replay outside Git.
"""
from argparse import ArgumentParser
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path

from joint import solo_focus_tx as uart
from joint import solo_heated_check as warm
from joint.solo_focus_sections import layers, turns
from .windows import profile

RX, TAIL, CMD = 0x626, 0x627, 0x16ec
FRAME = 640


def ordered(values):
    assert all(a < b for a,b in zip(values, values[1:]))
    return values


def storage(events, reads, interrupts, packets, calls):
    """Match every RX head store, tail advance and admitted frame by ordinal."""
    pos = {RX: 0, TAIL: 0}
    ring, consumed, admitted, pop = [], [], [], []
    counts = {RX: 0, TAIL: 0}
    rx_peak = cmd_peak = 0
    age = 0
    last = -1
    for t, addr, old, new, pc, q in events:
        assert last < t and 0 <= q <= 40
        last = t
        if addr == CMD:
            assert old == len(admitted)-len(pop) and 0 <= new <= 2
            if new > old:
                assert new == old+1 and pc == 0x102a0
                i = len(admitted)
                n, start, end = packets[i]
                assert n == 15+i and start < end < t < calls[i]
                assert consumed and reads[len(consumed)-1][0] == end
                assert len(consumed) == sum((b-a)//FRAME for _,a,b in packets[:i+1])
                admitted.append(t)
                cmd_peak = max(cmd_peak, new)
            else:
                assert new == old-1 and pc == 0xf3e4
                assert calls[len(pop)] < t
                pop.append(t)
            continue
        if not counts[RX]:
            assert addr == RX
            pos[RX] = pos[TAIL] = old
        assert pos[addr] == old and new == (old+1) % 256
        pos[addr] = new
        counts[addr] += 1
        used = counts[RX]-counts[TAIL]
        assert 0 <= used <= 255 and used == (pos[RX]-pos[TAIL]) % 256
        rx_peak = max(rx_peak, used)
        if addr == RX:
            i = len(ring)
            end, udr, _ = reads[i]
            due, select, reti = interrupts[i]
            assert end == due and select + 33 == udr < t < reti
            assert pc == 0x29fd0
            ring.append(t)
        else:
            assert addr == TAIL and pc == 0xf662
            age = max(age, t-ring[len(consumed)])
            consumed.append(t)
    assert len(ring) == len(consumed) == len(reads) == len(interrupts)
    assert len(admitted) == len(pop) == len(packets) == len(calls)
    return dict(ring=ring, consumed=consumed, admitted=admitted, popped=pop,
                rxPeak=rx_peak, fifoPeak=cmd_peak, longestInRing=age)


def output(d, first):
    """Recover every LF on the wire. Keep the final empty TX interrupt."""
    raw = d['tx'][first['tx']:].encode('latin1')
    start = first['at']
    irqs = [r for r in d['rows']['26'] if r[1] > start]
    events = d['txevents']
    # Audit the observations of register state independently. TX is not
    # assumed silent at a grant when replaying a different scheduling phase.
    h = b = first['tx'] % 64
    ctrl = 0x98
    registers, grants, controls = [], [], []
    for t, pc, addr, v, head, tail, mask, q, en, count in events:
        assert (head, tail, mask) == (h, b, ctrl)
        if addr in (uart.REGULATE, uart.GRANT):
            assert addr == pc and not v
            if addr == uart.GRANT:
                grants.append([t,(h-b)%64,6,q,en])
            else:
                controls.append([t,(h-b)%64])
            continue
        registers.append([t,pc,addr,v,head,tail,mask,q,en,count])
        if addr == uart.HEAD:
            h = v
        elif addr == uart.TAIL:
            b = v
        elif addr == uart.CTRL:
            ctrl = v
    assert grants == [r for r in d['temperatures'] if r[0] > start]
    assert controls == [r for r in d['controllers'] if r[0] > start]
    pubs, ends, stops, _, _, peak = uart.trace(registers,start,first['tx'],raw,irqs)
    writes = [t for t,pc,a,*_ in registers if a == uart.DATA]
    assert len(irqs) == len(writes)+len(stops)
    assert all(p < u < e for (p,*_),u,e in zip(pubs,writes,ends,strict=True))
    assert raw == b''.join(line+b'\r\n' for line in raw.splitlines())
    lines, acks, offset = [], [], 0
    for line in raw.splitlines(keepends=True):
        i = offset
        offset += len(line)
        title = line[:-2].decode('ascii')
        lines.append([title, pubs[i][0], pubs[offset-1][0], writes[offset-1], ends[offset-1]])
        if title.startswith('ok '):
            assert len(set(pubs[i:offset])) == 1
            acks.append([int(title[3:]), ends[offset-1]])
    assert acks == d['acks'] and ends[-1] < d['states'][-1]['at']
    tails = [t for t,pc,a,*_ in registers if a == uart.TAIL]
    assert all(w < b for w,b in zip(writes,tails,strict=True))
    return lines, dict(sent=len(raw), txPeak=peak, emptyTx=len(stops),
                       grantsWithTx=sum(bool(r[1]) for r in grants)), (pubs,writes,ends,raw,tails)


def snapshot(t, rx, tx, depths):
    """State incl. stores at t. A TX byte can be in UDR before tail advances."""
    level = bisect_right(depths[0],t)
    return dict(at=t, motion=depths[1][level-1] if level else 0,
                fifo=bisect_right(rx['admitted'],t)-bisect_right(rx['popped'],t),
                unread=bisect_right(rx['ring'],t)-bisect_right(rx['consumed'],t),
                txRing=bisect_right(tx[0],t)-bisect_right(tx[3],t),
                txHardware=bisect_right(tx[1],t)-bisect_right(tx[2],t))


def credits(packets, acks, admissions, calls, pops, lines):
    """Match LF with ACK publications. Report TX precedence without assuming LF before dispatch."""
    numbered = [row for row in lines if row[0].startswith('ok ')]
    marks = []
    for i, ((n,a,b), (m,lf), enter, call, pop, (label,head,pub,udr,end)) in enumerate(
            zip(packets,acks,admissions,calls,pops,numbered,strict=True)):
        assert n == m == i+15 and label == f'ok {n}' and lf == end
        assert a < b < enter < head == pub < call < pop
        assert pub < udr < end
        if i >= 5:
            assert a >= acks[i-5][1]+FRAME
        marks.append([n,a,b,enter,pub,udr,lf,call,pop])
    return marks


def ledger(d):
    first = warm.common(d)
    zero = d['packets'][43][1]
    assert d['focus'] == str(zero) and d['hold'] == d['acks'][38][1]+FRAME == 124379000
    reads, wire = warm.wire(d, first['at'], delay=zero-d['hold'])
    calls = ordered(d['commands'][7:])
    packets = d['packets']
    vector = d['rows']['25'][-len(reads):]
    rx = storage(d['storage'],reads,vector,packets,calls)
    lines, sent, (pubs,writes,ends,raw,tails) = output(d,first)
    marks = credits(packets,d['acks'],rx['admitted'],calls,rx['popped'],lines)
    tx = ([t for t,_,_ in pubs],ordered(writes),ordered(ends),ordered(tails))
    depth = ordered([r[0] for r in d['depths']]), [r[1] for r in d['depths']]
    assert all(snapshot(t,rx,tx,depth)['motion'] == q for t,*_,q in d['storage'])
    assert not any(d['states'][-1][k] for k in ('queued','lines','e'))
    job = dict(d,case='mesh',pulses=[p for p in d['pulses'] if p[0]>first['at']],
               checkpoints=d['checkpoints'][:-1])
    counts, lag = layers(d,turns.layers.xyz.check(job))
    sections = turns.sections(job)
    outcome = warm.motion(d,first['at'])
    assert outcome['extrusion']['endDifference'] == 0 and sum(a-b for a,b in counts) == 842
    # Position before the first M105 comes from the same contour at either delay.
    # A restart may later retire warmup slots at the same coordinates.
    published = [n for t,q,pc,n in d['depths'] if pc == 0x1707a]
    assert len(published) == len(d['retired'])
    rank = max(k for k,n in enumerate(published) if n == 57)
    retire = d['retired'][rank]
    assert retire[2:4] == [5134,194] and retire[9] == 717
    start, stop = zero, retire[0]
    assert start < stop and marks[42][8] < start and marks[43][0] == 58
    stats = dict(**wire,**sent,**warm.reports(d,first),**outcome,overflow=warm.bed.clocks(d),
                 rxPeak=rx['rxPeak'],fifoPeak=rx['fifoPeak'],longestInRing=rx['longestInRing'],
                 maxLayerLag=lag,layer4=counts[3],section16=sections[15],n57=retire,
                 afterCall=sum(r[6] > r[7] for r in marks))
    profile_data = profile()
    incoming = []
    for n,a,b in packets:
        for i,v in enumerate(profile_data[n],1):
            j = len(incoming)
            end,read,value = reads[j]
            assert end == a+i*FRAME and value == v
            incoming.append([n,i,v,end-FRAME,end,vector[j][1],read,rx['ring'][j],rx['consumed'][j]])
        assert end == b
    outgoing = [[v,*row,w,t,e] for v,row,w,t,e in zip(raw,pubs,writes,tails,ends,strict=True)]
    checks = {'start':start,'n57':stop,'rx58':marks[43][2],'rx59':marks[44][2],
              'accept58':marks[43][3],'accept59':marks[44][3],'lf58':marks[43][6],'lf59':marks[44][6]}
    snapshots = {}
    wire_ends = [r[4] for r in incoming]
    udr = [r[6] for r in incoming]
    for name,t in checks.items():
        state = snapshot(t,rx,tx,depth)
        state['hardwareRx'] = bisect_right(wire_ends,t)-bisect_right(udr,t)
        state['newEnds'] = bisect_right(wire_ends,t)-bisect_right(wire_ends,zero)
        snapshots[name] = state
    grants = [[t, q, snapshot(t,rx,tx,depth), en] for t,_,_,q,en in d['temperatures'] if t > first['at']]
    assert all(q == state['motion'] for t,q,state,en in grants)
    answer = dict(start=start,stats=stats,snapshots=snapshots,commands=marks[42:50],
                  replies=[row for row in lines if marks[42][4] <= row[1] < marks[46][4]],
                  grants=[r for r in grants if start-32000 < r[0] < marks[48][7]],
                  releaseProof=False)
    return answer, dict(rx=incoming,tx=outgoing,commands=marks,lines=lines,grants=grants,
                        layers=counts,sections=sections)


def run(traces, target):
    seen = {}
    if target:
        target.mkdir(exist_ok=True)
    for path in traces:
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        answer, events = ledger(json.loads(raw))
        key = answer['start']
        assert seen.setdefault(key,digest) == digest, (path, 'different image histories')
        if target:
            out = target/(str(key)+'-'+digest+'.json')
            data = json.dumps(events,separators=(',',':'))+'\n'
            if out.exists():
                assert out.read_text() == data
            else:
                with out.open('x') as stream:
                    stream.write(data)
        print(digest,json.dumps(answer,sort_keys=True))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--events', type=Path)
    parser.add_argument('traces', type=Path, nargs='+')
    if not __debug__:
        parser.error('Assertions required')
    args = parser.parse_args()
    run(args.traces,args.events)
