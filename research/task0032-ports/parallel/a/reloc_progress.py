"""Like reloc_capture, but observe Timer5 and the TCNT5 read of each grant."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

import reloc_capture as capture
import joint_start

model = capture.grant_open.capture.model
trial = joint_start.Trial
original_write, original_read = trial.write, trial.read
measure = model.admit.Measure
original_record = measure.record


def read(cpu, a):
    v = original_read(cpu, a)
    if a == 0x124 and cpu.t5 is not None:
        cpu.progress_read = cpu.cy, cpu.tmp
    return v


def write(cpu, a, v):
    if a == 0x121 and v == 4:
        cpu.progress_log = []
    original_write(cpu, a, v)
    if a == 0x128 and cpu.t5 is not None:
        cpu.progress_log.append((cpu.cy, cpu.pc, cpu.get(a, 2), cpu.t5.counter,
                                 *cpu.progress_read))


def record(cpu, bank):
    data = original_record(cpu, bank)
    cpu.t5.advance(cpu.cy - cpu.epochs[5])
    assert len(cpu.progress_log) == cpu.loaded
    extra = dict(epoch=cpu.epochs[5], phase=cpu.phase, stop=cpu.cy, events=cpu.t5.events[2],
                 renewals=cpu.progress_log)
    (model.pair.Branch.out / (cpu.profile+'.t5')).write_text(json.dumps(extra)+'\n')
    return data


def profiles(args):
    capture.grant_open.capture.run(*(Path(p).resolve() for p in args[:7]), args[7:])


def run(args):
    with patch.object(trial, 'write', write), patch.object(trial, 'read', read), \
         patch.object(measure, 'record', record), patch.object(capture.grant_open, 'run', profiles):
        capture.run(args)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) < 9:
        raise SystemExit(__doc__)
    run(sys.argv[1:])
