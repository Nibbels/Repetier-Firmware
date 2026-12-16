#!/usr/bin/env python3
"""Measure the 61 warm captures from a pinned firmware archive. No release proof.

Arguments: run number, firmware ZIP, directory containing all extracted
parts (after checking their GitHub digests). No rewriting the observations.
Run 26 explicitly requires the late rise. It cannot certify the powered
window. Keep its non-overlap distinct from the aligned run.
For 31-33, compare signal hashes only for the same spec. A 48-command
credited case starts heating one PWM frame later in all three series.
"""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from bisect import bisect_left
from collections import Counter
import sys
import zlib

from g1_rx_credit_pairs import JOBS, candidate_pin, read
from g1_rx_grant_series import PHASES
from g1_pwm_cost import profile

ORIGINAL = 'ef9b841184078687670e99dc609ae9abd1653886b885f5d490ecc3988c70c3ea'
HALF = 'fc12613deaf57215935505ebe990b452d69265dcaf2caab273900f572b3ef060'
KEYS = 'ae7c20495bb1de8696b4c988a499ec42a109346e'
KEY_ELF = dict(RF2000='7b4af75cf4b3b0086cfeb30c1176ef3072239d7a81a9ff35ca828e73e2ca8247',
               RF2000v2='a3ef1601f3d7a4ff72813ab94328bf681e5244485e7567dff7bbc9e23ee206a4')


NORMAL = {
    33: ('tapclock','0810be1a0e886df00ad0fcdee362c19950bb4dd4','653018c0e292ec6133e5d7bb87cbe0c810ea9e34787cce8e500f5437c975001f'),
    32: ('resendhandoff','86c1135076a2aba013d630f858463ae7c7afc654','3bda3b67ed3299328d0d23e8724b634966f6964c587fd70d6a951495cbf9709e'),
    31: ('paired','68265bd8a3c4cec178757469e59e6638e82453e5','cdd1bfa9f65074da269452d1207c664225ff162d1ce3cbed2830262c92848d97'),
}


def critical_read(row, batch):
    """Partition the slowest FIFO2 pair without counting a nested IRQ twice."""
    wire = row['actualRx']['byteReads']
    gap, i = min((b['complete']-a['readComplete'], i)
                 for i,(a,b) in enumerate(zip(wire,wire[2:])))
    begin, end = wire[i]['complete'], wire[i]['readComplete']
    spans = [s for s in row['irqSpans'] if s['start'] < end and begin < s['end']]
    bounds = sorted({begin,end} | {s[k] for s in spans for k in ('start','end')
                                   if begin < s[k] < end})
    charges = Counter()
    for a,b in zip(bounds,bounds[1:]):
        parents = sorted((s for s in spans if s['start'] <= a and s['end'] >= b),
                         key=lambda s:s['start'])
        for parent,child in zip(parents,parents[1:]):
            assert child['nested'] and child['end'] <= parent['end']
        charges[parents[-1]['vector'] if parents else 0] += b-a
    available = wire[i+2]['complete']-begin
    assert sum(charges.values()) == end-begin == available-gap
    assert gap == row['actualRx']['fifo2Certificate']['minimumObservedPairSlackCycles'] > 0
    pwm = row['actualPeripherals']['actualPwmServices']
    calls = [j for j,s in enumerate(pwm,1) if s['start'] < end and begin < s['end']]
    return dict(index=i,begin=begin,available=available,gap=gap,cycles=charges,pwm=calls,
                adcPublication=any(j%batch==0 for j in calls))


