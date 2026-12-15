#!/usr/bin/env python3
"""Check all 16 raw ratio/burst JSONs. Default to #8 with #2909 and #10.

Pass the meter created by g1_rx_joint.py and a directory of raw ratio
captures. All producer identities and independent numerical tests stay fixed.
For #290 pass --plateau with the exact tested merge and ZIP SHA-256.
Any new occupancy ambiguity requires its own independent LDS replay.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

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


def reader(meter, target, plateau=None):
    paired = meter.parent/'paired'
    def git(*args):
        return subprocess.check_output(['git', '-C', paired, *args], text=True).strip()
    if plateau is None:
        assert git('rev-parse', 'HEAD') == SHA and git('rev-parse', 'HEAD:Repetier') == TREE
        owner_sha = 'a05382ee9ab0d5c203e8ea584f689c2de6826bb02ad43e663241a67c0c8b9a64'
    else:
        from g1_rx_delivery import check_binding
        src = (meter/'tools/task0032').resolve()
        sys.path.insert(0, str(src))
        try:
            import g1_ratio_matrix as matrix
        finally:
            sys.path.pop(0)
        assert matrix.HERE == src
        check_binding(meter, plateau, matrix)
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
    for name, (old, new) in PINS.items():
        if plateau is not None and name == 'StepExecutor.cpp':
            new = '23ce3dccde52cafca76aa3bb8c3c54d5d12ad2643e1db20eb0d8ec4de039392d'
        assert sha256((meter/'Repetier'/name).read_bytes()).hexdigest() == old
        assert sha256((target/'Repetier'/name).read_bytes()).hexdigest() == new
        assert source.count(old) == 1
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
    if plateau is not None:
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
    arg.add_argument('--plateau', nargs=2, metavar=('TESTED_SHA', 'ZIP_SHA256'))
    a = arg.parse_args()
    if a.plateau is None:
        from g1_rx_occupancy import CASES
        for board, (mode, _, _, _, _, expected) in CASES.items():
            raw = a.captures/(board+'-bursts-'+mode+'.json')
            assert sha256(raw.read_bytes()).hexdigest() == expected
    with TemporaryDirectory() as tmp:
        script = reader(a.meter, Path(tmp), a.plateau)
        subprocess.run([sys.executable, '-B', script, '--work', a.captures,
                        '--archive', a.meter.parent/'build-paired.zip', '--verify-only'], check=True)
