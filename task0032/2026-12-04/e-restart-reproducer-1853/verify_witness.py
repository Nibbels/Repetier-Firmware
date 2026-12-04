#!/usr/bin/env python3
"""Run the immutable S3.131 witness or the fixed input on supplied linked artifacts."""
import argparse
import hashlib
import importlib.util
import json
import sys
import zipfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--linked-zip', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--predecessor', action='store_true')
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    drivers = args.source.resolve() / 'tools/task0032'
    sys.path.insert(0, str(drivers))
    spec = importlib.util.spec_from_file_location('debt', drivers / 'advance-debt-linked.py')
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    mod = driver.load_energy().load_interpreter(args.evidence)
    from reset_replay import one_reset_case, replay_reset_start

    board = 'RF2000v2'
    summary = json.loads((args.evidence / 'summary.json').read_text())
    assert not summary['failures']
    with zipfile.ZipFile(args.linked_zip) as archive:
        for name in ('disassembly.txt', 'symbols.txt', 'build/Repetier.ino.hex'):
            assert archive.read(board + '/' + name) == (args.evidence / board / name).read_bytes()
    digest = hashlib.sha256((args.evidence / board / 'build/Repetier.ino.elf').read_bytes()).hexdigest()
    assert digest == summary['targets'][board]['elf_sha256']
    image = mod.Image(args.linked_zip, board)
    if args.predecessor:
        assert summary['sha'] == '58d3cee774b2fbb86f8279124ae70f1d27a68e18'
        assert digest == 'acda3f1dde38d620db4574709bb6012658c1b0e9eabefbfc40a720b600ce928c'
        cases = [one_reset_case(mod, image, mode) for mode in ('cancel-old-match', 'retain-old-match')]
        cancel, retain = cases
        assert [len(row['retargets']) for row in cases] == [1, 2]
        assert [cancel['gaps'][0], retain['gaps'][0]] == [640, 261]
        assert retain['gaps'][0] * retain['feedStepsPerSecond'] < 16000000
        assert retain['gaps'][0] < retain['calibratedMinimumCycles'] == 320
    else:
        cases = replay_reset_start(mod, image)
    result = dict(candidate=summary['sha'], board=board, elfSha256=digest, cases=cases, releaseProof=False)
    args.out.write_text(json.dumps(result, indent=2) + '\n')
    keys = ('mode', 'gaps', 'signedPulses', 'finalPending')
    print(json.dumps({key: [row[key] for row in cases] for key in keys}))


if __name__ == '__main__':
    main()
