"""Task0032 isolated RF2000 single-tool experiment, never a deployment profile.

Build a matched pair from the same source, verify both recovery layouts
and create separate per-image IRQ / transport data. The standard four
production targets and every production checker remain untouched.
"""
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import runpy
import sys
import types
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT/'tools'
BASE = '78c4bc44597ed8ea0174f674d6e748c8dc36bdff'
SINGLE = 'RF2000-Single'
CONTROL = 'RF2000-X44'
BOARDS = (SINGLE, CONTROL)
EXPECTED = {
    SINGLE: 'ff001f4b9ea2e490db22a12c7c3e4033aab67c386c131a6968ccc1b939f27bfb',
    CONTROL: '8a77ca2af80027d465eb34d38b87af4ffa337050e070653420d49e9f80e6b347',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(out):
    spec = importlib.util.spec_from_file_location('capture', TOOLS/'task0003-baseline.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    assert os.environ['SOURCE_DATE_EPOCH'] == '1797850005' and os.environ['TZ'] == 'UTC'
    common = ['DEVICE_TYPE_RF2000', 'NUM_EXTRUDER=1']
    assert module.TARGETS[CONTROL] == common + ['EXT0_EXTRUDER_COOLER_PIN=X44_PIN']
    out.mkdir(parents=True)
    for board in BOARDS:
        definitions = common if board == SINGLE else module.TARGETS[CONTROL]
        stats = module.build_p0_candidate(out, 'arduino-cli', board, definitions)
        (out/(board+'.json')).write_text(json.dumps(stats, indent=2))


def adapted(path, original, replacement, name, args=()):
    # Only the board lists and number of ADC publications change. Keep
    # every path, computed limit, and assertion in the pinned walkers.
    body = path.read_text()
    assert body.count(original) == 1
    module = types.ModuleType(name)
    module.__file__ = str(path)
    with patch.object(sys, 'argv', [str(path), *map(str, args)]):
        exec(compile(body.replace(original, replacement), str(path), 'exec'), vars(module))
    return module


def pack(out, target):
    with ZipFile(target, 'w', compression=ZIP_DEFLATED, compresslevel=1) as archive:
        for directory in (*BOARDS, 'task0032'):
            for path in sorted((out/directory).rglob('*')):
                if path.is_file():
                    archive.write(path, path.relative_to(out))
        archive.write(out/'summary.json', 'summary.json')


def reports(out):
    stats = {}
    for board in BOARDS:
        stats[board] = json.loads((out/(board+'.json')).read_text())
        folder = out/board
        assert stats[board]["recovery_verification"]["boot_replay"]["cases"] == 36
        assert digest(folder/'build/Repetier.ino.elf') == stats[board]['elf_sha256']
        assert digest(folder/'build/Repetier.ino.hex') == EXPECTED[board] == stats[board]['image_sha256']['Repetier.ino.hex']
        assert ('hotend0CoolerDuty' in (folder/'symbols.txt').read_text()) == (board == CONTROL)
        print(board, 'verified HEX', EXPECTED[board], stats[board]['flash_bytes'], stats[board]['global_sram_bytes'], flush=True)
    (out/'summary.json').write_text(json.dumps(dict(sha=BASE, failures=[], targets=stats,
        arduino_core_required='1.8.6', fqbn='arduino:avr:mega:cpu=atmega2560',
        p0_candidate=True, build_profile='standard-recovery', diagnosticOnly=True), indent=2))
    dest = out/'task0032'
    dest.mkdir(exist_ok=True)
    transport = runpy.run_path(str(TOOLS/'task0032/current-transport-linked.py'))['analyze']
    with patch.dict(transport.__globals__, BOARDS=BOARDS):
        tr = transport(lambda name: (out/name).read_bytes())
    (dest/'linked-transport.json').write_text(json.dumps(tr))
    cfg = TOOLS/'task0034'
    sys.path.insert(0, str(cfg))
    sample = adapted(cfg/'pwm_sample_state.py', '"RF2000-X44": 3', '"RF2000-X44": 3, "RF2000-Single": 3', 'pwm_sample_state')
    source = out.with_suffix('.input.zip')
    pack(out, source)
    with patch.dict(sys.modules, pwm_sample_state=sample), (dest/'irq-cpu.json').open('w') as f, contextlib.redirect_stdout(f):
        adapted(cfg/'irq-mask-cfg.py', '("RF1000", "RF2000", "RF2000v2", "RF2000-X44")',
                repr(BOARDS), '__main__', (source, digest(source), '--constant-pwm', '--timer1-own-budget', '--pwm-sample-state'))
    report = json.loads((dest/'irq-cpu.json').read_text())
    for board in BOARDS:
        data = report['boards'][board]
        assert tr['boards'][board]['elf_sha256'] == stats[board]['elf_sha256'] == data['17']['conditionalOwnCpuBudget']['elfSha256']
        print(board, 'PWM', data['22']['acyclicMaskedBodyCycles'], 'RX', tr['boards'][board]['rx_max_cycles'])
    target = out.with_suffix('.zip')
    pack(out, target)
    print('PAIR', digest(target))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    action, path = sys.argv[1:]
    {'build': build, 'reports': reports}[action](Path(path).resolve())
