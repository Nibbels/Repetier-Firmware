"""Finite RF2000-Single replay with one manually enabled port at warm entry.

Use three independent hypotheses, never infer machine wiring. No prior
EEPROM reads, physical load, pump or electrical edge is modeled. Motion,
heater, credit and port writes execute the linked firmware unmodified.
"""
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

D = Path(__file__).parent.resolve()
REPLAY = runpy.run_path(str(D/'task0032-single-replay.py'))
PINS = {'X42': (0x28, 4), 'X44': (0x28, 5), 'X45': (0x31, 4)}


def run(harness, source, port):
    evidence = Path(source).resolve()
    archive = evidence.with_suffix('.zip')
    board = 'RF2000-Single'
    assert REPLAY['digest'](evidence/board/'build/Repetier.ino.hex') == REPLAY['PAIR']['EXPECTED'][board]
    reg, bit = PINS[port]
    mask = 1 << bit
    with TemporaryDirectory() as work:
        tools = REPLAY['specialize'](Path(work), Path(harness).resolve(), archive)
        from peripheral_fixture import WarmPeripherals, ram_symbol
        import g1_stream_linked as stream

        class Latched(WarmPeripherals):
            def __init__(self, c, **kwargs):
                super().__init__(c, **kwargs)
                assert self.foreground and self.power and c.img.board == board
                assert not c.mem[reg] & mask
                for name, pos in [('AccessoryOutputs12_GLOBAL__N_16statesE', 4),
                                  ('CaseFan12_GLOBAL__N_18selectedE', 1)]:
                    symbol = ram_symbol(c.img, name)
                    assert c.img.sizes[symbol] == pos
                    if pos == 4:
                        states = c.img.addr(symbol)
                    else:
                        mode = c.img.addr(symbol)
                assert not any(c.mem[states+2:states+4]) and not c.mem[mode]
                c.mem[0x27] |= 0x30  # both unassigned accessory FETs are outputs
                assert c.mem[0x30] & 16
                if port == 'X45':
                    c.mem[mode] = 2  # CaseFan::Mode::On
                else:
                    c.mem[states+(2 if port=='X42' else 3)] = 1
                c.mem[reg] |= mask
                self.saved = (states, mode, bytes(c.mem[states+2:states+4]), c.mem[mode])
                print('WARM', port, self.saved, flush=True)

            def report(self, now):
                report = super().report(now)
                states, mode, accessory, case = self.saved
                assert self.c.mem[states+2:states+4] == accessory and self.c.mem[mode] == case
                assert self.c.mem[reg-1] & self.c.mem[reg] & mask
                edges = [t for t,addr,old,new in self.gpio_writes if addr==reg and (new^old)&mask]
                assert not edges
                print('LATCH', port, 'high throughout, no edges', flush=True)
                return report

        runner = tools/'task0032-feed-indexed.py'
        with patch.object(stream, 'WarmPeripherals', Latched), patch.object(sys, 'argv',
                [str(runner), str(evidence), str(archive), board, 'v2-100', '6000']):
            runpy.run_path(str(runner), run_name='__main__')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*sys.argv[1:])
