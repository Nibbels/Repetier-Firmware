#!/usr/bin/env python3
"""Apply the stock contextual stack and IRQ diagnostics to one verified native build."""
import argparse
import json
from pathlib import Path
import runpy
import sys


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('board')
    a = p.parse_args()
    repo = a.repo.resolve()
    out = a.output
    board = a.board
    sys.dont_write_bytecode = True
    tools = repo / 'tools/task0034'
    sys.path.insert(0, str(tools))
    context = runpy.run_path(str(tools / 'contextual-stack-diagnostic.py'))
    irq = runpy.run_path(str(tools / 'irq-mask-cfg.py'))
    # The native build compiles directly from Repetier/. Arduino CI archives
    # copies under <board>/build/sketch/. Present actual native sources there.
    source_paths = {f'{board}/build/sketch/{p.name}': p for p in (repo / 'Repetier').iterdir() if p.is_file()}

    class NativeFiles:
        @staticmethod
        def namelist():
            return list(source_paths)

        @staticmethod
        def read(name):
            return (source_paths[name] if name in source_paths else out / name).read_bytes()

    images = NativeFiles()
    stack = context['inventory'](images, board, False, False)
    interrupt = irq['inventory'](images, board, True)
    nested = interrupt[17]['stackBytesIncludingPc'] + max(v['stackBytesIncludingPc'] for k, v in interrupt.items() if k != 17)
    summary = json.loads((out / 'summary.json').read_text())
    assert not summary['failures'] and summary['profile'] == 'native-avr-recovery'
    free = summary['targets'][board]['sram_remaining_before_stack_bytes']
    print(json.dumps({'sha': summary['sha'], 'board': board, 'staticFree': free, 'foreground': stack['diagnosticBytes'],
                      'nestedIrq': nested, 'conditionalFree': free - stack['diagnosticBytes'] - nested,
                      'witness': stack['witness']}, indent=2))


if __name__ == '__main__':
    main()
