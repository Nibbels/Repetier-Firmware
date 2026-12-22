"""Load the immutable 0032 simulator into a private work directory.

Only add the RF2000 single-tool layout and pair evidence to the roster.
The actual code, helper verification, peripheral checks, clocks and
assertions still run against each image. No X44 pin for Single.
Append --follow to a phase sweep to check the final two FIFO deadlines
against the next command's actual arrivals, even across a credit pause.
"""
from pathlib import Path
import runpy
import subprocess
import sys
import shutil
import os
from tempfile import TemporaryDirectory
from unittest.mock import patch

D = Path(__file__).parent.resolve()
PAIR = runpy.run_path(str(D/'task0032-single.py'))
PIN = '0e71ea8a15103c89ce9c47b9260db9541e0947a2'
digest = PAIR['digest']


def edit(path, old, new, n=1):
    text = path.read_text()
    assert text.count(old) == n, (path, old)
    path.write_text(text.replace(old, new))


def specialize(root, harness, archive):
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=harness, text=True).strip() == PIN
    assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=harness)
    shutil.copytree(harness/'tools', root/'tools')
    (root/'research').symlink_to(harness/'research')
    (root/'Repetier').symlink_to(D.parent/'Repetier')
    tools = root/'tools'
    sys.path.insert(0, str(tools))  # post-run FIFO phase observer
    fixtures = tools/'task0032'
    for name in ('task0032', 'task0032-point5', 'task0032-planner', 'task0034'):
        sys.path.insert(0, str(tools/name))
    # Only the single RF2000 and X44 are present in this evidence directory.
    edit(fixtures/'current-direct-energy-linked.py', 'sl.lt.BOARDS',
         "('RF2000-Single','RF2000-X44')", 3)
    edit(fixtures/'current-direct-energy-linked.py', '("RF1000","RF2000-X44")',
         '("RF1000","RF2000-X44","RF2000-Single")')
    edit(fixtures/'foreground_fixture.py', "'RF2000-X44')", "'RF2000-X44','RF2000-Single')", 2)
    edit(fixtures/'foreground_fixture.py', "'RF2000-X44':(12,12)", "'RF2000-X44':(12,12),'RF2000-Single':(12,12)")
    edit(fixtures/'mesh_profile_seed.py', "'RF2000-X44': (12, 12)", "'RF2000-X44': (12, 12), 'RF2000-Single': (12, 12)")
    edit(fixtures/'mesh_lcd_gpio.py', "'RF2000-X44')", "'RF2000-X44','RF2000-Single')")
    edit(fixtures/'peripheral_fixture.py', "'RF2000-X44')", "'RF2000-X44','RF2000-Single')", 2)
    edit(fixtures/'planner_foreground.py', "'RF2000-X44':(230.,245.,200.)",
         "'RF2000-X44':(230.,245.,200.),'RF2000-Single':(230.,245.,200.)")
    witness = fixtures/'g1_queue_witness.py'
    old_sha = digest(witness)
    edit(witness, "'RF2000-X44')", "'RF2000-X44','RF2000-Single')")
    edit(tools/'task0032-feed-indexed.py', old_sha, digest(witness))
    # The per-window CPU ledger also checks its own board roster. Bind it
    # to the very ELF the stream loader verifies, not a previous X44 file.
    from zipfile import ZipFile
    from hashlib import sha256
    with ZipFile(archive) as z:
        elf = sha256(z.read('RF2000-Single/build/Repetier.ino.elf')).hexdigest()
    edit(tools/'task0032-wire-work.py', 'ELF = {', 'ELF = {\n    "RF2000-Single": "'+elf+'",')
    feed = tools/'task0032-feed-margin.py'
    edit(feed, "'RF2000-X44')", "'RF2000-X44','RF2000-Single')")
    edit(feed, '59885aba669f4b4db54c445fd3282ee34936eda3', PAIR['BASE'])
    edit(feed, '603e8777ccf658782f001115544146e39b1a86b62dc7db5257ced113befa94e8', digest(archive))
    return tools


