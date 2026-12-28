"""Generate isolated X44 probes only. Same clean inputs as solo_guard_build."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_guard_build as tail


def generate(src, tree, group, policy):
    assert group == 1 and policy in ('split', 'double')
    tail.generate(src, tree, group, 'four')
    path = tree / 'Repetier/StepExecutor.cpp'
    text = path.read_text()
    anchor = '            // Queue overtravel belongs to the frozen print path.'
    assert text.count(anchor) == 1
    check, window = tail.GUARD[tail.GUARD.index('    if ('):].splitlines()
    lines = [check, window]
    if policy == 'double':
        lines = [check + ' {', window, '    ' + check, '    ' + window, '    }']
    block = '#ifdef __AVR__\n' + ''.join('        ' + line + '\n' for line in lines) + '#endif\n'
    path.write_text(text.replace(anchor, block + anchor))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir split|double')
    with patch.object(tail.base, 'generate', generate):
        tail.base.build(*(Path(x).resolve() for x in sys.argv[1:4]), 1, sys.argv[4])
