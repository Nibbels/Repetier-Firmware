"""RF2000-X44 WDRF comparison for Arduino #3000 and native #1436.

Usage with Python 3.11+ and assertions:
  python3 solo_pair_audit_watchdog_3000.py c48c392c 35798809 2992.zip avr-objdump 3000.zip 1436.zip
Uses the unmodified watchdog trial and assertions for #2997/#1433.
"""
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import solo_pair_audit_watchdog as wd

BUILD = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
ARDUINO = 'a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a'
NATIVE = '3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc'
SYMBOLS = '4fb0cdf957d38b13852c82051f62730e56f8b549b691ebdd8b61daa344fab518'
IMAGES = (
    dict(ELF='1a8fe4e72721cbf3cc5e54ac4f015d4e6c3c36e6ca6a27d0244fae9ab7183d09',
         FLASH='ee93d93d27ad9f38a4ba13c731a75dfccc0ddefbc82bdef05977f833a6d4e45f',
         PINS={'symbols.txt': SYMBOLS,
               'disassembly.txt': 'bbb10215ea016baf5b417ccfb4b691f83729a546a1371569f1715e19b7287148',
               'build/Repetier.ino.hex': '3de4a0f144044c5385150710b21f6a1a7e65c8d986fa68a847a01de28314a89c'}),
    dict(ELF='ab0c8b875f973f58bbffd356c7d37c1c7d4387ad4ccd1222fb4dbe8ca1c56ae6',
         FLASH='9b05752f1cdd83dd805bfc8e2ddf3feb559c600ac829abffdcdbaf6026fb1253',
         PINS={'symbols.txt': SYMBOLS,
               'disassembly.txt': '8f4ebe43593f52ea4e49c120c992beb1cd02f0ade2bba603ff080a6b90b75695',
               'build/Repetier.ino.hex': '4805741a9bc46c7045b69656be4b73e8dc7c3e08040b3f5061acf5d00893fc5e'}))
MODES = ('enable', 'check', 'loop')


def trial(native, mode, source, baseline, objdump, archive, loader, gates):
    # Isolate each schedule, including its initial EEPROM and observer hooks.
    ref = wd.s.candidate_image(baseline)
    with ExitStack() as stack:
        stack.enter_context(patch.multiple(wd.pair, BUILD=BUILD, **IMAGES[1]))
        stack.enter_context(patch.multiple(wd.pair.reference, **IMAGES[0]))
        img = wd.pair.image(archive, objdump, ref, 0x3b2ec, gates=gates, native=native)
        wd.base.observers(stack, ref, img)
        wd.s.attach(img, loader, objdump)
        clean = wd.s.timeout(img)
        clean.candidate = True
        saved, *_ = wd.recovery_panel.first_boot(clean)
        bank = wd.start.synthetic(saved, source)
        test = wd.Watchdog(wd.Recovery(img).handoff(), bank, mode)
        test.execute()
        return sha256(bank).hexdigest(), test.verify_fault(bank)


def run(current, source, baseline, objdump, arduino, native):
    verify = wd.pair.solo_compare.verify
    verify(baseline, '12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1')
    verify(Path(sys.modules['avr_peripherals'].__file__),
           '1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636')
    wd.pair.solo_compare.compare(current, arduino, native, BUILD, ARDUINO, NATIVE, 247996, 530)
    with TemporaryDirectory() as work:
        loader = Path(work)/'boot.hex'
        with ZipFile(arduino) as a, ZipFile(native) as n:
            loader.write_bytes(n.read('replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex'))
            irq = json.loads(a.read('task0032/irq-cpu.json'))
            tools = json.loads(n.read('summary.json'))['toolchain_sha256']
        for tool in ('avr-nm', 'avr-objdump', 'avr-objcopy'):
            verify(objdump.with_name(tool), tools[tool])
        assert objdump.name == 'avr-objdump' and irq['testedMerge'] == BUILD
        vector = irq['boards'][wd.pair.BOARD]['17']
        assert vector['conditionalOwnCpuBudget']['elfSha256'] == IMAGES[0]['ELF']
        gates = vector['pendingAdvanceGate']
        with ProcessPoolExecutor(max_workers=6) as pool:
            jobs = {(i, mode): pool.submit(trial, bool(i), mode, source, baseline, objdump,
                                          archive, loader, gates)
                    for i, archive in enumerate((arduino, native)) for mode in MODES}
            for mode in MODES:
                left, right = (jobs[i, mode].result() for i in range(2))
                assert left == right
                print('MATCH', mode, 'bankSha256', left[0], 'releaseProof=False', flush=True)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 7:
        raise SystemExit(__doc__)
    run(*(Path(p).resolve() for p in sys.argv[1:]))
