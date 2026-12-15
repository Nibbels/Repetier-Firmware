#!/usr/bin/env python3
"""Regress a hardware overrun in the RF2000 preheated 60/Advance/320 fixture.

Pass the heated meter, archive and capture. The 9e0b570 witness must fail at
the exact identified byte. A replacement must finish the full heated sweep.
Neither the finite success nor the negative control is a release proof.
Run without arguments alongside uart_fifo2.py for the frozen FIFO witness.
Use --fast for the separate 75/Advance/0 positive control.
"""
from argparse import ArgumentParser
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import sys
import zlib

RED = '9e0b570b162bc9e95dd27f9a12d499570768295a'
RED_ELF = 'd241df5bac972ba0dc6978ea1c9bfe1f4cbe11dba53442462da7a576b6f56c26'
RED_CAPTURE = '7638c7605e2b161f5990422e8c18bf3d622bd3ef7cd6f7f25016e39f74fe529a'
RED_WINDOW = 'bbfb4d1b919acbe4703a72b81992a62feeb5d5ac21ed2776a5b652ed50b52ea0'
INPUT = '326e27bac190f7a16f398d8f57594112cdd9b57fe80f4d88c51f458512fc4624'
JOB = ('RF2000', 'sweep', 'on', 60, 940, 320)
# First failure in the complete prefix and the stand-alone excerpt alike.
FAILED = dict(arrivalId=8810, arrivalCycle=8913896, requiredReadId=8808,
              readComplete=8913971, slackCycles=-75)


def frozen_witness():
    """Red capture at 9e0b570. Empty after ID 8807, release at 8911369."""
    from uart_fifo2 import certify_fifo2
    arrivals = [(8912616, 8808), (8913256, 8809), (8913896, 8810), (8914536, 8811)]
    releases = [(8913971, 8808), (8914055, 8809), (8914706, 8811)]
    # Second context (I clear 8912531..8912924), Timer1, COMPB, Timer1,
    # OVF and RX through the last cycle of UDR0. DOR reported with 8811.
    assert arrivals[0][0] + 308 + 311 + 564 + 57 + 80 + 35 == releases[0][0]
    assert arrivals[-1][0] - 616 - releases[0][0] == -51
    cert = certify_fifo2([], arrivals, releases)
    assert not cert['sufficient'] and not cert['sequenceAndCausalityValid']
    assert cert['firstFailedConstraint'] == FAILED
    # Separate the late release from the missing ID. Even with intact IDs,
    # a release at the third completion is too late for the FIFO2 proof.
    for delta in (-75, 0, 1):
        fixed = [(8913896-delta, 8808), releases[1], (8914500, 8810), releases[2]]
        simulated = certify_fifo2([], arrivals, fixed)
        assert simulated['sequenceAndCausalityValid'] and simulated['allOfferedIdsRead']
        assert simulated['minimumObservedPairSlackCycles'] == delta
        assert simulated['sufficient'] == (delta > 0)
    return arrivals, releases


def valid_locks(raw):
    """Observed body and entire I-clear interval per return PC, in cycles."""
    fg = raw['actualForeground']
    ctx, = [v for k,v in fg['completedCalls'].items() if 'senseContextLocked(' in k]
    masks = fg['observedIclearIntervals']
    starts = [a for a,b in masks]
    assert all(a <= b <= x for (a,b), (x,y) in zip(masks, masks[1:]))
    stats = {}
    for c in ctx:
        assert c['allowed'] in (0, 1)
        if not c['allowed']:
            continue
        assert c['minimum'] == 1000
        i = bisect_right(starts, c['start'])-1
        assert i >= 0
        lo, hi = masks[i]
        assert lo <= c['start'] < c['end'] <= hi
        site = stats.setdefault(hex(c['returnPc']), dict(body=Counter(), masked=Counter(), wire=0))
        site['body'][c['end']-c['start']] += 1
        site['masked'][hi-lo] += 1
        site['wire'] += int(1952000 <= c['start'] < 9952000)
    assert stats and sum(v['wire'] for v in stats.values()) > 0
    return stats


