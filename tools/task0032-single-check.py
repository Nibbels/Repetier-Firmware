"""Check the RF2000 pair replay output and separate full and partial workloads.

Use a directory with board-mode-feed-frame logs, latch-X4[245] logs and
cut-board logs. Commands 34/64/92 are one-based frame indices, not G-code
numbers. Only the first 20 bytes in each frame have both future bytes
inside the same train. The phase experiment stops after 22 reads.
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
SINGLE, CONTROL = PAIR['BOARDS']
MODES = [('v2-100',6000),('v2-100',5400),('v2-20k',6000),('v2-75',4500),('v2-75',2700)]


def phase(path, board, frame):
    lines = path.read_text().splitlines()
    assert lines[0] == f'INPUT {board} v2-100 6000 caab37c7418bade8ec0832794347cc7d50cc7a762680058ade815ee2791d9d39'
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
        minima.append(gap)
    print('FRAME',board,frame,'base',minima[0],'min',min(minima),'at',minima.index(min(minima)),
          'max',max(minima),'shift',max(r['shift'] for r in readings))
    return minima[0]


def check(logs, archive, harness):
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
    geometry, results = {}, {}
    samples = [(f'{SINGLE}-{mode}-{f}-0',SINGLE,mode,f) for mode,f in MODES]
    samples.append((f'{CONTROL}-v2-100-6000-0',CONTROL,'v2-100',6000))
    samples.extend(('latch-'+pin,SINGLE,'v2-100',6000) for pin in ('X42','X44','X45'))
    for label, board, mode, f in samples:
        lines = (logs/label).read_text().splitlines()
        expected = sha256(reserve['replay']['frames'](mode,f)).hexdigest()
        assert lines[0] == f'INPUT {board} {mode} {f} {expected}'
        reports = [json.loads(l[9:]) for l in lines if l.startswith('JUNCTION ')]
        assert len(reports) in (1,2)
        assert [((r['work']['txOrder'] or {}).get('order')) for r in reports] in (
            [None], ['complete-before-store','store-before-complete'])
        if label.startswith('latch-'):
            assert lines.count('LATCH '+label[-3:]+' high throughout, no edges')==len(reports)
        response, = [int(l.split()[3]) for l in (logs/('cut-'+board)).read_text().splitlines()
                     if l.startswith('SERVICE '+board+' response ')]
        block, setup = reserve['service'](36,response)
        for data in reports:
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
            signature = [s[:3] for s in data['segments']], full['rises'],full['E_net_all']
            assert geometry.setdefault(mode, signature)==signature
            prices = []
            for ratio in (reserve['FIVE'],reserve['UNIT']):
                budget = ceil(Fraction(10*(reserve['UNIT']+ratio)*block,9*reserve['UNIT']))
                price = reserve['price'](data,block,setup,ratio,budget)
                prices.append((budget,price['cap'],price['profileCovered'],price['permilleFree']))
            print(label,round(body['X_mm_s'],3),round(body['cv8_pct'],3),body['max_us'],wire['fifoSlack'],
                  wire['worst']['id']//22+1,full['E_net_all'],full['E_back_all'],full['vmax_max'],prices)
        results[label] = reports
    baseline, = results[f'{SINGLE}-v2-100-6000-0']
    for port in ('X42','X44'):
        assert results['latch-'+port]==[baseline]
    for b in (SINGLE, CONTROL):
        normal, = results[f'{b}-v2-100-6000-0']
        for frame in (34,64,92):
            start = phase(logs/f'{b}-v2-100-6000-{frame}', b, frame)
            if frame==normal['wire']['worst']['id']//22+1:
                assert start==normal['wire']['fifoSlack']
    print('CASES',len(results),'orders',sum(map(len,results.values())),'partial phases',6*640,'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit(__doc__)
    if len(sys.argv)==5:
        assert sys.argv[1]=='phase'
        phase(Path(sys.argv[2]),sys.argv[3],int(sys.argv[4]))
    else:
        check(*(Path(x).resolve() for x in sys.argv[1:]))
