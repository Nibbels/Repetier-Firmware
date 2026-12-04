"""Verify stock pure-axis reduced targets and periods on the actual four AVR images."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import runpy
import sys
import tempfile
from zipfile import ZipFile


def probe(interpreter, img, axis, rate, scale, offset, plateau):
    delta = tuple(100 if k == axis else 0 for k in range(4))
    c, _, move, errors, _ = interpreter.setup(img, owner=1, delta=delta, rate=rate, n=1,
        phase='cruise', advance=False, ratio=0, zcor=0, remaining=100)
    accel = 228570
    applied = scale if axis in (0, 1) else 0
    target = rate * 1024 // applied if applied else rate
    # Begin at a stationary or at an already matched reduced-energy plateau.
    before = target * target if plateau else 0
    horizon = (rate * rate + 2 * accel - 1) // (2 * accel)
    left = max(100, horizon + 1)
    c.put(move + 64, accel, 4)
    c.put(move + 88, left, 4)
    clock = img.addr('StepExecutor::stepClocks') + 11
    c.put(clock, before, 4)
    c.put(clock + 4, horizon, 4)
    c.put(clock + 8, math.isqrt(before), 2)
    c.put(clock + 10, 0)
    c.symput('Printer::digitCompensation', scale, 2, offset)
    c.symput('StepExecutor::queuedCadenceScale', 65535, 2)
    flags = bytes(c.mem[errors:errors+16])
    c.setpair(24, move)
    c.sreg = 128
    c.run(img.symbols['StepExecutor::armQueuedEnergy(PrintLine&)'])
    armed = int.from_bytes(c.r[22:26], 'little')
    end = min(target * target, before + 2 * accel)
    roots = math.isqrt(before) + math.isqrt(end)
    denominator = roots or math.isqrt(min(rate * rate, accel))
    expected = (32000000 + denominator - 1) // denominator
    if not roots:
        numerator = 31250 * (applied or 1024)
        expected = max(expected, (numerator + rate - 1) // rate)
    assert c.get(clock,4) == end and c.get(move+88,4) == left
    assert c.symget('StepExecutor::queuedCadenceScale',2) == applied
    assert c.symget('StepExecutor::queuedCadencePeriod',2) == target
    assert armed == expected == c.symget('StepExecutor::stepIntervalTicks',4)
    assert c.sp == 0x21ff and c.flag(7) and not c.edges and flags == bytes(c.mem[errors:errors+16])
    return target, armed


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('checkout','archive','calibration','mantissa','out'):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    src = a.checkout.resolve()/'tools/task0032'
    sys.path.insert(0,str(src))
    energy = runpy.run_path(str(src/'current-direct-energy-linked.py'))
    setup = energy['load_interpreter']
    scope = setup.__globals__
    scope['FAST_PROFILE'] = scope['COMPACT'] = scope['QUEUE_ENERGY'] = True
    offset_fn = runpy.run_path(str(src/'current-digitflow-linked.py'))['scale_offset']
    calibration = json.loads(a.calibration.read_text())
    maxima = json.loads(a.mantissa.read_text())
    digest = hashlib.sha256(a.archive.read_bytes()).hexdigest()
    assert maxima['canonicalZipSha256'] == calibration['canonicalZipSha256'] == digest
    ans = dict(canonicalZipSha256=digest, releaseProof=False, rows=[])
    with ZipFile(a.archive) as z, tempfile.TemporaryDirectory() as tmp:
        summary = json.loads(z.read('summary.json'))
        assert not summary['failures'] and summary['sha'] == calibration['sha'] == maxima['sha']
        ans['sha'] = summary['sha']
        td=Path(tmp)
        for board in summary['targets']:
            z.extract(board+'/build/sketch/ExtrusionCompensation.h',td)
        interpreter = setup(td)
        for board, maxrows in maxima['boards'].items():
            elf = Path(z.extract(board+'/build/Repetier.ino.elf',td))
            offset = offset_fn(elf)
            img = interpreter.Image(a.archive,board)
            data = calibration['boards'][board]
            assert hashlib.sha256(elf.read_bytes()).hexdigest() == data['elfSha256'] == summary['targets'][board]['elf_sha256']
            cache = {}
            for label, info in maxrows.items():
                motor,microsteps = label.split('-')
                axis = ('X','Y','Z','E').index(motor[0])
                cal = (data['tools'] if axis == 3 else data['axis'])[motor][microsteps]
                rate = info['modelMaximumIntegerPrimaryRate']
                assert rate == max(r['linkedVMax'] for r in data['pureAxisProfileSamples'][label])
                rows=[]
                for nominal in (1,rate):
                    for scale in (1024,2048,20480):
                        key=(axis,nominal,scale)
                        if key not in cache:
                            rest=probe(interpreter,img,*key,offset,False)
                            plateau=probe(interpreter,img,*key,offset,True)
                            assert rest[0] == plateau[0]
                            cache[key] = rest,plateau
                        rest,plateau=cache[key]
                        rows.append(dict(nominalStepsS=nominal,regulatorScaleQ10=scale,
                            targetStepsS=rest[0],targetMmS=rest[0]/cal['stepsPerMm'],
                            restArmClocks=rest[1],matchedPlateauArmClocks=plateau[1],
                            impliedStepIntervalMmS=16000000/plateau[1]/cal['stepsPerMm']))
                ans['rows'].append(dict(board=board,motor=motor,microsteps=int(microsteps),stepsPerMm=cal['stepsPerMm'],rateProbes=rows))
        a.out.write_text(json.dumps(ans,indent=2)+'\n')
        print(len(ans['rows']), 'motor/resolution combinations, six rate/scale pairs with two entry states each')

if __name__ == '__main__':
    main()
