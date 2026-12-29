"""One offline invocation for the RX models, X/Z inventory, P0 and native pair.

See solo_auto.md for the retained scope of each check. Requires only local
inputs. No download, workflow run, firmware writes or hardware connection.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest,sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import solo_auto_cache as cache
import solo_auto_inventory as inventory

BOARDS = {'RF1000','RF2000','RF2000v2','RF2000-X44'}
SHARED = {
    'canonicalAllHostAndAvr',
    'reviewedHostInventory',
    'noAdditionalLifetimeExclusions',
    'completeBoardSet',
}
BOARD_CHECKS = {
    'exactReviewedSourceElfMmio',
    'crtAndSwitchTargets',
    'allForegroundAdmissionComponentsClosed',
    'terminalOffDominance',
    'allIrqAdmissionComponentsClosed',
    'renewalGuard',
    'progressCheckToPublication',
    'physicalGpioCutAndComposedResponse',
    'conservativeStackAndSram',
    'recoveryAndWatchdog',
    'separateThroughputEvidence',
}
COMPARISON = {
    'core archive member even with recomputed map digest',
    'native Arduino header dependency',
    'native object hash mismatch',
    'unexpected executable byte',
    'changed far-jump destination multiset',
    'changed constructor destination',
}
HERE = Path(__file__).resolve().parent


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def members(path,revision,native):
    hashes = {}
    with ZipFile(path) as z:
        assert len(z.namelist())==len(set(z.namelist())) and z.testzip() is None
        doc = json.loads(z.read('summary.json'))
        assert doc['sha']==revision and not doc['failures']
        assert doc['targets'].keys()==BOARDS
        for board,row in doc['targets'].items():
            files = {'Repetier.ino.elf':row['elf_sha256'], **row['image_sha256']}
            assert len(files)==(3 if native else 5)
            for name,expected in files.items():
                key = board+'/build/'+name
                actual = sha256(z.read(key)).hexdigest()
                assert actual==expected
                hashes[key] = actual
            assert sha256(z.read(board+'/build/firmware.map')).hexdigest()==row['map_sha256']
            key = board+'/recovery-text.bin'
            hashes[key] = sha256(z.read(key)).hexdigest()
    return hashes


def check_p0(result,revision,zip_hash):
    assert result['merge']==revision and result['archiveSha256']==zip_hash
    assert result['releaseProof'] and not result['archiveFailures']
    gate = result['p0SoftwareGate']
    assert gate['releaseProof'] and not gate['physicalAcceptance']
    assert gate['boardChecks'].keys()==BOARDS
    assert gate['sharedChecks'].keys()==SHARED
    tests = [*gate['sharedChecks'].values()]
    for row in gate['boardChecks'].values():
        assert row.keys()==BOARD_CHECKS
        tests.extend(row.values())
    assert len(tests)==48 and all(x is True for x in tests)
    # The archived pre-scan application has the earlier 260-log manifest.
    historical = (revision,zip_hash)==(cache.SOURCE,inventory.DURABLE[0])
    assert gate['negativeMutationCases']>=(414 if historical else 417)
    return dict(passed=len(tests),negative=gate['negativeMutationCases'],physicalAcceptance=False)


def check_native(result,revision,pair):
    assert result['testedMerge']==revision
    assert (result['arduinoSha256'],result['nativeSha256'])==pair
    assert result['boards'].keys()==BOARDS and len(result['negativeChecks'])>=6
    assert COMPARISON<=set(result['negativeChecks'])
    assert all(row['allDifferencesResolved'] is True for row in result['boards'].values())
    return dict(changedBytes={k:v['changedBytes'] for k,v in result['boards'].items()},
                negative=len(result['negativeChecks']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source','observer','integration','inputs','cache','arduino','native'):
        parser.add_argument(name,type=lambda s:Path(s).resolve())
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--refresh',action='store_true')
    args = parser.parse_args()
    if not __debug__ or args.report.suffix!='.json':
        parser.error('use enabled assertions and a .json output file')
    a,n = args.arduino,args.native
    pair = digest(a),digest(n)
    historical = pair==inventory.DURABLE
    if not historical and pair not in inventory.ARCHIVES:
        raise ValueError('unreviewed or swapped archive pair')
    revision = inventory.BASES[pair] if historical else inventory.ARCHIVES[pair]
    reference = (args.inputs/'2995.zip',args.inputs/'1431.zip')
    if tuple(map(digest,reference))!=inventory.DURABLE:
        raise ValueError('unreviewed reference pair')
    def dependencies():
        return {p.name:digest(p) for p in HERE.glob('solo_auto_*.py')
                if not p.name.endswith('_test.py')}
    scripts = dependencies()
    def checkout():
        def git(*cmd):
            return subprocess.check_output(['git',*cmd],cwd=args.integration,text=True).strip()
        assert not git('status','--porcelain','--untracked-files=all','--','tools','Repetier')
        return git('rev-parse','HEAD')
    head = checkout()
    python = sys.executable
    assert head=='c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
    def execute(script,*argv):
        cmd = [python,'-B',script,*argv]
        return subprocess.check_output(cmd,cwd=args.integration)

    # External programs have separate module state. Only the two independent
    # integration checks run alongside the respective research process pools.
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(2) as pool:
        rx = Path(tmp)/'rx.json'
        p0 = pool.submit(execute,'tools/task0034/global-a73-evidence.py',a,pair[0],revision,
                         '--linked','--require-p0-proof')
        native = pool.submit(execute,'tools/task0039-compare-builds.py',a,pair[0],n,pair[1])
        images = [members(p,revision,i) for i,p in enumerate((a,n))]
        print('PAIR_MEMBERS',*[len(x) for x in images],flush=True)
        args_rx = ['--verify','--report',rx]
        if not historical:
            args_rx.extend(['--candidate',a])
        if args.refresh:
            args_rx.append('--refresh')
        log = execute(HERE/'solo_auto_run.py',args.source,args.observer,reference[0],
                      args.cache,*args_rx)
        assert log.splitlines()[-1].split()==[b'RX_REPORT',digest(rx).encode(),b'releaseProof=False']
        result = json.loads(rx.read_bytes())
        assert len(result['models'])==12 and result['independentChecks']
        assert not result['runHistory'] and not result['releaseProof']
        print('RX_VERIFIED',digest(rx),flush=True)
        batch = reference if historical else (*reference,a,n)
        out = execute(HERE/'solo_auto_inventory.py','--pending',*batch)
        todo,wait,line = out.decode().splitlines()[-3:]
        assert todo.startswith('X44_PENDING ')
        pending = json.loads(todo.split(' ',1)[1])
        amounts = tuple(sum(len(row[k]) for row in pending) for k in ('stores','loads'))
        assert amounts==(11,127)
        assert wait==f'X44_E_WAIT {len(batch)} (((0, 36, 40), 2470), 11) releaseProof=False'
        assert line==f'X44_XZ_MATCH {len(batch)} controlsPerImage 170 remaining {amounts} releaseProof=False'
        print(line,flush=True)
        canonical,comparison = p0.result(),native.result()
        check = check_p0(json.loads(canonical),revision,pair[0])
        target = check_native(json.loads(comparison),revision,pair)
        assert pair==(digest(a),digest(n)) and checkout()==head
        assert tuple(map(digest,reference))==inventory.DURABLE
        assert scripts==dependencies()
        result.update(verifierScripts=scripts,integration=head,revision=revision,archives=pair,images=images,
                      xz=line,pendingXZ=pending,cooldown=wait,p0=check,native=target,p0Sha256=sha256(canonical).hexdigest(),
                      nativeSha256=sha256(comparison).hexdigest(),rxSha256=digest(rx),
                      verifier=digest(Path(__file__)),inventory=digest(Path(inventory.__file__)))
        cache.atomic(args.report.resolve(),cache.encode(result)+b'\n')
        print('PAIR_VERIFIED',check,target,digest(args.report),'releaseProof=False')


if __name__=='__main__':
    main()
