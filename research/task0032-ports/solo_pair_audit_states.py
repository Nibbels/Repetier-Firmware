"""Cross-check paired traces, Timer0 rearm, Timer1 TOP and TOV3 near nested TX.

Run after solo_pair_audit_timers.py and solo_pair_audit_origins.py.
Arguments: origins JSON, Arduino folder and Native folder.
"""
from bisect import bisect_left,bisect_right
from collections import Counter,namedtuple
from hashlib import sha256
import json
from pathlib import Path
import sys

import solo_build_check as paired
import solo_tx_return_window as window

CUTOFF = 2531
Entry = namedtuple('Entry','pc fg kind credit common C top c3 settled wait active delay source')


def counter(t,epoch):
    return (t//64-epoch//64)%256


def edge(t,epoch,target):
    return t+64*((target-counter(t,epoch))%256)+64-t%64


def restart(idx,edits,epoch):
    t,pc,address,v,irq,mask,now,target,due,data = edits[idx]
    assert (pc,address,v,mask) == (0x2ee76,0x6e,7,5)
    assert irq in (0,17)
    seq = idx-1 if edits[idx-1][1] == 0x2ee12 else idx-3
    clear,site,a,value,source,prior,clk,old,previous,blob = edits[seq]
    assert (site,a,value,source,prior) == (0x2ee12,0x35,2,irq,5)
    # OUT TIFR0 is immediately followed by IN TCNT0. Both take one clock.
    sample = clear+1
    sampled = counter(sample,epoch)
    diff = (old-sampled)%256
    pending = int.from_bytes(bytes.fromhex(blob)[:2],'little',signed=True)
    interval = int.from_bytes(bytes.fromhex(blob)[5:9],'little')
    wait = int.from_bytes(bytes.fromhex(blob)[9:13],'little')
    assert pending and interval == 36
    if diff < 2:
        assert seq == idx-1 and old == target
        flag = edge(clear,epoch,old)
    else:
        write,reclear = edits[seq+1:idx]
        assert write[1:4] == [0x2ee6c,0x47,target]
        assert reclear[1:4] == [0x2ee70,0x35,2]
        offset = 2 if not wait else min(wait,254)+1
        assert target == (sampled+offset)%256
        assert sample < write[0] < reclear[0] < t < sample+65
        flag = edge(reclear[0],epoch,target)
    assert flag == due
    return (clear,t,irq,flag,diff,wait,pending,previous<=clear)


def timer1(d,a,j,t,tx,programs):
    start,_,_,_,epoch,deadline,temporary,sticky,*rest = tx
    assert start == t and not sticky
    due,entry,exit_ = d['rows']['17'][j]
    seq,sampled_at,site,elapsed,requested,first,z,target = a['programmed'][j]
    assert seq == j and epoch == due == sampled_at-elapsed and entry < t < sampled_at < exit_
    assert temporary == 61000 and deadline == epoch+temporary+1
    assert t < deadline
    long = site == 0xe83c
    assert long or site == 0xe8fa
    replacement = max(first if long else requested,elapsed+1+(128 if long else 160))
    index = tx[-1]
    install = programs[index-1]
    write = programs[index]
    assert entry < install[0] < t < sampled_at < write[0] < exit_
    assert install[1:] == [0xe796,epoch,temporary]
    assert write[1:] == [0xe858 if long else 0xe916,epoch,replacement]
    assert write[0]-epoch < min(temporary,replacement)
    assert d['rows']['17'][j+1][0] == epoch+replacement+1
    return t-epoch,replacement,exit_-t


def check3(t,c3,due,d,clears):
    start = d['timer3']
    assert c3 == (t//256-start//256)%65536
    assert d['wrap'] == start-start%256+65536*256
    count = bisect_right(clears,t)
    predicted = d['wrap']+count*(65536*256)
    assert predicted == due
    if due>t:
        assert due-t == (65536-c3)*256-t%256
    return due>t and c3<=65521


def controls0(d,o):
    epoch = d['zero']
    assert o['phase'] == 0
    flags = {t+epoch for t in o['flags']}
    arms = {}
    rows = d['rows']['21']
    vectors = [(c['firstPending']+epoch,c['cycle']+epoch) for c in o['clears']
               if c['bit'] == 2 and c['reason'] == 'vector']
    assert vectors == [(due,start+5) for due,start,end in rows]
    assert all(due in flags for due,start,end in rows)
    pulses = {t for t,sign,high,n in d['extruder'] if high}
    starts = [s for due,s,end in rows]
    edits = o['edits']
    for i,(t,pc,address,v,irq,mask,now,target,due,data) in enumerate(edits):
        assert now == counter(t,epoch)
        if address == 0x6e and v&2:
            arms[i] = restart(i,edits,epoch)
            assert arms[i][3] in flags
        if pc == 0xd99c:
            _,s,end = rows[bisect_left(starts,t)-1]
            pulse = s+115 in pulses
            if pulse:
                pulses.remove(s+115)
            assert (end-t,irq,mask) == (41,21,7)
            assert edits[i-1][:4] == [t-2,0xd998,0x47,target]
            # In this interpreter the IN reads at its end, one clock
            # after instruction start, i.e. 47 clocks before RETI.
            assert target == (counter(end-47,epoch)+(37 if pulse else 41))%256
            assert due == edge(t,epoch,target) and due in flags
            assert due-end >= (2321 if pulse else 2577)
    assert not pulses
    return arms,starts


def events(d,a,o):
    arms,starts = controls0(d,o)
    indices = sorted(arms)
    lease = [r['cycle']+d['timer3'] for r in o['lease'] if r['bit'] == 1]
    assert all(r['firstPending']+d['timer3'] == d['wrap']+i*65536*256
               for i,r in enumerate(r for r in o['lease'] if r['bit']==1))
    ws = dict(paired.sender.windows(d))
    observed = dict(paired.sender.services(d))
    visits = paired.replay.events(d,a)
    edits = o['edits']
    compare = d['rows']['21']
    for tx,event,visit,replay in zip(o['tx'],d['nested'],a['visits'],visits,strict=True):
        t,c,ocr,flag,epoch,due1,top,sticky,c3,due3,z,zt,q,w,ex,ne,nt = tx
        start,pc,O,B,A = event
        when,j,i,loss,m0,m1 = visit
        fg = a['entries'][j][1]
        assert t == start == when == replay[0] and not loss
        assert ws[t][:2] == (i,pc) and replay[1][:2] == (pc,fg)
        kind,credit = ws[t][2],replay[1][-2]
        assert bool(credit) == (kind == 'window')
        C,replacement,exit1 = timer1(d,a,j,t,tx,o['tops'])
        assert check3(t,c3,due3,d,lease)
        assert c == counter(t,d['zero']) == 255-(O-t-1)//64
        common = min(O,B)-t >= 1532
        assert common == bool(window.chain.COMMON & (1<<(O-t-1)))
        k = bisect_left(starts,t)
        next_a = compare[k] if k<len(compare) else None
        delay = next_a[1]-t if next_a else CUTOFF
        assert observed[t][2] == (delay if delay<CUTOFF else None)
        assert edits[ne-1][0]<t and (ne==len(edits) or t<edits[ne][0])
        source = None
        if A is not None:
            assert flag == A == edge(t,d['zero'],ocr) == next_a[0]
            assert 0 < A-t <= delay
            assert int.from_bytes(bytes.fromhex(ex)[5:9],'little') == 36
            if ne-1 in arms:
                clear,arm,irq,F,diff,wait,*rest = arms[ne-1]
                assert F == flag and diff >= 2 and not wait
                source = ('restart',t-arm)
            else:
                _,s,end = compare[k-1]
                assert edits[ne-1][1] == 0xd99c and end-s == 231
                assert edits[ne-1][0]+41 == end and 2321 <= A-end
                source = ('pulse',t-end)
            source += ((ocr-c)%256,A-t)
        else:
            # Follow even the distant reactivations. Compare repeated
            # histories only inside the same horizon as solo_tx_sender.
            n = bisect_left(indices,ne)
            assert (n==len(indices)) == (next_a is None)
            if next_a:
                clear,arm,irq,F,diff,wait,pending,stale = arms[indices[n]]
                assert t < clear == edits[ne][0] < arm <= next_a[1]
                assert (flag<=clear) == stale and F == next_a[0]
                if delay<CUTOFF:
                    assert irq == 17 and not wait
                    source = ('new',clear-t,arm-t,F-t,diff,stale,arm-t<exit1)
        yield t,Entry(pc,fg,kind,credit,common,C,replacement,c3,z==zt,w,
                 A is not None,min(delay,CUTOFF),source)


def check_sets(db,seen):
    pairs = {(r.pc,r.fg) for r in seen.values()}
    assert len(pairs) == 1016
    origins = {int(k):v for k,v in db['limits'].items()}
    assert origins == window.TICKS
    for price,n,nfg in ((84,511,133),(74,460,109)):
        groups = db['pairs'][str(price)]
        for label,count,front,at_site in (('initial',n,nfg,127),('early',30,14,2)):
            keys = set(map(tuple,groups[label]))
            pcs,fgs = map(set,zip(*keys))
            assert len(keys) == count and len(fgs) == front
            assert pairs.isdisjoint(keys) and all(f not in fgs for p,f in pairs)
            match = {t:r for t,r in seen.items() if r.pc in pcs}
            assert len(match) == at_site
            if label == 'initial':
                short = [r for r in match.values() if r.delay<1424]
                assert len(short) == 12 and sum(r.active for r in short) == 2
                assert all(r.pc == 0x2d216 and r.kind == 'full' and r.delay<1125 for r in short)
                assert not any(r.credit for r in match.values())
                print('ORIGINS',price,n,at_site,Counter(hex(r.pc) for r in match.values()),
                      'short',len(short),'pairs',0)
            else:
                assert pcs == origins.keys()
                clocks = {}
                for t,(pc,fg,kind,credit,phase,C,top,*rest) in match.items():
                    H = origins[pc]-(84-price)
                    assert C+H < min(61000,top)
                    clocks[t] = (pc,phase,C,top,H)
                print('TOP',price,clocks)
    offsets = dict(db['offsets'])
    assert len(offsets) == 19
    return offsets


def limits(seen,offsets):
    rows = list(seen.values())
    assert len(rows)==1128 and sum(r.common for r in rows)==758
    assert max(r.c3 for r in rows)==65174
    assert sum(not r.settled for r in rows)==18 and sum(bool(r.wait) for r in rows)==3
    active = [r for r in rows if r.active]
    assert len(active)==83
    assert Counter(r.source[0] for r in active)=={'pulse':63,'restart':20}
    assert all(r.delay<1125 for r in active if r.source[0]=='restart')
    assert all(r.source[-1] == 64*r.source[2]+64-t%64
               for t,r in seen.items() if r.active)
    assert sum(r.source[2]>=22 for r in active)==53
    assert sum(r.source[2]>=23 for r in active)==52
    expected = {1125:(33,27,27),1359:(36,27,29),1369:(36,27,29),
                1398:(36,27,29),1408:(36,28,30),1414:(36,28,30),1424:(36,29,30)}
    for floor,counts in expected.items():
        low = [r for r in rows if r.delay<floor]
        late = [r for r in rows if r.delay>=floor]
        assert (sum(not r.active for r in low),sum(r.active for r in low),
                sum(r.source[-1]<floor for r in active)) == counts
        assert Counter(r.kind for r in low)=={'full':len(low)-4,'finished':3,'window':1}
        assert all(r.source[-1]>=floor for r in active
                   if r.source[0]=='pulse' and r.source[1]<=2321-floor)
        print('FIRST_A',floor,counts,len(late),sum(r.common for r in late),dict(Counter(r.kind for r in low)))
    short = {t:r for t,r in seen.items() if not r.active and r.delay<CUTOFF}
    assert len(short)==46 and not any(r.pc in offsets for r in short.values())
    for floor,expected in [(1125,(33,32,29,32)),(1398,(36,34,32,35)),(2531,(46,34,40,45))]:
        new = [r for r in short.values() if r.delay<floor]
        assert (len(new),sum(r.source[-1] for r in new),sum(r.source[-2] for r in new),
                sum(r.kind=='full' for r in new)) == expected
        assert sum(r.source[4]<2 for r in new)==2
        print('RESTART',floor,expected,[(min(col),max(col)) for col in
              zip(*[(*r.source[1:4],r.delay) for r in new])])
    assert short[129504650].source[1:5] == (305,314,310,0)
    assert short[129504650].delay==394 and short[131881879].delay==337
    assert sum(r.credit for r in rows)==1008
    assert sum(r.credit>0 for r in rows)==14
    assert {t:(r.source[-1],r.delay) for t,r in seen.items() if r.credit and r.active} == {
        143820661:(75,75),143821188:(2108,2109)}
    assert all(r.delay==CUTOFF for r in rows if r.credit and not r.active)
    print('QUIET',max(r.c3 for r in rows),'WINDOW',sum(r.credit>0 and r.common for r in rows))


def controls(d,a,o):
    # Re-evaluate the physics, not the digest, after each isolated change.
    row, = [tx for tx in o['tx'] if tx[0]==125505730]
    top = o['tops'][row[-1]]
    arm = next(r for r in o['edits'] if r[1]==0x2ee76)
    n = paired.sender.wire.audit.reject(lambda: list(events(d,a,o)),
            (row,1,row[1]^1),(row,7,True),(row,8,row[8]+1),(row,9,row[9]+256),
            (top,3,top[3]+1),(arm,7,arm[7]^1),(arm,8,arm[8]+64))
    assert n==7
    print('TIMERS_REJECTED',n)


def run(sets,arduino,native):
    paired.pair(arduino,native)
    data = sets.read_bytes()
    assert sha256(data).hexdigest() == 'ed89571d3f9a2e01b458abd11086ac0844d30cf49a32e145675ffb8564a201b7'
    seen = {}
    digest = sha256()
    for ms in paired.PAUSES:
        name = f'timers{ms}.json'
        timer = (arduino/name).read_bytes()
        assert not (arduino/name).samefile(native/name) and timer==(native/name).read_bytes()
        digest.update(timer)
        d,a = (json.loads((arduino/f'{k}{ms}.json').read_bytes()) for k in ('stop','arrivals'))
        o = json.loads(timer)
        if not ms:
            controls(d,a,o)
        for t,row in events(d,a,o):
            assert seen.setdefault(t,row)==row
    assert digest.hexdigest()=='6216a17ded7d734e4bfaba1eb1a58211bd39631ee65b06be4dc79af069ee7a3c'
    limits(seen,check_sets(json.loads(data),seen))
    print('TIMERS_PAIR',digest.hexdigest(),'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
