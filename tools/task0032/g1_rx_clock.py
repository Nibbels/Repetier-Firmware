"""Warm RF2000 phase experiment on Canonical 2901, separate from acceptance.

The compare value moves only the first PWM deadline. The prescaler and
all subsequent linked ISR writes are unchanged. The joint probe starts
the scan divider 34 ticks into its period. Thus tick 5*391 (=1955) fires
both dividers during the stream. This is a local coincidence probe, not
a simulation of the preceding 34 thermal periods.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import zlib

from g1_rx_capture import jobs

IMAGE = '2a9faa7748b776846e344bdc8363e7fd20c6e409'
DIGEST = '3ab3f5e7e3be827c7a788e8b85b8e74f9d0e8d4407d33171e7e2e3d682dc4a1f'
ELF = '4b0215c60050997cb0e12087d24e94e4030a26d323271d18dda63b21c2bdb913'


def cases(series):
    if series == 'fixed':
        return [(b, 0, mode, f, d) for b in (159, 160)
                for mode, f in [('on', 40), ('on', 60), ('off', 60), ('on', 75), ('off', 75)]
                for d in (0, 640, 4096, 16000)]
    assert series == 'ramp'
    ordinary = [(b, 0, j[2], j[3], j[5]) for b in (159, 160)
                for _, j in jobs(None, 'ramp')]
    joint = [(b, 34, 'on', 60, d) for b in (64, 159, 160) for d in (0, 16000, 16080)]
    controls = [(148, 0, 'on', 60, d) for d in (16000, 16080)]
    return ordinary + joint + controls


def prepare(src, dst, b, seed):
    assert b in (64, 148, 159, 160) and seed in (0, 34)
    shutil.copytree(src.parents[1], dst.parents[1], ignore=shutil.ignore_patterns('.git', '__pycache__'))
    replacements = {
        'peripheral_fixture.py': [
            ('ocr=(0, 64)', f'ocr=(0, {b})'),
            ('0x48: 64,', f'0x48: {b},'),
            ('timer0Ocr=[0, 64]', f'timer0Ocr=[0, {b}]')],
        'g1_ratio_services.py': [
            ('range(4160,end+1,4096)', f'range({64*(b+1)},end+1,4096)')]}
    if seed:
        assert (seed + 391*5) % 39 == 0
        replacements['peripheral_fixture.py'] += [
            ('self.initial = dict(sharedTimerPrescalerPhase=timer_phase,',
             "assert c.symget('__vector_22::counter10Periodical') == 0\n"
             f"        c.symput('__vector_22::counter10Periodical', {seed})\n"
             f"        self.initial = dict(scanSeed={seed}, sharedTimerPrescalerPhase=timer_phase,"),
            ("'__vector_22::counter10Periodical') == pwm % 39",
             f"'__vector_22::counter10Periodical') == ({seed}+pwm) % 39")]
    for name, changes in replacements.items():
        p = dst / name
        s = p.read_text()
        for old, new in changes:
            assert s.count(old) == 1
            s = s.replace(old, new)
        compile(s, str(p), 'exec')
        p.write_text(s)


def single(a, case, evidence, bench, out):
    b, seed, mode, feed, off = case
    sys.path.insert(0, str(bench.resolve()))
    import g1_combined_matrix as g
    from g1_rx_uart import margin
    assert (g.SHA, g.DIGEST) == (IMAGE, DIGEST)
    assert g.HERE == bench.resolve()
    job = ('RF2000', 'sweep', mode, feed, 940, off)
    path = out / g.name(job)
    subprocess.run([sys.executable, '-B', bench/'g1_combined_sweep.py', '--archive', a.archive,
                    '--evidence', evidence, '--advance', mode, '--feed', str(feed),
                    '--offset', str(off), '--out', path], check=True)
    raw, = json.loads(zlib.decompress(path.read_bytes()))['rows']
    result = g.verify(path, job, ELF)
    stats = dict(adc=a.series, B=b, seed=seed, mode=mode, feed=feed, offset=off, sha=g.SHA,
                 **margin(raw, job, result), capture=result['captureSha256'], releaseProof=False)
    if result['status'] == 'completed':
        p = raw['actualPeripherals']
        pwm = p['actualPwmServices']
        assert p['initialState']['timer0Ocr'] == [0, b]
        assert p['initialState'].get('scanSeed', 0) == seed
        assert [x['due'] for x in pwm] == list(range(64*(b+1), raw['elapsedCycles']+1, 4096))
        assert not raw['actualRx']['dorEvents']
        motion = result['motion']
        assert motion['x'] == 3072 and motion['e']['net'] == 384 and not motion['stops']
        assert all(c['value'] == 512-(0 if a.series == 'fixed' else (c['cycle']+800000)//1600000)
                   for c in p['adc']['completions'])
        if seed:
            collision = pwm[1954]
            assert motion['first'] < collision['due'] < motion['last']
            assert 122*16000 < collision['due'] < 622*16000
            stats['collision'] = collision
        stats.update(peak=result['transport']['udrToCommitBacklog'],
                     rearm=p['maximumObservedPwmRearmCycles'], stamp=result['transport']['inputSha256'])
    else:
        stats.update(loss=result['loss']['offered'], peak=result['loss']['offered']-result['loss']['consumed'])
    print(json.dumps(stats), flush=True)
    dest = a.out / ('-'.join(map(str, (a.series, *case))) + '.json')
    with dest.open('x') as f:
        json.dump(stats, f)


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('meter', type=Path)
    arg.add_argument('archive', type=Path)
    arg.add_argument('out', type=Path)
    arg.add_argument('series', choices=('ramp','fixed'))
    arg.add_argument('part', type=int)
    arg.add_argument('parts', type=int)
    arg.add_argument('--one', type=Path, help='Internal subprocess. Extracted evidence root.')
    arg.add_argument('--workers', type=int, default=3)
    a = arg.parse_args()
    todo = cases(a.series)
    assert len(set(todo)) == len(todo) == (67 if a.series == 'ramp' else 40)
    assert 0 <= a.part < a.parts <= len(todo)
    assert sha256(a.archive.read_bytes()).hexdigest() == DIGEST
    with ZipFile(a.archive) as z, TemporaryDirectory() as work:
        meta = json.loads(z.read('summary.json'))
        assert meta['sha'] == IMAGE and not meta['failures']
        assert meta['targets']['RF2000']['elf_sha256'] == ELF
        evidence = Path(work)
        a.out.mkdir(exist_ok=True, parents=True)
        if a.one:
            assert a.parts == len(todo)
            case = todo[a.part]
            bench = evidence/'meter/tools/task0032'
            prepare(a.meter/'tools/task0032', bench, *case[:2])
            single(a, case, a.one, bench, evidence)
            return
        z.extractall(evidence)
        def run(i):
            return subprocess.call([sys.executable, '-B', __file__, a.meter, a.archive, a.out,
                                    a.series, str(i), str(len(todo)), '--one', evidence])
        with ThreadPoolExecutor(a.workers) as pool:
            codes = list(pool.map(run, range(a.part, len(todo), a.parts)))
        assert not any(codes), codes


if __name__ == '__main__':
    main()
