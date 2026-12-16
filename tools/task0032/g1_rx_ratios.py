#!/usr/bin/env python3
"""Check all 16 raw ratio/burst JSONs. Default to #8 with #2909 and #10.

Pass the meter created by g1_rx_joint.py and a directory of raw ratio
captures. All producer identities and independent numerical tests stay fixed.
For a trial pass --trial with its name, exact tested merge and ZIP SHA-256.
Any new occupancy ambiguity requires its own independent LDS replay.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from g1_rx_delivery import check_binding, trial_args

SHA = 'b9137506e93b537b9f9953c8eebf504b9a688bee'
TREE = '1de495b61a629bef56d3779cf75572a3a48600de'
SCOPE = '610e9cf7b4476d4ab7831c80555f06a55f4232edeb83cd6789bc6de8186d8393'
# HAL opens one IRQ slot before its Advance check. The temporary TOP,
# short arm, guard and rest equations are unchanged. Recheck actual times.
# StepExecutor moves period reuse to the interior, extends the uncapped
# case and advances a latched finite descending ramp by one energy drop.
# Each slot must still match the old independent envelope and period.
PINS = {
    'HAL.cpp': ('191d92ae3fe9dff7e4772072b4b281755ce5cf964c90d4d702d4e9aa1fa007d9',
                'b95cb904084ab235978a277a944f8fb4b9886de5e41037c6e77e00b26dccf373'),
    'StepExecutor.cpp': ('9143ace0051f837b990edad5573b8de2a52b075fd2ebf81da973fe4887806e6c',
                         '88c196a853b4dac337231c91ee71fae91aeaeb330751ed627477b83dbc989e0d'),
}


# The post-snapshot consume changes neither queue state nor ADC ownership.
# The additional Timer1 slots in three precede motion and the E recheck.
# Its shared root changes no vMax or publication order. Only the current
# two-guard schema may use that planner and numerical helper.
HEATER_HAL = {
    'grant': 'bceb21f1e9bb018421d904f27d07ec55bbbdcdd72dced3907d8737abb0c24f0c',
    'three': 'dd592fb8f080ab81c0afd543d375a075ace0919f6ebf01b618aab3fceb254aea',
}
JUNCTION = {
    'MotionPlanner.cpp': ('b7fb442fc6f4b2cfa3fd29ac7fcf211cf5811f32775b46ea51b13f5b033b4be8',
                          '9b796617d70f2335e8ae85835727abc277a964505bc0a24a18ec559999547cb5'),
    'MotionNumericDomain.h': ('b8d8f17d2c992b0ce4edf670c608b45c73ee8c3fd3a39e630d6343a02dcc5611',
                              '8e12dd3e39261f19f66854ebe63bb96366fa0861291b6d11bc50f7c7eb749f4d'),
}


def reader(meter, target, trial=None):
    paired = meter.parent/'paired'
    def git(*args):
        return subprocess.check_output(['git', '-C', paired, *args], text=True).strip()
    variant = trial[0] if trial else 'paired'
    owner_sha = 'a05382ee9ab0d5c203e8ea584f689c2de6826bb02ad43e663241a67c0c8b9a64'
    if trial is None:
        assert git('rev-parse', 'HEAD') == SHA and git('rev-parse', 'HEAD:Repetier') == TREE
    else:
        src = (meter/'tools/task0032').resolve()
        sys.path.insert(0, str(src))
        try:
            import g1_ratio_matrix as matrix
        finally:
            sys.path.pop(0)
        assert matrix.HERE == src
        check_binding(meter, trial, matrix)
    # Bind the entire source tree and archive first. Only the queue
    # ownership checks are shared. The PWM meter is set by bind_joint.
    equal_vector = variant == 'equal'
    if variant in ('slotcurve', 'pwm159', 'equal'):
        variant = 'slotaxis'
    if variant == 'slotaxis':
        owner_sha = 'adcfad217459606908b6ec34833c4c36a13070b808ecf55bff9cea2722a1c178'
    elif variant == 'fold':
        owner_sha = 'cf07f7e28cafd7f8732e1510b0a3235484dbcc13cc1c306a0a27d35d9b3ad88d'
    elif variant in ('three','axis','entry'):
        owner_sha = '66d8b41ffdd7c39cb9fa694ea65dabc27aadbb599cd86c79ecb4b8697acfd82a'
    elif variant == 'plateau':
        owner_sha = '1a8771069bf1f0fda5f5382c14c2cce24647ac6bca32a3e1dad50d8169b1f091'
    assert not git('status', '--porcelain', '--untracked-files=all', '--', 'Repetier')
    shutil.copytree(paired/'Repetier', target/'Repetier')
    tools = target/'tools/task0032'
    shutil.copytree(meter/'tools', target/'tools', ignore=shutil.ignore_patterns('__pycache__'))
    path = 'research/task0032-step-output'
    shutil.copytree(meter/path, target/path, ignore=shutil.ignore_patterns('__pycache__'))
    # Pacing imports review_prepared_queue_source from the tested tree.
    # This file is a consumer only. The original producers remain pinned.
    owner = paired/'tools/task0032/joint-chain-window.py'
    assert sha256(owner.read_bytes()).hexdigest() == owner_sha
    shutil.copyfile(owner, tools/owner.name)
    path = tools/'g1_period_scope.py'
    assert sha256(path.read_bytes()).hexdigest() == SCOPE
    source = path.read_text()
    pins = dict(PINS)
    if variant in ('three','axis','fold','slotaxis'):
        pins.update(JUNCTION)
    if variant in ('axis','fold','slotaxis'):
        pins['MotionPlanner.cpp'] = (JUNCTION['MotionPlanner.cpp'][0],
                                     '327d5ea65af7e33a086234763cedcdc71f18554d8712d031da0904610b426f38')
    if equal_vector:
        pins['MotionPlanner.cpp'] = (JUNCTION['MotionPlanner.cpp'][0],
                                     '009e9605e0c839fb469a37457b63e01eb94877149344202cb136a2973fefc99c')
    if variant in ('fold','slotaxis'):
        # Four useful slot instructions, unchanged exclusive E recheck.
        pins['HAL.cpp'] = (pins['HAL.cpp'][0],
                           '72d33c75509af975369e015d22c0e488b8ebc302b1c1cd770248071d1b479c56')
    if variant == 'fold':
        # A latched braking cap already fixes the complete next energy.
        pins['StepExecutor.cpp'] = (pins['StepExecutor.cpp'][0],
                                    '854f1487e98b850c8b8c5a972ad38b2ca5929e2be5c6aa765e5bc2868e2cf371')
    for name, (old, new) in pins.items():
        if name == 'HAL.cpp' and variant in ('three','entry','axis','grant'):
            new = HEATER_HAL['grant' if variant == 'grant' else 'three']
        if variant == 'plateau' and name == 'StepExecutor.cpp':
            new = '23ce3dccde52cafca76aa3bb8c3c54d5d12ad2643e1db20eb0d8ec4de039392d'
        assert sha256((meter/'Repetier'/name).read_bytes()).hexdigest() == old
        assert sha256((target/'Repetier'/name).read_bytes()).hexdigest() == new
        assert source.count(old) == 1
        if name == 'MotionNumericDomain.h':
            source = source.replace(repr(old), f'{new!r} if current else {old!r}')
        else:
            source = source.replace(old, new)
    path.write_text(source)
    # This decoder is independent of credit (127) and G1 count (128).
    serial = tools/'g1_ratios.py'
    assert sha256(serial.read_bytes()).hexdigest() == '458b109a8820cfa238356ef2205bb7e99193a30e57665c29ebd6ccdfb9dcb015'
    old = "v['index']==index%128"
    assert serial.read_text().count(old) == 1
    serial.write_text(serial.read_text().replace(old, "v['index']==index%256"))
    eight = tools/'g1_eight_step.py'
    assert sha256(eight.read_bytes()).hexdigest() == '1e5e9631645e30a154e43ae9c1649774a03fafb07ba8bb94ec27e2e3af9683d0'
    if trial is not None:
        # Keep the original all-projections check. #10 only observed #8.
        return tools/'g1_ratio_matrix.py'
    old = """            for possible in range(after,q):
                assert projection(possible,refill)==result[g], ('ambiguous occupancy',g,q,after,refill)"""
    # g1_rx_occupancy.py replays both complete raw captures with a second
    # observer. Only the exact two LDS events resolve an ambiguous pair.
    new = """            observed = {('RF1000','xe-eight-128-bursts-off',79):(14578447,14578572),
                        ('RF2000v2','xe-eight-128-bursts-on',79):(14586529,14586698)}
            identity = (row['board'],row['case'],g)
            if identity in observed:
                reti,read = observed[identity]
                assert (q,after,refill)==(7,6,0)
                assert extrusion['end']<reti<read==geometry['start']-50
                assert sum(s['vector']==17 and s['end']==reti for s in row['irqSpans'])==1
                assert count_at(read)==after and result[g]['maximum']==875
                result[g] = projection(after,refill)
                assert result[g]['maximum']==825
            else:
                for possible in range(after,q):
                    assert projection(possible,refill)==result[g], ('ambiguous occupancy',g,q,after,refill)"""
    assert eight.read_text().count(old) == 1
    eight.write_text(eight.read_text().replace(old, new))
    return tools/'g1_ratio_matrix.py'


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    arg.add_argument('meter', type=Path)
    arg.add_argument('captures', type=Path)
    a = trial_args(arg)
    if a.trial is None:
        from g1_rx_occupancy import CASES
        for board, (mode, _, _, _, _, expected) in CASES.items():
            raw = a.captures/(board+'-bursts-'+mode+'.json')
            assert sha256(raw.read_bytes()).hexdigest() == expected
    with TemporaryDirectory() as tmp:
        script = reader(a.meter, Path(tmp), a.trial)
        subprocess.run([sys.executable, '-B', script, '--work', a.captures,
                        '--archive', a.meter.parent/'build-paired.zip', '--verify-only'], check=True)
