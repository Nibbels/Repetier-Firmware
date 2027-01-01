"""Additional foreground-only selection opportunities before a heater grant.

Arguments and observations as in contour_capture.py. No change to the
serialized reference data. One extra .open file per completed profile.
Also computes .trains for pause/ack/gap via the same first-interval observer.
"""
import json
from pathlib import Path
import sys
from unittest.mock import patch

import contour_capture as capture
import restart

model = capture.model
original = model.admit.Measure.boundary
record = model.admit.Measure.record


def boundary(cpu, pc):
    # Capture availability before the selected instruction. Discard points
    # already taken by an IRQ and the resumed instruction immediately after it.
    t = cpu.cy
    available = not cpu.skip and cpu.flag(7)
    act = original(cpu, pc)
    if not act and not cpu.irq and cpu.idx == 3:
        if pc == begin:
            if not hasattr(cpu, 'foregrants'):
                cpu.foregrants = []
            cpu.foregrants.append([t, (cpu.mem[0x66a]-cpu.mem[0x66b])%64,
                                  cpu.mem[0xc1], [], []])
        if hasattr(cpu, 'foregrants') and cpu.foregrants:
            row = cpu.foregrants[-1]
            if t-row[0] <= 65536:
                if pc == end:
                    row[4].append(t)
                if available and t != row[0]:
                    row[3].append(t)
    return act


def finish(cpu, bank):
    data = record(cpu, bank)
    rows = cpu.foregrants
    (capture.pair.Branch.out/(cpu.profile+'.open')).write_text(json.dumps(rows)+'\n')
    assert all(tuple(row[:2]) in set(map(tuple, data['controllers'])) for row in rows)
    temps = {v[0] for v in data['temperatures']}
    assert all(t in temps for row in rows for t in row[4])
    return data


def run(args):
    global begin,end
    paths = [Path(p).resolve() for p in args[:7]]
    # Let the regular loader and startup verifier bind the full input again.
    image,_,_,_ = capture.load_image(paths[5],paths[3])
    table = capture.sites(image)
    begin, end = table[0x2b740], table[0xe438]
    del image
    with patch.object(model.admit.Measure, 'boundary', boundary), \
         patch.object(model.admit.Measure, 'record', finish), \
         patch.object(model.admit, 'Measure', restart.Pause), \
         patch.object(model, 'Window', restart.Window):
        capture.run(*paths,args[7:])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<9:
        raise SystemExit(__doc__)
    run(sys.argv[1:])
