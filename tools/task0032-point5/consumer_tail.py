#!/usr/bin/env python3
"""H4 #2954 supplement. Pass accepted/, firmware.zip and candidate_consumers.py
stdout (or Actions qualification log). Optional --exercise runs host oracles
from the reviewed tree in addition to the static inventory. No removal verdict.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

TASK = Path('tools/task0032')
SIM = Path('.github/workflows/task0032-simulation.yml')
INPUTS = 'e40ea8362ea12f16132c75a15b1410ead62be3c2afda969565b0681ffc7107eb'
CAN = 'b576c50070afc874728677cc15e256d8b070b794abe768e4e481d0b3b5c04f8b'
MERGE = 'a8ccf704d3a0b89a9efc15d030996fe2ae566db9'


def workflow(source, tail):
    # Recognise only the two reviewed loop forms, and check both guards.
    blocks = dict(re.findall(r'^  ([\w-]+):\n(.*?)(?=^  [\w-]+:|\Z)', source, re.M | re.S))
    a, b = blocks['simulation'], blocks['current-brake-reference']
    assert a.startswith("    if: github.event_name == 'workflow_dispatch' || github.head_ref == 'task/Task0032-quality-packing'\n")
    assert b.startswith("    if: github.event_name == 'workflow_dispatch' && github.ref_name == 'task/Task0032-resend-preflight' && inputs.historical\n")
    loops = re.findall(r'^          for test in ([\w -]+); do\n            node "tools/task0032/\$test.cjs" (.*)\n          done$', a, re.M)
    assert len(loops) == 3 and loops[0][1] == '--self-test'
    assert [row[1] for row in loops[1:]] == ['"$out/$test"', '> "$out/$test.json"']
    groups = [{s+'.cjs' for s in names.split()} for names,_ in loops]
    assert groups[0] == groups[1] | groups[2]
    cjs = groups[0] & tail
    command = r'^          for name in ([\w -]+); do\n            c\+\+ -std=c\+\+11 -O2 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all "tools/task0032/\$name.cpp" -o "\$RUNNER_TEMP/\$name"\n            "\$RUNNER_TEMP/\$name"\n          done$'
    match = re.search(command, b, re.M)
    assert match
    cpp = {n+'.cpp' for n in match[1].split()}
    assert len(cjs) == 5 and len(cpp) == 2 and cpp <= tail
    assert 'sha256sum tools/task0032/*.cjs' in blocks['archived-linked-costs']
    # The eponymous joint job now uses an archived diff and a different tool.
    assert 'current-joint-ecmp-gap.py' in blocks['current-joint-timing']
    assert 'current-joint-timing.py' not in source
    return cjs, cpp


def audit(root, log):
    groups = {}
    for key, n in [('both',87), ('regular',18), ('gated',65), ('unresolved',43)]:
        row, = re.findall(r'^(?:\S+Z )?'+key+r' (.+)$', log, re.M)
        groups[key] = set(row.split())
        assert len(groups[key]) == n
    assert len(set.union(*groups.values())) == 213
    rows = ''.join(k+' '+' '.join(sorted(groups[k]))+'\n' for k in sorted(groups))
    assert sha256(rows.encode()).hexdigest() == '1f1b388f1758d0d546a23d099481972c9d181c8bf081a69b605d7e6971f54471'
    tail = groups['unresolved']
    assert all(re.fullmatch(r'[\w-]+\.(?:cpp|cjs|py)', n) for n in tail)
    scripts = tail | {'PreparedDirectProfile.h','StopTailEnergy.h','link-model.cjs','demand-model.cjs','queue-model.cjs'}
    paths = {TASK/p for p in scripts} | {SIM, Path('tests/task0025-period-table.py'),
                                         Path('Repetier/HAL.cpp'), Path('Repetier/StepExecutor.cpp')}
    manifest = ''.join(f'{p} {sha256((root/p).read_bytes()).hexdigest()}\n' for p in sorted(paths))
    assert sha256(manifest.encode()).hexdigest() == INPUTS
    source = (root/SIM).read_text()
    cjs, cpp = workflow(source, tail)
    for old in ['node "tools/task0032/$test.cjs" --self-test', '"tools/task0032/$name.cpp"']:
        try:
            workflow(source.replace(old, '# '+old), tail)
        except AssertionError:
            continue
        raise AssertionError('missing loop accepted')
    rest = tail - cjs - cpp
    # Human-reviewed references at 67dfd05e, job 156095405086.
    # No excluded documentation is used as input to this replay.
    citations = {
        'rx-g1': (
            'g1_rx_advance_cost.py', 'g1_rx_credit.py', 'g1_rx_credit_check.py',
            'g1_rx_floor.py', 'g1_rx_full_period.py', 'g1_rx_heat.py',
            'g1_rx_idle.py', 'g1_rx_long_trials.py', 'g1_rx_loss_clock.py',
            'g1_rx_m112.py', 'g1_rx_m112_pb4.py', 'g1_rx_mix.py',
            'g1_rx_reuse_cost.py', 'g1_rx_ring.py', 'rx_long_compare.py',
        ),
        'rx-rampe': (
            'g1_rx_arm.py', 'g1_rx_gauge_boundary.py',
        ),
        'rx-takt': (
            'g1_rx_backlog.py', 'g1_rx_cadence.py', 'g1_rx_preview.py',
            'g1_rx_service_phase.py', 'g1_rx_stall_prefix.py', 'g1_rx_visit.py',
        ),
        '0044-integration': (
            'g1_shared_energy.py',
        ),
        'evidence-1676-ramp': (
            'compare-ramp-evidence.py',
        ),
    }
    for doc, names in citations.items():
        hits = set(names)
        assert hits <= rest and len(hits) == len(names)
        rest -= hits
        print('documented', doc, len(hits), *sorted(hits))
    retained = {
        # Task0032.md at 0de751f0 lines 176,409,463,511 and the old workflow
        # at a599faaf line 2478. These are historical references only.
        'archive': 'uart-isr-cycles linked-service-audit lcd-watchdog-table-witness lcd-linked-service-bound current-joint-timing',
        'host': 'g1_rx_m112_pc linked-flash-inventory linked-sram-inventory',
        'obsolete extraction': 'queued-period-replay',
    }
    assert rest == {n+'.py' for ns in retained.values() for n in ns.split()} | {
        'energy-period-hint-research.cpp','integer-root-table-research.cpp'}
    for label, ns in retained.items():
        print(label, ns)
    old = (root/TASK/'queued-period-replay.py').read_text()
    for path, anchor in [('HAL.cpp','// Task0025 period tables:'), ('StepExecutor.cpp','speed_t StepExecutor::nextStepSpeed')]:
        assert anchor in old and anchor not in (root/'Repetier'/path).read_text()
    print('additional gated', *sorted(cjs|cpp))
    print('87 both, 18 regular, 72 gated, 36 outside these edges (25 named, 5 archive, 2 math, 3 host, 1 stale)')
    return cjs, cpp


def exercise(root, z, cjs, cpp):
    tools = root / TASK
    def run(*cmd):
        subprocess.run(cmd, check=True)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name in sorted(cjs):
            run('node', tools/name, '--self-test')
        for name in sorted(cpp | {'energy-period-hint-research.cpp','integer-root-table-research.cpp'}):
            run('c++','-std=c++11','-O2' if name in cpp else '-O3','-Wall','-Wextra','-Werror',
                '-fsanitize=undefined','-fno-sanitize-recover=all',tools/name,'-o',folder/'oracle')
            run(folder/'oracle')
        run(sys.executable,'-B',tools/'g1_rx_m112_pc.py')
        run(sys.executable,'-B',root/'tests/task0025-period-table.py')
        run(sys.executable,'-B',tools/'linked-flash-inventory.py','--archive',z.filename,'--sha256',CAN,'--out',folder/'flash.json')
        flash = json.loads((folder/'flash.json').read_text())
        summary = json.loads(z.read('summary.json'))
        (folder/'summary.json').write_bytes(z.read('summary.json'))
        for b,t in summary['targets'].items():
            dst = b+'/build/Repetier.ino.elf'
            assert sha256(z.read(dst)).hexdigest() == t['elf_sha256']
            assert flash['boards'][b]['flash'] == t['flash_bytes']
            z.extract(dst, folder)
        rows = subprocess.check_output([sys.executable,'-B',tools/'linked-sram-inventory.py',folder,MERGE], text=True)
        for b,t in summary['targets'].items():
            assert t['elf_sha256'] in rows
            print(next(line for line in rows.splitlines() if line.startswith(b+' '+MERGE)))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (4,5) or sys.argv[4:] not in ([],['--exercise']):
        raise SystemExit('python3 -B consumer_tail.py accepted firmware.zip inventory.log [--exercise]')
    root, archive, log = map(Path,sys.argv[1:4])
    selected = audit(root, log.read_text())
    assert sha256(archive.read_bytes()).hexdigest() == CAN
    with ZipFile(archive) as z:
        assert json.loads(z.read('summary.json'))['sha'] == MERGE
        assert 'All 65536 legacy period values preserved' in z.read('host/task0025-period-table.txt').decode()
        guard = z.read('host/task0034-guarded-drive.txt').decode()
        assert guard.count('37442 actual armed energy/period boundaries') == 4
        assert guard.count('36722 completed direct slot Advance publications') == 4
        if '--exercise' in sys.argv:
            exercise(root, z, *selected)
