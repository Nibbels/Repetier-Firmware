"""Build the two native recovery targets, then audit all application differences.

Arguments are the clean production checkout, the new output directory,
the AVR compiler bin directory, the Mega bootloader HEX and the matching
Arduino diagnostic ZIP from task0032-single.py.
"""
import contextlib
import io
from pathlib import Path
import runpy
import subprocess
import sys
import json
from unittest.mock import patch

D = Path(__file__).parent.resolve()
PAIR = runpy.run_path(str(D/'task0032-single.py'))


def run(root, out, compiler, boot):
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip() == PAIR['BASE']
    path = root/'tools/task0039-native-build.py'
    native = runpy.run_path(str(path))
    targets = native['baseline'].TARGETS
    flags = ['DEVICE_TYPE_RF2000', 'NUM_EXTRUDER=1']
    assert targets[PAIR['CONTROL']] == flags+['EXT0_EXTRUDER_COOLER_PIN=X44_PIN']
    args = [str(path), str(out), '--avr-bin', str(compiler), '--bootloader', str(boot)]
    for board in PAIR['BOARDS']:
        args += ['--board', board]
    with patch.dict(targets, {PAIR['SINGLE']:flags}), patch.object(sys,'argv',args):
        assert not native['main']()
    report = json.loads((out/'summary.json').read_text())
    assert report['sha']==PAIR['BASE'] and not report['failures']
    for board in PAIR['BOARDS']:
        stats = report['targets'][board]
        assert stats['recovery_verification']['boot_replay']['cases'] == 36
        hexdigest = PAIR['digest'](out/board/'build/Repetier.ino.hex')
        print('NATIVE',board,'HEX',hexdigest,'same HEX as Arduino',hexdigest==PAIR['EXPECTED'][board])


def compare(root, out, arduino):
    path = root/'tools/task0039-compare-builds.py'
    native = out.with_suffix('.zip')
    PAIR['pack'](out, native)
    # Scope the comparator to our two boards, both with four PWM duties.
    # Preserve the linked startup checks, table decoding and fault controls.
    source = path.read_text()
    for before, after in (
            ('BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")',
             'BOARDS = '+repr(PAIR['BOARDS'])),
            ('("RF1000","RF2000-X44")', '("RF1000","RF2000-X44","RF2000-Single")')):
        assert source.count(before)==1
        source = source.replace(before, after)
    args = [str(path), str(arduino), PAIR['digest'](arduino),
            str(native), PAIR['digest'](native)]
    buf = io.StringIO()
    with patch.object(sys, 'argv', args), contextlib.redirect_stdout(buf):
        exec(compile(source, str(path), 'exec'), dict(__name__='__main__', __file__=str(path)))
    report = json.loads(buf.getvalue())
    assert report['testedMerge'] == PAIR['BASE']
    for board in PAIR['BOARDS']:
        item = report['boards'][board]
        assert item['allDifferencesResolved']
        print('RESOLVED', board, item['changedBytes'], 'bytes', item['switchTables'], 'tables',
              item['startupCallbackRelocations'], 'startup references')
    print('NEGATIVE', report['negativeChecks'])


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    root, out, compiler, boot, arduino = (Path(x).resolve() for x in sys.argv[1:])
    run(root, out, compiler, boot)
    compare(root, out, arduino)
