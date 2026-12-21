"""Restrict the H1 positive-base allowance to ordinary queued host steps.

Pass the same production tree as task0032-e-base.py. A disposable overlay
latches the source of each admitted base/ECMP transaction under the existing
lock. Lead updates preserve that provenance. Compare unchanged, broad and
host-only owner behavior on the 18 existing functional scenarios. Then check
that all ordinary queue rows still agree with the broad allowance.
No AVR timing, binary layout, SRAM qualification or release claim.
"""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch

probe = runpy.run_path(str(Path(__file__).with_name('task0032-e-base.py')))
sub = probe['sub']
SCENARIOS = (
    'advance-heater-expiry', 'advance-timer', 'advance-mode', 'advance-cancel',
    'controlled-stop', 'direct-stop-positive', 'direct-stop-negative', 'direct-stop-terminal',
    'stop-drain-wait', 'stop-drain-pause', 'motion-wait', 'pressure-advance-pause',
    'advance-output', 'advance-profile', 'substep-extrusion', 'pause-manual-e-advance',
    'ecmp-stepping', 'queue-grid',
)


def owner(body):
    key = '    volatile uint8_t inhibitMask_ = 0;'
    body = sub(body,key,key+'\n    volatile bool queuedBase_ = false;')
    key = '    INLINE void addSteps(int16_t steps) {'
    body = sub(body,key,'''    INLINE void markBaseOwner(bool ordinaryHost) {
        queuedBase_=ordinaryHost;
    }
''' + key)
    body = sub(body,'        pendingSteps_ = 0;', '        queuedBase_ = false;\n        pendingSteps_ = 0;')
    return sub(body,'void resetDirection() { direction_ = 0;',
               'void resetDirection() { queuedBase_=false; direction_ = 0;')


def executor(body):
    key = '                const int8_t dir = forward ? 1 : -1;'
    return sub(body,key,key+'''
                Printer::extrusionOutput.markBaseOwner(forQueue && (move->joinFlags & FLAG_JOIN_HOST));''')


def single_policy(body,method):
    if method=='original':
        return body
    grant = 'pending>leadSteps_'
    if method=='queue':
        body = owner(body)
        grant = 'queuedBase_ && '+grant
    key = 'pending <= -2 || draining_;'
    return sub(body,key,key[:-1]+' || ('+grant+');')


def three_modes(body):
    return sub(probe['owner'](owner(body)), 'testMode==1 && pending>leadSteps_',
               'testMode==1 && queuedBase_ && pending>leadSteps_')


def check_existing(tmp,root):
    tests = tmp/'tests'
    tests.mkdir()
    for src in (root/'tests').iterdir():
        if src.name!='pause-sense-offset.py':
            (tests/src.name).symlink_to(src)
    script = (root/'tests/pause-sense-offset.py').read_text()
    start = script.index('        for scenario in (')
    stop = script.index('if __name__',start)
    # Keep extraction, compilation and the actual production scenarios intact.
    # An intentional assertion failure must not hide the other results.
    script = script[:start]+'        for scenario in '+repr(SCENARIOS)+''':
            ret=subprocess.run([str(executable),scenario],timeout=10,cwd=build,capture_output=True,text=True)
            print("result",scenario,ret.returncode)
            if ret.returncode:
                print(ret.stderr.strip())
''' + script[stop:]
    (tests/'pause-sense-offset.py').write_text(script)
    for method in ('original','broad','queue'):
        for name,edit in [('ExtrusionOutput.h',lambda s:single_policy(s,method)),
                          ('StepExecutor.cpp',lambda s:executor(s) if method=='queue' else s)]:
            (tmp/'Repetier'/name).write_text(edit((root/'Repetier'/name).read_text()))
        out = subprocess.check_output([sys.executable,'-B',tests/'pause-sense-offset.py'],cwd=tmp,text=True)
        items = [line.split()[1:] for line in out.splitlines() if line.startswith('result ')]
        assert tuple(name for name,code in items)==SCENARIOS
        failed = [name for name,code in items if int(code)]
        if method=='broad':
            assert failed==['advance-timer'] and '!fireAdvanceCompare() && advance.pendingSteps() == 1' in out
        else:
            assert not failed,(method,out)
        print(method,'passed',len(SCENARIOS)-len(failed),'expected rejection',failed)


def main():
    root = probe['base']['ROOT']
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        for folder in ('research','tools'):
            (tmp/folder).symlink_to(root/folder)
        (tmp/'Repetier').mkdir()
        for src in (root/'Repetier').iterdir():
            if src.name not in ('ExtrusionOutput.h','StepExecutor.cpp'):
                (tmp/'Repetier'/src.name).symlink_to(src)
        check_existing(tmp,root)
        (tmp/"tests/pause-sense-offset.py").write_text((root/"tests/pause-sense-offset.py").read_text())
        # Reuse the executor with source tagging and the unmodified host
        # test runner. Each replay makes its own temporary copy.
        series = list(probe['base']['trials']())
        run = probe['run']
        original = list(run(root,series))
        with patch.dict(run.__globals__,owner=three_modes):
            # run() uses the original header as the input of three_modes().
            (tmp/'Repetier/ExtrusionOutput.h').write_text((root/'Repetier/ExtrusionOutput.h').read_text())
            current = list(run(tmp,series))
        assert len(original)==1044 and original==current
        print(len(current),'identical rows with ordinary host ownership')


if __name__=='__main__':
    main()
