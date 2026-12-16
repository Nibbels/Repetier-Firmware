#!/usr/bin/env python3
"""Bind a clean fixed AVR meter to the tested paired image, without rebuilding.

Run in a fresh directory with ../paired (the tested merge), ../fixsim (4e6ec3cb)
and a SHA256-checked Canonical archive. Only the required sketch witnesses and
summary are extracted here. The capture runner reads the actual ZIP separately.
Use --trial plateau only for the reviewed constant-period executor.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from g1_rx_ring import bind, edit, set_ocr


def bind_joint(archive, digest, fixed, source, trial='paired'):
    assert sha256(archive.read_bytes()).hexdigest() == digest
    def git(*args):
        return subprocess.check_output(['git', '-C', fixed, *args], text=True).strip()
    assert git('rev-parse', 'HEAD^{tree}') == 'a242223f9237890a1f42eb9ef754c156981d2eaa'
    assert not git('status', '--porcelain', '--untracked-files=all')
    Path('paired').symlink_to(source.resolve(), target_is_directory=True)
    Path('build-paired.zip').symlink_to(archive.resolve())
    root = Path('build-paired')
    root.mkdir()
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        meta = json.loads(z.read('summary.json'))
        assert not meta['failures'] and len(meta['targets']) == 4
        z.extract('summary.json', root)
        for name in ('MotionPlanner.cpp','MotionNumericDomain.h','HAL.cpp','UsbSerial.h','GCodeInput.cpp','Commands.cpp',
                     'Printer.cpp','StepExecutor.cpp','PressureFeatures.cpp'):
            z.extract('RF2000/build/sketch/' + name, root)
        if trial in ('pwm159','equal'):
            z.extract('RF2000/build/sketch/FirmwareMain.cpp', root)
        if trial == 'slotcurve':
            for name in ('Extruder.h', 'TemperatureControl.cpp', 'TemperatureSensors.cpp'):
                z.extract('RF2000/build/sketch/' + name, root)
    bind(fixed, 'meter', 'paired', trial=trial)
    if trial in ('pwm159','equal'):
        set_ocr(Path('meter'), 159)
    d = Path('meter/tools/task0032')
    edit(d/'g1_ratio_matrix.py', [('the local paired build', 'the paired archive')])
    # Old PR283 required precisely two RX losses. Here no loss is acceptable.
    edit(d/'g1_combined_matrix.py', [
        ("expected={'on': [75], 'off': [75]}", "expected={'on': [], 'off': []}"),
        ("    cuts=[r for r in rows", "    assert all(r['status']=='completed' for r in rows)\n    cuts=[r for r in rows")])
    # A cut occurs before RETI. Charge exactly the observed prefix, once.
    edit(d/'g1_combined.py', [
        ('                raise Cut(dict(clock=now,', """                clock=fg.clock
                pwm=clock.peripheral_active
                assert pwm['vector']==22 and per.current['start']==pwm['start']
                assert clock.vector in (17,22) and clock.entry<=pwm['start']<now
                assert clock.entry==fg.slices[-1][1]
                assert all(s['end']<=clock.entry for s in spans)
                active=[dict(vector=clock.vector,start=clock.entry,end=now,nested=False,partial=True)]
                if clock.vector==17:
                    assert clock.resume is not None and clock.entry<pwm['start']
                    active.append(dict(vector=22,start=pwm['start'],end=now,nested=True,partial=True))
                else:
                    assert clock.resume is None and clock.entry==pwm['start']
                raise Cut(dict(clock=now,"""),
        ('foreground=fg.slices,irqSpans=spans,','foreground=fg.slices,irqSpans=spans+active,')])
    edit(d/'g1_combined_check.py', [
        ("    outer=[s for s in p['irqSpans']", """    live=[s for s in p['irqSpans'] if s.get('partial')]
    assert [(s['vector'],s['nested']) for s in live] in ([(22,False)],[(17,False),(22,True)])
    assert all(s['start']<s['end']==p['clock'] for s in live)
    assert live[0]['start']==p['foreground'][-1][1]
    if len(live)==2:assert live[0]['start']<live[1]['start']
    outer=[s for s in p['irqSpans']""")])
    print(meta['sha'], digest, flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    arg.add_argument('archive', type=Path)
    arg.add_argument('digest')
    arg.add_argument('fixed', type=Path)
    arg.add_argument('source', type=Path)
    arg.add_argument('--trial', choices=('paired','plateau','grant','three','entry','axis','fold','slotaxis','slotcurve','pwm159','equal'), default='paired')
    args = arg.parse_args()
    bind_joint(args.archive, args.digest, args.fixed, args.source, args.trial)