def inspect(row, run, mode):
    normal = run in NORMAL
    step = 4096 if normal or run in (24,30) else 8192
    batch = 131072 // step
    phase = 102 if run == 28 else 204
    per = row['actualPeripherals']
    start = per['initialState']
    assert start['timer0Ocr'] == [0,64 if normal else 159] and start['initialHeaterPwmPhase'] == phase
    pwm = per['actualPwmServices']
    assert [s['due'] for s in pwm] == list(range(4160 if normal else 10240,row['elapsedCycles']+1,step))
    assert [(s['start'],s['end']) for s in pwm] == sorted(
        (s['start'],s['end']) for s in row['irqSpans'] if s['vector']==22)
    assert all(0 < s['rearm']-s['due'] < 4032 for s in pwm)
    adc = per['adc']
    reads = adc['resultReads']
    assert len(pwm) == len(reads) == per['adcSamplesConsumed']
    assert not adc['lostResultsWhileLocked'] and len(reads)//batch == per['adcBatchesPublished']
    channels = start['adcChannels']
    for i, (s, u, c) in enumerate(zip(pwm, reads, adc['completions'][:len(reads)], strict=True)):
        assert c['cycle'] < u['lowCycle'] < u['highCycle'] < s['end']
        assert s['due'] <= s['start'] < s['acknowledge'] < s['rearm'] < u['lowCycle']
        assert c['channel'] == u['channel'] == channels[i//batch % len(channels)]
        assert u['value'] == c['value'] == 512 - ((c['cycle']+800000)//1600000 if mode=='ramp' else 0)
    h = per['actualPoweredLease']
    edge, = h['actualOutputEdges']
    assert edge['high'] and h['finalDuty'] == 255 and h['minimumObservedLeaseLeftTicks'] > 4
    if normal:
        # Distinguish a lease arriving one frame later in a credited run.
        # Both artificial 20 kB/s sweeps must be powered before the burst.
        first, = [s for s in pwm if s['start'] < edge['cycle'] < s['end']]
        assert first['due'] in (1683520, 2207808)
        assert mode == 'credit' or edge['cycle'] < 122*16000
    else:
        first = pwm[{24:410,26:282,28:205,30:410}[run]]
        assert first['due'] == (2320384 if run==26 else 1689600)
        assert first['start'] < edge['cycle'] < first['end']
        assert (edge['cycle'] < 122*16000) == (run != 26)
    assert len(h['grants']) == row['inputs']['thermalPasses']
    for g,d,w,q in zip(h['grants'], h['deadlineWrites'], per['timer5DeadlineWrites'],
                       per['watchdogResetInstructions'], strict=True):
        assert g['duty'] == 255 and d['cycle'] < g['cycle'] < g['maskCycle'] < w['cycle'] < q['cycle']
        assert g['deadline'] == d['deadline'] == (d['counter'] + 12500) % 65536
        assert (d['counter']-d['sampleStamp']) % 65536 <= 6250
        assert w['value'] == q['deadline'] and not q['flags'] & 2
        assert 4 < (q['deadline'] - q['counter']) % 65536 <= 12500
    rx = row['actualRx']
    wire = rx['byteReads']
    consumed = row['actualForeground']['rxCommittedReads']
    assert rx['offeredFrames'] == rx['udrReads'] == len(wire) == len(consumed)
    assert not rx['dorEvents'] and not rx['firmwareLossFlags'] and not rx['lostByteIds']
    assert rx['fifo2Certificate']['sufficient'] and rx['maximumFifoOccupancy']<=2
    assert rx['softwareRingRemainingBytes']==rx['softwareRingInitialBytes']==0
    assert all(w['status']==0 and w['id']==i and w['value']==c['value'] and
               w['start']+616==w['complete']<=w['readAccess']<w['readComplete']<=c['cycle']
               and c['index']==i%256 for i,(w,c) in enumerate(zip(wire,consumed)))
    closest = critical_read(row,batch)
    gap = closest['gap']
    n = row['inputBytes']
    assert n == (len(wire) if mode=='credit' else 108)
    payload = bytes(b['value'] for b in wire)
    assert payload[n:] == (b'' if mode=='credit' else b';xxxxxx\n'*1250)
    digest = sha256(payload[:n]).hexdigest()
    times = [c['cycle'] for c in consumed]
    assert all(x < y for x,y in zip(times,times[1:]))
    backlog = max(i+1-bisect_left(times,b['readComplete']) for i,b in enumerate(wire))
    assert 0 < backlog <= 255
    assert digest == row['inputFrameSha256']
    x = [e['cycle'] for e in row['actualPlanner']['physicalXYZEdges']
         if e['generation']>0 and e['axis']=='X' and e['value']]
    assert len(x) in (3072,6144) and all(a<b for a,b in zip(x,x[1:]))
    signs = [p['sign'] for p in row['extrusion']['pulses']]
    assert sum(signs) == len(x)//8 and row['extrusion']['finalPending']==row['extrusion']['finalLead']==0
    if mode != 'credit':
        assert len(wire)==10108 and len(x)==3072 and row['case']=='sweep'
        assert row['inputs']['moves']==[[512,0,64]]*6 and row['inputs']['advanceMs']==20
        assert row['hostCredit']['limit']==127 and row['hostCredit']['peakReservedBytes']==108
        assert row['hostCredit']['acknowledgements'][-1]['receivedAt'] < 1952000
        assert [b['start'] for b in wire[:108]] == [
            row['inputs']['start']+14400*j+640*i for j in range(6) for i in range(18)]
        assert [b['start'] for b in wire[108:]] == [1952000+3200*(i//4)+640*(i%4) for i in range(10000)]
    busy = sum(max(0,min(s['end'],x[-1])-max(s['start'],x[0])) for s in pwm)
    return dict(backlog=backlog,busy=busy, window=x[-1]-x[0], rx=gap, critical=closest,
                negative=signs.count(-1), wire=digest,
                peak=max(s['end']-s['start'] for s in pwm), rise=edge['cycle'],
                lateRearm=per['maximumObservedPwmRearmCycles'], grants=len(h['grants']))


def measure(job):
    run, pin, folder, spec = job
    credit = len(spec)==4
    ocr = 64 if run in NORMAL else 159
    if credit:
        board,n,feed,t = spec
        path = folder / ('-'.join(map(str,spec))+'.z')
        checked = read(path.with_suffix('.json'), spec, pin, ocr)
        mode = 'credit'
    else:
        mode,t = spec
        board = 'RF2000'
        feed = 75 if mode == 'fixed' else 60
        variant = NORMAL[run][0] if run in NORMAL else {24:'phasebase',30:'keyphase'}.get(run,'space512')
        path = folder / f'{variant}-{mode}-{ocr}' / (f'RF2000.sweep.on.{feed}'+(f'.p{t}' if t else '')+'.z')
    data = path.read_bytes()
    doc = json.loads(zlib.decompress(data))
    assert doc['testedMerge']==pin['testedMerge'] and doc['archiveSha256']==pin['archive']
    assert doc['board']==board and doc['elf']==pin['elf'][board] and doc['advance']=='on'
    assert not doc['releaseProof'] and doc['work']['start']==65536+t and doc['work']['feed']==feed
    row, = doc['rows']
    assert row['status']=='completed' and not row['releaseProof']
    assert row['board']==board and row['inputs']=={k:v for k,v in doc['work'].items() if k!='transportStart'}
    assert doc['work']['powered'] and (credit or doc['work']['transportStart']==1952000)
    result = inspect(row,run,mode)
    if run in NORMAL:
        late = spec == ('RF2000',48,60,0)
        assert (result['rise'] >= 1952000) == late
        # The program identity changes. Compare the complete measured edge
        # sequences separately, preserving order and all timing fields.
        def digest(items):
            return sha256(json.dumps(items, separators=(',',':')).encode()).hexdigest()
        per = row['actualPeripherals']
        pulses = row['extrusion']['pulses']
        result['eCount'] = len(pulses)
        result['signals'] = dict(
            xyz=digest([(e['axis'],e['value'],e['cycle'])
                        for e in row['actualPlanner']['physicalXYZEdges']]),
            e=digest([(p['sign'],p['cycle'],p['fall']) for p in pulses]),
            rx=digest([(b['id'],b['value'],b['complete'],b['readComplete'])
                       for b in row['actualRx']['byteReads']]),
            heater=digest([(e['cycle'],e['high'])
                           for e in per['actualPoweredLease']['actualOutputEdges']]),
            pwm=digest([(v['start'],v['end']) for v in per['actualPwmServices']]))
    if run in (24,30):
        charges = profile(row,alternate=run==30)
        assert charges['window']==result['window'] and charges['busy']==result['busy']
        result['adcKey'] = charges['adcKey']
        result['publicationCycles'] = charges['totals']['publication']
    if credit:
        v, = checked['rows']
        assert v['rxMin']==result['rx'] and len(v['reverseAtX'])==result['negative']
        result.update(speed=v['whole'],middle=v['middle'],variation=v['fullVariation24']['mean'],
                      reverse=v['reverseAtX'],lead=v['audit']['leadVariation'])
    elif run!=26:
        stats = json.loads(path.with_suffix('.stats').read_bytes())
        assert stats['status']=='completed' and stats['gap']==result['rx'] and stats['stamp']==result['wire']
        assert result['backlog'] == stats['peak']
    return dict(spec=spec,sha256=sha256(data).hexdigest(),**result)


def main(run, archive, folder):
    assert run in NORMAL or run in (24,26,28,30)
    pin = candidate_pin(archive)
    if run in NORMAL:
        assert (pin['testedMerge'],pin['archive']) == NORMAL[run][1:]
    elif run==30:
        assert pin['testedMerge']==KEYS and pin['elf']==KEY_ELF
    else:
        assert pin['archive']==(ORIGINAL if run==24 else HALF)
    jobs = JOBS + [(m,t) for m in ('fixed','ramp') for t in PHASES]
    assert len(set(jobs))==61
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(measure, [(run,pin,folder,j) for j in jobs]))
    total = sum(v['window'] for v in rows)
    busy = sum(v['busy'] for v in rows)
    print(json.dumps(dict(run=run, releaseProof=False, riseBefore122ms=all(v['rise'] < 1952000 for v in rows), pin=pin,
                          window=total, busy=busy, percent=100*busy/total, rows=rows)))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main(int(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))
