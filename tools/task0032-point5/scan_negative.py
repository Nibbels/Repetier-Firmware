"""One-board mutation witnesses for the scan-period host fixture, #2952.
Arguments: original firmware+tests root, extended tests/task0034-guarded-drive.cpp.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root, amended = map(Path, sys.argv[1:])
fixture = 'task0034-guarded-drive'
cases = [
    ('Motion.cpp', 'direct.directProfile.plateauTicks = scanPeriod;',
     'direct.directProfile.plateauTicks = scanPeriod + 1;', 'guardedIntervalTicks == expectedScanPeriod'),
    ('Motion.cpp', 'const uint32_t scanPeriod = HAL::CPUDivU2(rate);',
     'const uint32_t scanPeriod = HAL::CPUDivU2(rate); (void)HAL::CPUDivU2(rate);', 'scanLookups == lookups+1'),
    ('StepExecutor.cpp', 'return guardedIntervalTicks >> 1;', 'return guardedIntervalTicks;', 'delay =='),
    ('StepExecutor.cpp', 'uint32_t interval = guardedIntervalTicks;', 'uint32_t interval = guardedIntervalTicks + 1;', 'delay =='),
    ('StepExecutor.cpp', 'updateAdvanceSteps(*move,move->stepProfile.vMax);',
     'updateAdvanceSteps(*move,move->stepProfile.vMax - 1);', 'lastAdvanceRate == expectedScanRate'),
]
with tempfile.TemporaryDirectory() as work:
    base = Path(work)
    tests = base/'tests'
    tests.mkdir()
    shutil.copytree(root/'Repetier', base/'Repetier')
    job = tests/(fixture+'.py')
    job.write_text((root/'tests'/job.name).read_text().replace('("RF1000", "RF2000", "RF2000v2", "RF2000-X44")', '("RF1000",)'))
    for source, before, after, guard in cases:
        target = base/'Repetier'/source
        original = target.read_text()
        assert original.count(before) == 1
        target.write_text(original.replace(before, after))
        for filename, reject in [(root/'tests'/(fixture+'.cpp'),False), (amended, True)]:
            shutil.copyfile(filename, tests/(fixture+'.cpp'))
            p = subprocess.run([sys.executable,'-B',job], cwd=base, text=True, capture_output=True)
            if reject:
                assert p.returncode and 'Assertion' in p.stderr and guard in p.stderr, p.stderr
            else:
                assert not p.returncode and 'RF1000 guarded drive replay passed' in p.stdout, (p.stdout,p.stderr)
        target.write_text(original)
        print(before, 'original passed / extension rejected:', guard, flush=True)
