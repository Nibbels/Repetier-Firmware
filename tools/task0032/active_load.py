"""Additional, finite AVR replay for Task0032. Run with Python assertions enabled."""
import json
import sys
from pathlib import Path
from g1_stream_linked import load_inputs
from mesh_cmp_pair import PairWitness, UP
from mesh_active_cmp import ActiveCmpWitness
from mesh_live_linked import ReadyAtAddressStart, PRESS, MAXIMUM_RATE, SEGMENT_SLOTS
from mesh_profile_seed import ProfileSeed
from mesh_host_credit import CreditHost
from command_foreground import checked_frames
from nested_e_linked import MotionPathCharge, receiver_bounds, transmitter_bounds, trial
from usart_rx import UsartRx
from usart_tx import replay_store_orders


class Powered:
    def store(self, addr, value):
        super().store(addr, value)
        self.fg.peripherals.power.store(addr, value, self.fg.clock)

    def report(self, result, x_rises, e_rises):
        out = super().report(result, x_rises, e_rises)
        power = result['actualPeripherals']['actualPoweredLease']
        begin, end = out['firstStartCycle'], out['lastPublicationCycle']
        assert begin < power['grants'][0]['cycle'] < power['actualOutputEdges'][0]['cycle'] < end
        out['poweredThermalCall'] = out.pop('zeroDemandThermalCall')
        out['scope'] = 'hotend0 positive; active clamped CMP, no ECMP; finite linked trace'
        out['poweredLease'] = power
        return out


class HotPair(Powered, PairWitness):
    pass


class HotSingle(Powered, ActiveCmpWitness):
    pass


def replay(mod, img, irq, transport, case, order):
    assert case in ('pair', 'partial-up', 'down')
    down = case != 'partial-up'
    profile = ProfileSeed(slot=2, xs=(40,57,73), ys=(30,51), depths=(19,0,37,5,21,33),
                          reference=16000, manual=10 if down else 15, sense=15 if down else 2,
                          delta=5 if down else -5)
    lines = tuple(range(1,21))
    frames = checked_frames(lines, 'binary-v2')

    def run(tx):
        ee = ReadyAtAddressStart(profile.image())
        rx = UsartRx([], peripheral_first=True)
        host = CreditHost(rx, frames, credit=127, start=85*16000, frame_period=16000)
        witness = (HotPair if case == 'pair' else HotSingle)(ee, frames, [], host, profile)
        return trial(mod, img, MotionPathCharge(irq), ((SEGMENT_SLOTS,SEGMENT_SLOTS,1,1310),)*3,
                     MAXIMUM_RATE, 0, True, 40 if img.board == 'RF2000v2' else 36, False,
                     rx=rx, rx_bounds=receiver_bounds(transport),
                     peripheral_options=dict(adc_start_tie='write-before-edge', foreground=True,
                        powered_heater=True, timer_read_order='early-before-clock',
                        panel_bed_down=PRESS if down else None,
                        panel_bed_up=UP if case == 'pair' else (None if down else PRESS),
                        twi_options=dict(eeprom=ee, sensor=dict(ready_cycle=2080000), control_read_order=order)),
                     foreground=True, dms=True, tx=tx, tx_bounds=transmitter_bounds(transport),
                     commands=lines, command_mode='binary-v2', mesh_service=witness)
    return replay_store_orders(run)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source, archive, board, case, output = sys.argv[1:]
    mod, img, _, irq, transport, source_info = load_inputs(Path(source), Path(archive), board)
    rows = replay(mod, img, irq, transport, case, 'early')
    if any(r['actualPeripherals']['actualTwi']['controlReadTies'] for r in rows):
        rows += replay(mod, img, irq, transport, case, 'late')
    Path(output).write_text(json.dumps(rows))
    print(board, case, len(rows), flush=True)
