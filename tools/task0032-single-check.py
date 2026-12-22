"""Check the RF2000 pair replay output and separate full and partial workloads.

Use a directory with board-mode-feed-frame logs, latch-X4[245] logs and
cut-board logs. Commands 34/64/92 are one-based frame indices, not G-code
numbers. A normal phase sweep covers the first 20 deadlines. With
--follow the observer also reads the next two bytes, across any host gap.
The optional "margins" check expects full and --follow logs at 90/98/99/100.
"""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction
from math import ceil
import json
import runpy
import sys
import subprocess
from zipfile import ZipFile

D = Path(__file__).parent.resolve()
PAIR = runpy.run_path(str(D/'task0032-single.py'))
DEBT = runpy.run_path(str(D/'task0032-single-debt.py'))
SINGLE, CONTROL = PAIR['BOARDS']
MODES = [('v2-100',6000),('v2-100',5400),('v2-20k',6000),('v2-75',4500),('v2-75',2700)]


def tightest(wire, event):
    """The slowest read need not have the closest second successor."""
    index = event['id']
    by_id = {r['id']: r for r in event['bytes']}
    assert 0 <= index < wire['bytes']-2 and len(by_id) == len(event['bytes'])
    current = by_id[index]
    assert (event['ready'], event['read']) == (current['complete'], current['readComplete'])
    assert event['read'] - event['rx']['start'] == 33
    assert 0 < event['read'] - event['ready'] <= wire['udr']
    assert 0 < event['slack'] == by_id[index+2]['complete'] - event['read'] == wire['fifoSlack']
    return index//22+1


def split_regression(path):
    lines = path.read_text().splitlines()
    assert lines[0] == f'INPUT {SINGLE} v2-100 5940 19e84a502b6069053946c2bf2c234d6aaa28731c048dbcae1d96e5b702ce5fcc'
    event, = [json.loads(l[6:]) for l in lines if l.startswith('PHASE ')]
    data, = [json.loads(l[9:]) for l in lines if l.startswith('JUNCTION ')]
    wire = data['wire']
    assert data['sha'] == PAIR['BASE'] and data['motion'][0]['ACKs_all'] == 256
    assert wire['board'] == SINGLE and wire['bytes'] == 5632
    assert tightest(wire,event) == 62 and event['id'] == 1347 and event['slack'] == 409
    assert wire['udr'] == 931 and wire['worst']['id'] == 2023
    print('MIXED', SINGLE, DEBT['check_print'](data))
    for altered in (dict(event, id=2023), dict(event, slack=408), dict(event, read=event['read']+1)):
        try:
            tightest(wire,altered)
        except (AssertionError, KeyError):
            continue
        raise AssertionError('inconsistent FIFO witness accepted')
    print('Minimum FIFO margin at command 62, longest read at 92, three negative controls PASS')


def phase(path, board, frame, *, expected=None, follow=False):
    lines = path.read_text().splitlines()
    if expected is None:
        expected = f'INPUT {board} v2-100 6000 caab37c7418bade8ec0832794347cc7d50cc7a762680058ade815ee2791d9d39'
    assert lines[0] == expected
    assert lines[-1]=='COMPLETE 640'
    branch, = [l.split() for l in lines if l.startswith('BRANCH ')]
    first = int(branch[2])
    readings = [json.loads(l[7:]) for l in lines if l.startswith('OFFSET ')]
    assert [r['delay'] for r in readings]==list(range(640))
    minima = []
    for row in readings:
        assert row['read']==22 and not row['lost']
        gap, index, complete, end = row['worst']
        local = index - 22*(frame-1)
        assert 0<=local<20 and complete==first+row['delay']+640*local+616
        assert gap==1280+complete-end and 0<gap<1280
        if follow:
            assert len(row['cross']) == 2 and row['shift'] == 0
            assert row['following'] >= first + row['delay'] + 22*640 + 616
            for i,(delta,idx,at,done) in enumerate(row['cross']):
                assert idx == 22*(frame-1)+20+i
                assert at == first + row['delay'] + (20+i)*640 + 616 and done > at
                assert 0 < delta == row['following'] + i*640 - done
                gap = min(gap, delta)
        else:
            assert 'cross' not in row
        minima.append(gap)
    print('FRAME',board,frame,'base',minima[0],'min',min(minima),'at',minima.index(min(minima)),
          'max',max(minima),'shift',max(r['shift'] for r in readings))
    return minima[0]


