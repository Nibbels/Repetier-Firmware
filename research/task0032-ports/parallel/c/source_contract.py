"""Recheck both source revisions and the sender without importing AVR times.

Supply any local Git checkout with both exact commits. Builds use only
tracked, archived inputs. Execute as parallel.c.source_contract with -B.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from . import (planner_source, recovery, recovery_fault, recovery_stream,
               recovery_v2, windows, windows_ack)

BASE = recovery.FW
CANDIDATE = '1f6acee1620b7bbcfa29eea233b76f39011e60a2'
# Commit, tree pins, 200 sketch inputs, planner source inputs.
REVISIONS = {
    BASE: (recovery.TREES, windows_ack.wait_mesh.sense.DIGEST, planner_source.DIGEST),
    CANDIDATE: (
        {'Repetier':'29b505d0bc010a8ac4ef717756019fae9886d649',
         'tests':'9633ce6ef561fb1b3afdb7b0eb7404cedeee2fd2'},
        '33cdf756558bb465fb3770d355c8583284cf67fecd9d708e8b53aa7e003a310c',
        '4e4ab511bcf69b2d898538535969f09402adb60345de9879eb98ba06a968d6fc')
}
PLAN = '143145ca0a5bda5439e80970e4b4119fbf2072c9ad0596c6bcc07d5090693a2e'
WIRE = 'ba0f1a5875c85192d9efe6bd0c97e742c5410ea084f876bfc371113d7253e075'


def run(repo):
    repo = Path(subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], cwd=repo, text=True).strip())
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=repo)

    # Only the specified ECMP changes may differ in the entire sketch.
    delta = git('diff', '--name-only', BASE, CANDIDATE, '--', 'Repetier',
                'tests/serial-protocol.*', 'tools/task0032/usart_rx.py',
                'tools/task0032/uart_fifo2.py').decode().splitlines()
    assert delta == ['Repetier/ExtrusionCompensation.h', 'Repetier/StepExecutor.cpp']
    frames = windows.profile()
    assert sha256(b''.join(frames.values())).hexdigest() == WIRE
    assert [len(frames[n]) for n in range(58,64)] == [7,19,19,19,19,19]
    assert sum(map(len, list(frames.values())[43:48])) == 83
    assert frames[229] == b'N229 M400*46\n'
    results = []
    for rev,(trees,sketch,planner) in REVISIONS.items():
        print('source', rev, 'wire', WIRE, flush=True)
        for folder,value in trees.items():
            assert git('rev-parse', rev+':'+folder).decode().strip() == value
        with TemporaryDirectory() as work, \
                patch.object(windows_ack.wait_mesh.sense, 'DIGEST', sketch), \
                patch.object(planner_source, 'DIGEST', planner):
            with ZipFile(BytesIO(git('archive','--format=zip',rev,'Repetier'))) as z:
                z.extractall(work)
            root = Path(work)
            assert windows_ack.anchors(root) == sketch
            text = planner_source.fixture(root/'Repetier')
            assert sha256(text.encode()).hexdigest() == PLAN
            results.append(text)
            planner_source.run(root)
        # Each receiver suite archives the selected commit, including its
        # own tests/serial-protocol driver. No working tree source is used.
        with patch.multiple(recovery, FW=rev, TREES=trees):
            for suite in (recovery, recovery_v2, recovery_fault, recovery_stream):
                suite.run(repo)
    assert len(results) == 2 and results[0] == results[1]
    print('shared planner fixture', PLAN, 'source only, releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]).resolve())