def check_loss(p):
    from uart_fifo2 import certify_fifo2
    assert (p['flags'], p['cycle'], p['pc']) == (8, 8914714, '0x2bf90')
    assert (p['head'], p['tail']) == (106, 92)
    assert p['drops'] == [[8913920, 8810]]
    assert p['readback'] == [360, 200., 200., 64.] and p['minHeight'] == 1000
    assert (p['fault'], p['mask'], p['duty']) == (0, 2, 64) and p['guards'] > 4
    assert not p['powered'] and len(p['heaterEdges']) == 28
    assert all(v['high'] == (i % 2 == 0) for i, v in enumerate(p['heaterEdges']))
    assert len(p['grants']) == len(p['deadlines']) == len(p['watchdog']) == 5
    for g, d, w in zip(p['grants'], p['deadlines'], p['watchdog']):
        assert g['duty'] == 64 and g['deadline'] == d['deadline'] == (d['counter'] + 12500) % 65536
        assert d['cycle'] < g['cycle'] < g['maskCycle'] < w['cycle'] and not w['flags'] & 2
    assert len(p['acks']) == len(p['commands']) == 6 and len(p['activations']) == 9
    for i, (cmd, ack) in enumerate(zip(p['commands'], p['acks'])):
        a = 65856 + 14400*i
        assert cmd == dict(line=i+1, queued=0, wireStart=a, bytes=18, lastFrameComplete=a+11496)
        assert ack['line'] == i+1 and ack['bytes'] == 18
        assert cmd['lastFrameComplete'] < ack['wireComplete'] == ack['receivedAt']-640 < 1952000
    reads = p['reads']
    assert [r['id'] for r in reads] == list(range(8810)) + [8811]
    assert all(r['status'] == 0 for r in reads[:-1]) and reads[-1]['status'] == 8
    assert sha256(bytes(b['value'] for b in reads[:108])).hexdigest() == INPUT
    assert len(p['consumed']) == 8796 and (len(reads)-1) % 256 == p['head']
    for i, v in enumerate(p['consumed']):
        assert v['index'] == i % 256 and v['value'] == reads[i]['value']
        assert reads[i]['readComplete'] < v['cycle'] < p['cycle']
    # Reconstruct the entire offered prefix, including the byte absent
    # from the UDR log. Do not zip across the missing ID as a time series.
    arrivals = []
    for i in range(8812):
        j = i-108
        start = (65856 + i//18*14400 + i%18*640 if i < 108
                 else 1952000 + j//4*3200 + j%4*640)
        arrivals.append((start+616, i))
    for v in reads:
        i = v['id']
        assert v['start'] + 616 == v['complete'] == arrivals[i][0]
        assert v['complete'] <= v['readAccess'] < v['readComplete'] < p['cycle']
        if i >= 108:
            assert v['value'] == b';xxxxxx\n'[(i-108) % 8]
    cert = certify_fifo2([], arrivals, [(r['readComplete'], r['id']) for r in reads])
    assert not cert['sufficient'] and not cert['sequenceAndCausalityValid']
    assert cert['firstFailedConstraint'] == FAILED
    assert frozen_witness() == (arrivals[-4:], [(r['readComplete'], r['id']) for r in reads[-3:]])
    assert reads[-4]['readComplete'] == 8911369
    # This failure also exhausts the model's shift register at the next start.
    assert reads[-1]['start'] == p['drops'][0][0] == 8913920
    assert reads[-1]['start'] - reads[8808]['readComplete'] == -51
    ctx, = [v for k, v in p['checks'].items() if 'senseContextLocked(' in k]
    assert all(x['allowed'] and x['minimum'] == 1000 for x in ctx[-2:])
    assert [(x['start'], x['end'], x['returnPc']) for x in ctx[-2:]] == [
        (8909769, 8910123, 0xa26a), (8912562, 8912916, 0xa746)]
    return dict(accepted=False, status='DOR0', lost=8810, gap=-75, untilStart=-51, occupancy=14)


def check_window(p, window):
    # The outer Timer1 call was still open at the first flagged store.
    assert window['live'][-1] == dict(name='Commands::serviceStrainGauge()', start=8906994)
    assert window['cycle'] == p['cycle'] and hex(window['pc']) == p['pc']
    assert window['admissions'][-1]['cycle'] == 8912924 and window['admissions'][-1]['vector'] == 17
    assert window['foreground'][-1] == [8911685,8912924]
    assert [a['pc'] for a in window['admissions'][-2:]] == ['0xa1dc', '0xa50a']
    # 9e0b570 RF2000 only. From return at a1dc to the second thermal
    # entry: no pending transfer (8), nextAt not due (23), millis (21),
    # CALL (5). Even the shortest TWI call costs at least 13+14+9
    # before millis and cannot fit here. No Published event in this call.
    therm, = [v for k, v in p['checks'].items() if 'senseThermalReady(' in k]
    assert therm[-1]['returnPc'] == 0xa4e2
    assert therm[-1]['start'] - window['foreground'][-1][0] == 8+23+21+5 < 13+14+9+21+5
    assert window['masked'][-9:-2] == [
        [8912531,8912924], [8912924,8913234], [8913235,8913799], [8913800,8913854],
        [8913856,8913936], [8913938,8914020], [8914022,8914104]]
    for v, name, begin, end in [(22,'pwm',8913235,8913799), (23,'ovf',8913856,8913936)]:
        row = window[name][-1]
        assert (row['vector'], row['start'], row['end']) == (v, begin, end)
    assert window['pwm'][-1]['due'] == 4160 + 2175*4096 == 8912960
    assert window['ovf'][-1]['due'] == 8912896
    assert window['rxStatus'][-3:] == [[8913968,8808,224],[8914052,8809,224],[8914703,8811,232]]
    lost, = [v for v in window['wire'] if v['id'] == 8810]
    assert lost == dict(id=8810, start=8913280, complete=8913896, value=120, status=0)
    assert p['reads'][8808]['readComplete'] - p['reads'][8808]['complete'] == 308+311+564+57+80+35


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    if len(sys.argv) == 1:
        frozen_witness()
        print(json.dumps(dict(frozenNegative=RED, firstFailedConstraint=FAILED, releaseProof=False)))
        return
    arg = ArgumentParser(description=__doc__)
    for name in ('meter','archive','capture'):
        arg.add_argument(name, type=Path)
    arg.add_argument('--window',type=Path)
    arg.add_argument('--fast', action='store_true')
    opt = arg.parse_args()
    job = ('RF2000', 'sweep', 'on', 75, 940, 0) if opt.fast else JOB
    src = (opt.meter / 'tools/task0032').resolve()
    sys.path.insert(0, str(src))
    frozen_witness()
    import g1_combined_matrix as g
    from g1_rx_uart import margin
    assert sha256(opt.archive.read_bytes()).hexdigest() == g.DIGEST
    meta = json.loads(ZipFile(opt.archive).read('summary.json'))
    assert meta['sha'] == g.SHA and not meta['failures']
    elf = meta['targets']['RF2000']['elf_sha256']
    doc = json.loads(zlib.decompress(opt.capture.read_bytes()))
    assert (doc['testedMerge'], doc['archiveSha256'], doc['elf']) == (g.SHA, g.DIGEST, elf)
    assert (doc['board'], doc['kind'], doc['advance']) == JOB[:3]
    assert doc['credit'] == 127 and not doc['releaseProof']
    w = doc['work']
    assert (w['feed'], w['finishMs'], w['start'], w['advanceMs']) == (job[3], 940, 65536 + job[5], 20)
    assert w['moves'] == [[512, 0, 64]] * 6 and w['powered'] and w['transportStart'] == 1952000
    assert set(doc['sources']) == {k+'.py' for k in (
        'g1_combined_sweep', 'g1_combined_long', 'g1_combined',
        'g1_stream_linked', 'mesh_host_credit', 'mesh_powered')}
    for file, digest in doc['sources'].items():
        assert Path(file).name == file and sha256((src/file).read_bytes()).hexdigest() == digest
    raw, = doc['rows']
    if g.SHA == RED and job == JOB:
        assert sha256(opt.capture.read_bytes()).hexdigest() == RED_CAPTURE
        assert elf == RED_ELF and raw['status'] == 'rx-loss'
        p = raw['loss']
        result = check_loss(p)
        if opt.window:
            assert sha256(opt.window.read_bytes()).hexdigest() == RED_WINDOW
            check_window(p,json.loads(opt.window.read_bytes()))
            result['scheduleChecked'] = True
        for key in ('flags', 'head', 'drops', 'fault'):
            try:
                check_loss(dict(p, **{key: [] if key == 'drops' else p[key] ^ 1}))
            except AssertionError:
                continue
            raise AssertionError('Undetected corruption: ' + key)
    else:
        assert opt.window is None
        verified = g.verify(opt.capture, job, elf)
        assert verified['status'] == 'completed' and verified['rejected'] == 7
        assert verified['motion']['x'] == 3072 and verified['motion']['e']['net'] == 384
        assert not verified['motion']['stops'] and verified['transport']['inputSha256'] == INPUT
        assert verified['transport']['comments'] == 10000 and verified['transport']['binary'] == 108
        assert g.account(raw,160)['internal'] == 3066 and g.controls(raw,160) == 6
        per = raw['actualPeripherals']
        assert per['actualPoweredLease']['finalDuty'] == 64
        assert all(c['value'] == (90 if c['channel'] == 13 else 512) for c in per['adc']['completions'])
        assert not per['adc']['lostResultsWhileLocked'] and not any(per['pendingTicks'].values())
        fg = raw['actualForeground']
        assert fg['temperatureControllers'][0]['currentC'] == 200.
        result = margin(raw, job, verified)
        assert result['gap'] == raw['actualRx']['fifo2Certificate']['minimumObservedPairSlackCycles'] > 0
        result.update(accepted=True, occupancy=verified['transport']['udrToCommitBacklog'],
                      validLocks=valid_locks(raw))
    print(json.dumps(dict(sha=g.SHA, elf=elf, releaseProof=False, **result)))


if __name__ == '__main__':
    main()