def check(logs, archive, harness, margins=False):
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=harness,text=True).strip()=='0e71ea8a15103c89ce9c47b9260db9541e0947a2'
    assert not subprocess.check_output(['git','status','--porcelain'],cwd=harness)
    for folder in ('task0032','task0032-planner','task0032-point5','task0034'):
        sys.path.insert(0,str(harness/'tools'/folder))
    reserve = runpy.run_path(str(harness/'tools/task0032-point5/queue_e_reserve.py'))
    reserve['controls']()
    reserve['mixed'].controls()
    digest = PAIR['digest'](archive)
    with ZipFile(archive) as z:
        summary = json.loads(z.read('summary.json'))
        assert summary['sha']==PAIR['BASE'] and not summary['failures']
        for board in (SINGLE,CONTROL):
            assert sha256(z.read(board+'/build/Repetier.ino.hex')).hexdigest()==PAIR['EXPECTED'][board]
            assert sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()==summary['targets'][board]['elf_sha256']
    geometry, results, targets = {}, {}, {}
    samples = [(f'{SINGLE}-{mode}-{f}-0',SINGLE,mode,f) for mode,f in MODES]
    samples.append((f'{CONTROL}-v2-100-6000-0',CONTROL,'v2-100',6000))
    if margins:
        for b in (SINGLE,CONTROL):
            for f in (5940,5880,5400):
                if b != SINGLE or f != 5400:
                    samples.append((f'{b}-v2-100-{f}-0',b,'v2-100',f))
    samples.extend(('latch-'+pin,SINGLE,'v2-100',6000) for pin in ('X42','X44','X45'))
    for label, board, mode, f in samples:
        lines = (logs/label).read_text().splitlines()
        expected = sha256(reserve['replay']['frames'](mode,f)).hexdigest()
        assert lines[0] == f'INPUT {board} {mode} {f} {expected}'
        reports = [json.loads(l[9:]) for l in lines if l.startswith('JUNCTION ')]
        phases = [json.loads(l[6:]) for l in lines if l.startswith('PHASE ')]
        assert len(reports) in (1,2) and len(phases)==len(reports)
        assert [((r['work']['txOrder'] or {}).get('order')) for r in reports] in (
            [None], ['complete-before-store','store-before-complete'])
        if label.startswith('latch-'):
            assert lines.count('LATCH '+label[-3:]+' high throughout, no edges')==len(reports)
        response, = [int(l.split()[3]) for l in (logs/('cut-'+board)).read_text().splitlines()
                     if l.startswith('SERVICE '+board+' response ')]
        block, setup = reserve['service'](36,response)
        targets[label] = []
        for data, event in zip(reports, phases):
            assert data['zip']==digest and data['sha']==PAIR['BASE']
            assert data['elf']==summary['targets'][board]['elf_sha256']
            full, body, _ = data['motion']
            wire, work = data['wire'], data['work']
            assert not wire['releaseProof'] and not work['releaseProof']
            assert len(data['segments'])==256 and work['wire']==expected
            assert work['mode']==mode and wire['board']==work['board']==board
            assert not full['earlier_than_armed'] and not full['above_vmax']
            assert not full['empty_before_tail'] and not wire['earlyEmpty']
            assert full['ACKs_all']==256 and wire['bytes']==5632
            assert wire['queueMax']==40 and wire['ringUpper']<=110 and wire['fifoSlack']>0
            assert wire['pwm']<4032 and wire['ovf']<16384
            assert work['balance']['net']==full['E_net_all']
            DEBT['check_print'](data)
            signature = [s[:3] for s in data['segments']], full['rises'],full['E_net_all']
            assert geometry.setdefault(mode, signature)==signature
            prices = []
            for ratio in (reserve['FIVE'],reserve['UNIT']):
                budget = ceil(Fraction(10*(reserve['UNIT']+ratio)*block,9*reserve['UNIT']))
                price = reserve['price'](data,block,setup,ratio,budget)
                prices.append((budget,price['cap'],price['profileCovered'],price['permilleFree']))
            targets[label].append(tightest(wire,event))
            print(label,round(body['X_mm_s'],3),round(body['cv8_pct'],3),body['max_us'],wire['fifoSlack'],
                  targets[label][-1],full['E_net_all'],full['E_back_all'],full['vmax_max'],prices)
        results[label] = reports
    baseline, = results[f'{SINGLE}-v2-100-6000-0']
    for port in ('X42','X44'):
        assert results['latch-'+port]==[baseline]
    for b in (SINGLE, CONTROL):
        normal, = results[f'{b}-v2-100-6000-0']
        for frame in (34,64,92):
            start = phase(logs/f'{b}-v2-100-6000-{frame}', b, frame)
            if [frame]==targets[f'{b}-v2-100-6000-0']:
                assert start==normal['wire']['fifoSlack']
    if margins:
        split_regression(logs/f'{SINGLE}-v2-100-5940-0')
        for b in (SINGLE,CONTROL):
            for f in (6000,5940,5880,5400):
                label = f'{b}-v2-100-{f}-0'
                frame, = set(targets[label])
                header = (logs/label).read_text().splitlines()[0]
                first = phase(logs/'follow'/f'{b}-v2-100-{f}-{frame}',b,frame,expected=header,follow=True)
                assert all(first == r['wire']['fifoSlack'] for r in results[label])
        print('8 selected commands with all 22 deadlines, 5120 partial phases PASS')
    print('CASES',len(results),'orders',sum(map(len,results.values())),'partial phases',6*640,'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3,4,5):
        raise SystemExit(__doc__)
    if len(sys.argv)==3 and sys.argv[1]=='split':
        split_regression(Path(sys.argv[2]))
    elif len(sys.argv)==5 and sys.argv[1]=='margins':
        check(*(Path(x).resolve() for x in sys.argv[2:]), margins=True)
    elif len(sys.argv)==3:
        raise SystemExit(__doc__)
    elif len(sys.argv)==5:
        assert sys.argv[1]=='phase'
        phase(Path(sys.argv[2]),sys.argv[3],int(sys.argv[4]))
    else:
        check(*(Path(x).resolve() for x in sys.argv[1:]))
