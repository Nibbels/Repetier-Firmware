"""X44 #2997/#1433 consumer census and updated host regressions.
Inputs: clean 1b16d032 checkout, clean 22defc36 checkout, 2997.zip, 1433.zip.
Use Python 3.11+ with assertions, Git, GNU C++ and the trusted CI sources.
"""
from pathlib import Path
import json
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import solo_consumer_pair as pair
from solo_build_print import BUILD, CANONICAL, NATIVE

base, scope = pair.base, pair.scope
INPUT = '3d3ed5f4322a64cf9137ae9d0ef8cd89ecba8fc2ef1888fdcbed6cfe56517dfb'
ADV = 'tools/task0032/advance-potential-replay.py'
CASES = 'tools/task0032/current-direct-energy-cases.inc'
DIRECT = 'tools/task0032/current-direct-energy-replay.py'


def sources(root,sha):
    def git(*args):
        return check_output(['git',*args],cwd=root,text=True)
    assert git('rev-parse','HEAD').strip() == sha and not git('status','--porcelain')
    tree = {v.split('\t',1)[1]:v.split()[2] for v in git('ls-tree','-r','HEAD').splitlines()}
    data, prior = scope.sources(root)
    assert len(data) == 694
    extra = {k for k in tree if k.startswith('tests/')} | {
        'research/task0043/first-model-command.py','tools/task0034/renew-bound.py',
        'tools/task0034/recovery-link.py','tools/task0034/verified-build.py'}
    bound = data.keys() | extra
    assert len(bound) == 852
    pins = {k:scope.blob((root/k).read_bytes()) for k in bound}
    assert all(tree[k] == pins[k] for k in bound)
    return data,prior,pins


def replays(root,ci,data):
    manifest = data['.github/workflows/firmware-check.yml']
    assert all(b'python3 '+p.encode()+b' --source Repetier' in manifest for p in (ADV,DIRECT))
    assert b"(HERE/'current-direct-energy-cases.inc').read_text()" in data[DIRECT]
    assert b'repeatedLead();' in data[ADV] and b'queueBrakeTrial(uint8_t primary' in data[CASES]
    prefix = 'task0032/direct-energy-host'
    source = ci.read(prefix+'/direct-energy-replay.cpp')
    assert source.endswith(data[CASES])
    command = [sys.executable,'-B']
    first = check_output(command+[ADV,'--source','Repetier'],cwd=root)
    assert first == ci.read('task0032/advance-potential-replay.log')
    assert b'4 repeated fractional lead interleavings PASS' in first
    with TemporaryDirectory() as work:
        second = check_output(command+[DIRECT,'--source','Repetier','--candidate','Repetier',
                                       '--out',work],cwd=root)
        assert second == ci.read(prefix+'.log')
        for file in ('actual.inc','direct-energy-replay.cpp',*(k+'.log' for k in pair.BOARDS)):
            assert (Path(work)/file).read_bytes() == ci.read(prefix+'/'+file),file
        assert b'braking: 56 requests' in (Path(work)/(base.BOARD+'.log')).read_bytes()
    print('BUILD_REGRESSIONS lead=4 brake=56 archived-source-and-traces=matched',flush=True)


def transferred(root,ci):
    from concurrent.futures import ThreadPoolExecutor
    # Compare complete host output as well as a witness per transferred
    # case. Never infer test execution from membership in a source ZIP.
    cases = {
        'task0044-grid': (b'PASS 24 ramp paths, 26186 slots, 63 joins, 9 re-arms',1),
        'task0032-queue-junction': (b'1440 shared projections and five single-boundary cases PASS',1),
        'heater-lease-integrated': (b'ADC consume before release: 32 freshness, wrap, age and saved-I cases PASS',2),
        'task0032-twi-peripheral': (b'PASS: ADS first status bit at +43, +51 and +146, both orders and branch-specific TX ties',1)}

    def replay(name):
        return check_output([sys.executable,'-B',root/'tests'/(name+'.py')],cwd=root)

    with ThreadPoolExecutor(max_workers=4) as pool:
        for name,log in zip(cases,pool.map(replay,cases),strict=True):
            token,n = cases[name]
            assert log == ci.read('host/'+name+'.txt') and log.count(token) == n,name
            print('BUILD_TRANSFER',name,len(log),n,flush=True)


def run(original,root,a,b):
    _,_,old = sources(original,pair.OLD)
    with patch.object(base,'SHA',BUILD), patch.object(base,'INPUT',INPUT):
        data,prior,pins = sources(root,BUILD)
        assert pins.keys() == old.keys()
        assert {k for k in pins if pins[k] != old[k]} == {ADV,CASES}
        base.archive(a,CANONICAL)
        base.archive(b,NATIVE)
        with ZipFile(a) as ci, ZipFile(b) as native:
            base.sketch(ci,data)
            ar,local = pair.dependencies(ci,False)
            nr,other = pair.dependencies(native,True)
            assert len(ar)+len(nr) == 512 and local == other
            assert all('Repetier/'+x in pins for files in local.values() for x in files)
            headers={Path(k).name for k in data if k.startswith('Repetier/') and k.endswith('.h')}
            assert headers.difference(*local.values()) == {'RF1000.h','PreparedStepCadence.h','RampArithmetic.h'}
            assert scope.historical(data) and scope.workflows(data)
            assert base.bundle(ci,data) and base.evidence(ci,data)
            assert base.host(ci,base.selected(root)) and scope.host(data,prior,ci)
            line = (root/pair.UI).read_bytes().splitlines()[105]
            assert b'UIDisplay::executeAction' in line
            assert len(pair.host(ci,BUILD,line)) == 262
            report = json.loads(ci.read('task0032/linked-decimal32.json'))['boards'][base.BOARD]
            print('BUILD_CENSUS 852 inputs 2 changes 254 tests 3 workflows 512 depfiles 3669 local',flush=True)
            transferred(root,ci)
            replays(root,ci,data)
    pair.silent_probes(root,data)
    pair.decimal(root,a,b,report)
    print('BUILD_CONSUMERS',BUILD,'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