def follow_next(offset):
    # A full host window may delay the next frame. Stop only after the
    # next two reads, keeping the original FIFO and overrun assertions.
    edit(offset, 'len(self.reads)<START+22', 'len(self.reads)<START+24')
    edit(offset, 'first+50000','first+2000000')
    edit(offset, 'slack = [(self.frames', """more=self.reads[START+22:START+24]
    assert len(rows)==22 and len(more)==2 and not self.dropped
    assert all(r['id']==START+22+i and r['status']==0 for i,r in enumerate(more))
    assert more[0]['complete']>=rows[-1]['complete']+640
    assert more[1]['complete']==more[0]['complete']+640
    cross=[[self.frames[r['id']+2]['complete']-r['readComplete'],r['id'],r['complete'],r['readComplete']] for r in rows[-2:]]
    assert all(k[0]>0 for k in cross)
    slack = [(self.frames""")
    edit(offset, 'result = dict(delay=delay,', """result = dict(cross=cross,following=more[0]['complete'],delay=delay,""")


def replay():
    harness, evidence, board, mode, f, frame = sys.argv[1:7]
    follow = sys.argv[7:] == ['--follow']
    if follow:
        assert mode == 'v2-100' and 6 <= int(frame) < 256
    evidence = Path(evidence).resolve()
    archive = evidence.with_suffix('.zip')
    assert board in PAIR['BOARDS']
    assert digest(evidence/board/'build/Repetier.ino.hex') == PAIR['EXPECTED'][board]
    with TemporaryDirectory() as work:
        tools = specialize(Path(work), Path(harness).resolve(), archive)
        if mode == 'startup':
            boot = runpy.run_path(str(tools/'task0032-boot-phase.py'))
            boot['PINS']['RF2000-Single'] = (boot['ONE'], boot['BED'])
            with patch.dict(os.environ, TARGET_SHA=PAIR['BASE'], ZIP_SHA=digest(archive)):
                boot['check'](evidence, archive, board)
            return
        runner = tools/'task0032-feed-indexed.py'
        if not int(frame) and mode in ('v2-100', 'v2-75', 'v2-20k'):
            # Inspect the complete trial while activation records and raw
            # pulse times are still present. No change to simulated time.
            debt = str(D/'task0032-single-debt.py')
            joint = str(D/'task0032-single-joint.py')
            edit(tools/'task0032-feed-margin.py', "            row=owner['trial'](*args,**kwargs)",
                 f"""            joint = runpy.run_path({joint!r})
            with joint['observe'](fade=False) as slots:
                row=owner['trial'](*args,**kwargs)
            print('JOINT',board,mode,feed,joint['analyze'](row,slots),flush=True)""")
            marker = "            globals()['verify'](row)"
            edit(tools/'task0032-feed-margin.py', marker, marker + f"""
            check = runpy.run_path({debt!r})['sustained']
            print('SUSTAINED',board,mode,feed,check(board,row),flush=True)""")
        with patch.object(sys, 'argv', [str(runner), str(evidence), str(archive), board, mode, f]):
            if int(frame):
                offset = tools/'task0032-rx-offset.py'
                assert 6 <= int(frame) <= 256
                edit(offset, '91', str(int(frame)-1), 3)
                edit(offset, "['RF2000','v2-100']", repr([board, mode]))
                edit(offset, "runpy.run_path(str(Path(__file__).with_name('task0032-xef-burst.py')))['run']()",
                     "runpy.run_path(str(Path(__file__).with_name('task0032-feed-indexed.py')),run_name='__main__')")
                edit(offset, 'len(sys.argv)!=5 or sys.argv[-2:]', 'len(sys.argv)!=6 or sys.argv[-3:-1]')
                if follow:
                    follow_next(offset)
                runner = offset
            runpy.run_path(str(runner), run_name='__main__')


if __name__ == '__main__':
    if not __debug__ or (len(sys.argv) != 7 and sys.argv[7:] != ['--follow']):
        raise SystemExit(__doc__)
    replay()
