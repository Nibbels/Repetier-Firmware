"""Observe real X rise intervals during the existing heated XEF replay.

Supply is sampled immediately after recording the new admission. N15 is
the approach. N16..270 use positive X. Rolling speed spans the first and
last rise of eight commands, with no interpolation. Elapsed time, extrema
and E totals are simulator observations only. ACKs refer to the arrival
stream, not execution of the corresponding motion.
"""
from pathlib import Path
from unittest.mock import patch
import runpy
import g1_stream_linked as stream
import g1_queue_witness as gw
import json
import statistics as stats
import struct
import sys
from collections import Counter
from math import ceil

HZ = 16_000_000
FLOAT = struct.Struct('<f')
US = HZ / 1e6

def measure(d, mode, snapshots):
    x_scale = d['initialPlanner']['stepsPerMm'][0]
    size = 19 if mode == 'v1-100' else 22
    p, h = d['actualPlanner'], d['hostCredit']
    acts = {v['generation']: v for v in p['activations']}
    edges = [e for e in p['physicalXYZEdges'] if e['axis']=='X' and e['value']]
    periods = d['armedPrimaryPeriods']
    assert [e['generation'] for e in edges]==[v['generation'] for v in periods]
    assert [a for a in acts if a>0] == list(range(15,271))
    assert all(e['sign']==1 for e in edges if e['generation']>=16)
    steps = {n:abs(a['deltaSigned'][0]) for n,a in acts.items()}
    assert Counter(e['generation'] for e in edges)==steps
    feed = {FLOAT.unpack(bytes.fromhex(r['expected']['feedrateAfterHex']))[0]
            for r in p['generations'] if r['generation']>=16}
    target, = feed
    cmds, acks, ledger = h['commands'], h['acknowledgements'], h['ledger']
    assert len(cmds)==len(acks)==256 and all(c['line']==a['line']==i and
        c['bytes']==a['bytes']==size and c['lastFrameComplete']<a['receivedAt']
        for i,(c,a) in enumerate(zip(cmds,acks),1))
    assert max(r['outstanding'] for r in ledger)==h['peakReservedBytes']<=h['limit']==127
    assert min(r['outstanding'] for r in ledger)==ledger[-1]['outstanding']==0
    assert all(c['wireStart']>a['receivedAt'] for c,a in zip(cmds[127//size:],acks))
    assert [s[0] for s in snapshots]==list(range(15,271))
    ev = p['countEvents']
    assert ev[-1]['count']==0 and ev[-1]['cycle']==p['retirements'][-1]['cycle']
    counts = Counter(v['sign'] for v in d['extrusion']['pulses'])
    assert counts[1]-counts[-1]==sum(v['deltaSigned'][3] for v in acts.values())
    for lo,hi in [(16,270),(17,269),(79,206)]:
        rows = [(e['generation'],e['cycle'],a['period']) for e,a in zip(edges,periods)
                if lo<=e['generation']<=hi]
        start,end = rows[0][1], rows[-1][1]
        first, last = {}, {}
        for i,(n,_,_) in enumerate(rows):
            first.setdefault(n,i)
            last[n]=i
        windows = [(first[n],last[n+7]) for n in range(lo,hi-6)]
        smooth = [(b-a)*HZ/x_scale/(rows[b][1]-rows[a][1]) for a,b in windows]
        gaps = [b[1]-a[1] for a,b in zip(rows,rows[1:])]
        extra = [g-t for g,(_,_,t) in zip(gaps, rows[1:])]
        peak = gaps.index(max(gaps))+1
        q = [next(x['count'] for x in reversed(ev) if x['cycle']<=start)]
        q.extend(x['count'] for x in ev if start<x['cycle']<=end)
        rate = [acts[n]['maximumRate'] for n in range(lo,hi+1)]
        samples = [s for s in snapshots if lo<=s[0]<=hi]
        lost = [b[0] for a,b in zip(snapshots,snapshots[1:])
                if lo<=b[0]<=hi and a[1] and a[2] and not (b[1] and b[2])]
        ack = [a['receivedAt'] for a in acks[lo-16:hi-14]]  # preceding ACK as anchor
        seen = [e['sign'] for e in d['extrusion']['pulses'] if start<=e['cycle']<=end]
        yield dict(board=d["board"],mode=mode,window=f'N{lo}-{hi}',goal_mm_s=target,rises=len(rows),
            X_Hz=(len(rows)-1)*HZ/(end-start),X_mm_s=(len(rows)-1)*HZ/(end-start)/x_scale,
            fastest_mm_s=HZ/min(gaps)/x_scale,gap_cv_pct=100*stats.pstdev(gaps)/stats.mean(gaps),
            median_us=stats.median(gaps)/US,p99_us=sorted(gaps)[ceil(.99*len(gaps))-1]/US,
            max_us=max(gaps)/US,max_N=rows[peak][0],armed_at_max_us=rows[peak][2]/US,
            over_1ms=sum(g>1000*US for g in gaps),max_extra_us=max(extra)/US,
            extra_pct=100*sum(extra)/(end-start),earlier_than_armed=sum(v<0 for v in extra),
            above_vmax=sum(g*acts[n]['maximumRate']<HZ for g,(n,_,_) in zip(gaps,rows[1:])),
            vmax_min=min(rate),vmax_max=max(rate),max_vmax_jump=max(abs(b-a) for a,b in zip(rate,rate[1:])),
            queue_min=min(q),queue_max=max(q),empty_before_tail=sum(x['count']==0 for x in ev[:-1]),
            supply_ready=sum(bool(t[1] and t[2]) for t in samples),supply_lost_N=' '.join(map(str,lost)),
            E_back_window=seen.count(-1),E_back_all=counts[-1],E_net_all=counts[1]-counts[-1],
            ACKs_all=len(acks),reserved_peak_all=h['peakReservedBytes'],
            ack_B_s=(hi-lo+1)*size*HZ/(ack[-1]-ack[0]),
            max_ack_gap_ms=max(b-a for a,b in zip(ack,ack[1:]))/US/1000,
            min8_mm_s=min(smooth),max8_mm_s=max(smooth),cv8_pct=100*stats.pstdev(smooth)/stats.mean(smooth))


def run():
    mode = sys.argv[-1]
    snapshots = []
    output = []
    native = gw.ManifestPlannerForeground.store
    trial = stream.trial

    def observe(self, *args, **kwargs):
        n = len(self.publications)
        ret = native(self, *args, **kwargs)
        if n != len(self.publications):
            symbol = '(anonymous namespace)::supply'
            address = self.c.img.addr(symbol)
            assert self.c.img.sizes[symbol] in (10, 11)
            snapshots.append((self.publications[-1]['generation'], self.c.get(address+4, 2),
                              self.c.get(address+9)))
        return ret

    def capture(mod, image, irq, transport, name, tx, **kwargs):
        # A TX completion tied with a UDR store aborts discovery and the
        # replay owner restarts from reset in both possible orders.
        snapshots.clear()
        row = trial(mod, image, irq, transport, name, tx, **kwargs)
        measurements = list(measure(row, mode, snapshots))
        assert len(measurements) == 3
        output.append((tx.tied_store, measurements))
        return row

    with patch.object(stream, 'trial', capture), patch.object(gw.ManifestPlannerForeground, 'store', observe):
        runpy.run_path(str(Path(__file__).with_name('task0032-xef-real.py')), run_name='__main__')
    if len(output) == 1:
        assert output[0][0] is None
    else:
        first, second = [tie for tie, _ in output]
        assert first[:2] == second[:2]
        assert (first[2], second[2]) == ('complete-before-store', 'store-before-complete')
    for tie, rows in output:
        for metrics in rows:
            metrics['txTie'] = tie
            print('FLOW', json.dumps({k:round(v, 4) if isinstance(v, float) else v for k,v in metrics.items()}), flush=True)


if __name__ == '__main__':
    run()
