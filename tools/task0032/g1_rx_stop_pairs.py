#!/usr/bin/env python3
"""Read-only, finite AVR replay comparison. Use --data for ci2909.zip, the
bind2909/meter and guard2909/guard-check.json, --legacy for the old
delivery.json and joint/ captures, --root for the new input/checks ZIPs.

Read #289 raw stalls, #17 and each requested checksNN.zip with inputNN.zip.
The latter contain verified summaries, not raw pin or IRQ traces. Never infer
a HIGH duration or number of serviced PWM frames from a summary. The nominal
frame bin is only a phase diagnostic. All times are in CPU clocks (16 MHz),
except explicit Timer3 ticks. No hardware or release claim.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
from zipfile import ZipFile
import zlib

sys.dont_write_bytecode = True
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
KEYS = [(b, f) for b in BOARDS for f in (75, 150)]
MS, TICK, FRAME = 16000, 256, 128*4096


def image(path):
    with path.open('rb') as f:
        digest = sha256()
        for buf in iter(lambda: f.read(1 << 20), b''):
            digest.update(buf)
    with ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        meta = json.loads(z.read('summary.json'))
        assert not meta['failures'] and set(meta['targets']) == set(BOARDS)
        phases, elfs = set(), {}
        for b in BOARDS:
            base = b+'/build/'
            boot = z.read(base+'sketch/FirmwareMain.cpp')
            phase, = re.findall(rb'\bOCR0B\s*=\s*(\d+);', boot)
            phases.add(int(phase))
            hal = z.read(base+'sketch/HAL.cpp')
            assert hal.count(b'PWM_OCR += 64;') == hal.count(b'heaterPwmStep = 2;') == 1
            elfs[b] = sha256(z.read(base+'Repetier.ino.elf')).hexdigest()
            assert elfs[b] == meta['targets'][b]['elf_sha256']
    phase, = phases
    return meta['sha'], digest.hexdigest(), elfs, phase


def heat(doc, ident, captures=None):
    assert (doc['testedMerge'], doc['archiveSha256']) == ident[:2]
    assert doc['releaseProof'] is False and not doc['observedRxLosses'] and not doc['observedProgressFaults']
    rows = {}
    for r in doc['rows']:
        if captures is not None:
            assert captures['joint/'+r['uart']['job']] == r['captureSha256']
        k = tuple(r[v] for v in ('board','kind','advance','feed','offset'))
        assert k not in rows and r['status'] == 'completed'
        h, s = r['heater'], r['service']
        assert h['watchdogGuardCycles'] > 0 and h['leaseGuardTicks'] > 0
        assert s['wrapToAck'] < 16384 and s['pwmToRearm'] < 4032 and s['slack'] > 0
        rows[k] = r
    assert len(rows) == doc['completed'] == 108
    return rows


def timing(c, s, phase, guard=False):
    low, deadline, end = c['pinLow'], c['deadline'], c['boundary']
    assert (s['mask'],s['duty']) == (2,255) and s['idlePairs'] > 0
    assert deadline % TICK == 0 and 199*MS < deadline-c['lastWdr'] <= 200*MS
    assert c['lastWdr'] < c['lastGrant'] <= s['start'] < deadline
    assert s['start'] < low < end and c['heaterLeft'] > 4
    if not guard:  # same finite sticky-flag criterion as g1_progress_stall.check
        assert 0 < low-deadline < 34*MS
    # Warm fixture starts at heater count 204. First frame check after 26
    # increments. Report the nominal grid only, never use it as a deadline.
    epoch = (phase+1)*64 + 26*4096
    index, offset = divmod(low-epoch, FRAME)
    return dict(low=low, ocr5=deadline, lowMinusOCR5=low-deadline,
                lowMinusGuardStart=low-deadline+4*TICK, lowMinusWdr=low-c['lastWdr'],
                lowMinusGrant=low-c['lastGrant'], lowMinusStall=low-s['start'],
                boundaryMinusLow=end-low, timer3LeftTicks=c['heaterLeft'],
                nominalFrameBin=index, nominalOffset=offset, xByCut=c['x'])


def reference(args):
    sys.path.insert(0, str(args.data/'bind2909/meter/tools/task0032'))
    import g1_progress_stall as old
    from g1_rx_joint_check import controls
    from g1_rx_guard_cut import guarded, CASES
    ident = image(args.data/'ci2909.zip')
    rev, digest, elfs, phase = ident
    assert (rev, digest, phase) == (old.SHA, old.DIGEST, 64)
    case = CASES[digest]
    assert rev == case.sha == 'b9137506e93b537b9f9953c8eebf504b9a688bee'
    rows = heat(json.loads((args.legacy/'delivery.json').read_bytes()), ident)
    stops = {}
    for b, f in KEYS:
        path = args.legacy/f'joint/stall-{b}-{f}.z'
        raw = zlib.decompress(path.read_bytes())
        doc = json.loads(raw)
        assert (doc['board'],doc['feed'],doc['sha'],doc['digest'],doc['elf']) == (b,f,rev,digest,elfs[b])
        p, s = doc['cut'], doc['stall']
        assert p['heaterEdges'][0][0] == rows[b,'track','on',f,0]['heater']['rise']
        guard = (b,f) == ('RF2000-X44',150)
        if guard:  # Exact #289 early guard witness, never substitute the +640 input.
            g = json.loads((args.data/'guard2909/guard-check.json').read_bytes())
            assert g['frozen'] == case.raw == sha256(raw).hexdigest() and case.elf == elfs[b]
            assert g['guardRejected'] == 13 and g['shiftedBy'] == 640 and g['expiry']['rejected'] == 7
            assert g['guard'] == guarded(p,s,g['reads'],case,(p['deadline5']+1)*TICK)
            c = dict(pinLow=g['guard']['pinLow'],deadline=g['guard']['compare'],boundary=p['clock'],
                     lastWdr=p['watchdog'][0]['cycle'],lastGrant=p['grants'][-1]['cycle'],
                     heaterLeft=p['deadline3']-p['timer3'],
                     x=sum(v['value'] for v in p['xyzEdges'] if v['generation']>0 and v['axis']=='X'))
        else:
            c = old.verify(path,b,f,elfs[b])['cut']
            assert c == controls(old,doc)
        stops[b,f] = timing(c,s,phase,guard)
    return ident, rows, stops


def candidate(root, n):
    ident = image(root/f'input{n}.zip')
    rev, digest, elfs, phase = ident
    with ZipFile(root/f'checks{n}.zip') as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        part, doc, delivery = (json.loads(z.read(k+'.json')) for k in ('partitions','stalls','delivery'))
    for d in (part,doc):
        assert (d['testedMerge'],d['archiveSha256'],d['releaseProof']) == (rev,digest,False)
    files = [i for p in part['partitions'].values() for i in p['hashes'].items()]
    captures = dict(files)
    assert len(captures) == len(files) == 132
    assert not doc['unverified'], ('requires separate raw witness, cannot pair', doc['unverified'])
    stops = {}
    for r in doc['verified']:
        b, f = r['board'], r['feed']
        assert (b,f) not in stops and r['releaseProof'] is False
        assert (r['sha'],r['digest'],r['elf']) == (rev,digest,elfs[b])
        assert r['captureSha256'] == captures[f'joint/stall-{b}-{f}.z']
        assert r['rejected'] == 7 and r['rejectedPrefix'] == 5
        stops[b,f] = timing(r['cut'],r['stall'],phase)
    assert set(stops) == set(KEYS)
    return ident, heat(delivery,ident,captures), stops


def compare(runs):
    base = runs['289'][1]
    print('All times CPU clocks except T3 ticks. #289 X44/150 early guard, all others sticky.')
    for name, ((rev, digest, _, phase), rows, stops) in runs.items():
        assert rows.keys() == base.keys()
        assert all((r['transport']['inputSha256'],r['heater']['passes']) ==
                   (base[k]['transport']['inputSha256'],base[k]['heater']['passes']) for k,r in rows.items())
        h = [r['heater'] for r in rows.values()]
        s = [r['service'] for r in rows.values()]
        print(f'#{name} B{phase} {rev} {digest}')
        print('  108 powered: passes, min T5 guard, min T3 guard ticks, max thermal, max PWM rearm, max wrap ack, min RX',
              sum(v['passes'] for v in h), min(v['watchdogGuardCycles'] for v in h),
              min(v['leaseGuardTicks'] for v in h), max(v['maxThermalCycles'] for v in h),
              max(v['pwmToRearm'] for v in s), max(v['wrapToAck'] for v in s), min(v['slack'] for v in s))
        print('  8 stalls: min/max LOW-OCR5, max LOW-WDR, max LOW-stall, min T3 left ticks',
              min(v['lowMinusOCR5'] for v in stops.values()),max(v['lowMinusOCR5'] for v in stops.values()),
              max(v['lowMinusWdr'] for v in stops.values()),max(v['lowMinusStall'] for v in stops.values()),
              min(v['timer3LeftTicks'] for v in stops.values()))
    print('board feed run', *runs['289'][2][KEYS[0]], 'deltaLowVs289 deltaLowVs17 deltaLagVs289 deltaLagVs17')
    for k in KEYS:
        for name, (_, _, stops) in runs.items():
            print(*k, name, *stops[k].values(), *(stops[k][m]-runs[ref][2][k][m]
                  for m in ('low','lowMinusOCR5') for ref in ('289','17')))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    a = ArgumentParser(description=__doc__)
    a.add_argument('numbers', nargs='+', type=int)
    a.add_argument('--root', type=Path, default=Path.cwd())
    a.add_argument('--legacy', type=Path, required=True)
    a.add_argument('--data', type=Path, required=True)
    args = a.parse_args()
    runs = {'289': reference(args)}
    for n in dict.fromkeys([17,*args.numbers]):
        assert n != 289
        runs[str(n)] = candidate(args.root,n)
    compare(runs)
