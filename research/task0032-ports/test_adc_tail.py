"""Finite ADC tail checks. Run with the pinned observer's tools/task0032
and the RF2000 Solo harness directory on PYTHONPATH, assertions enabled.
"""
from copy import deepcopy
from pathlib import Path
import runpy
import unittest

from avr_peripherals import WarmAdc
from solo_adc import check_tail, controls, validate

HERE = Path(__file__).resolve().parent
JOINT = HERE.parents[1] / "tools/task0032-single-joint.py"
adc_margin = runpy.run_path(str(JOINT))["adc_margin"]


def fixture(stop, phase=0, order="write-before-edge"):
    """One real warm ADC result and one restart. The ISR times are synthetic."""
    adc = WarmAdc(phase, start_tie=order)
    adc.read(0x7a, 4200, 4202)
    adc.read(0x78, 4205, 4207)
    adc.read(0x79, 4207, 4209)
    value = adc.read(0x7a, 4210, 4212) | 0x50
    adc.write(0x7a, value, 4250)
    adc.advance(stop)
    service = dict(start=4160, end=4251, adcControlWrites=[(4250, value)],
                   adcControlReads=[(4200, 4202), (4210, 4212)])
    return dict(stopCycle=stop, adcSamplesConsumed=1, adc=adc.report(),
                initialState=dict(adcPrescalerPhase=phase, adcStartTieOrder=order),
                actualPwmServices=[service])


class Tail(unittest.TestCase):
    def test_pending_by_21(self):
        p = fixture(4331)
        original = deepcopy(p)
        adc, service = p["adc"], p["actualPwmServices"][0]
        self.assertEqual(adc["nextEvent"] - p["stopCycle"], 21)
        check_tail(p)
        self.assertEqual(adc_margin(p, 4331), 4352 + 13*128 - 4207)
        controls()
        sample = (adc["starts"][0], adc["completions"][0], service["adcControlReads"],
                  adc["resultReads"][0], service["adcControlWrites"][0])
        self.assertEqual(validate([sample], 0), (2408, 2408, 1))
        self.assertEqual(p, original)

    def test_inclusive_edges(self):
        for order in ("write-before-edge", "edge-before-write"):
            for phase in range(128):
                start = next(c for c in range(4250, 4379)
                             if (c+phase) % 128 == 0 and (c > 4250 or order == "write-before-edge"))
                done = start + 13*128
                for stop in (start-1, start, done-1, done):
                    if stop < 4251:
                        continue
                    p = fixture(stop, phase, order)
                    check_tail(p)
                    self.assertEqual(adc_margin(p, stop), done - 4207)
                    self.assertEqual(p["adcSamplesConsumed"], 1)

    def test_damaged_trace(self):
        for name, damage in {
            "missing request": lambda a, b: b.update(adcControlWrites=[]),
            "ADSC not set": lambda a, b: a.update(control=0x87),
            "bad write": lambda a, b: b.update(adcControlWrites=[(4250, 0x97)]),
            "wrong phase": lambda a, b: a.update(prescalerPhase=1),
            "stale edge": lambda a, b: a.update(nextEvent=4224),
            "off divider": lambda a, b: a.update(nextEvent=4353),
            "skipped edge": lambda a, b: a.update(nextEvent=4480),
            "missing completion": lambda a, b: a["completions"].clear(),
            "false start": lambda a, b: a["starts"].append(dict(cycle=4352, channel=13)),
            "stale read": lambda a, b: a["resultReads"][0].update(highCycle=4250),
        }.items():
            with self.subTest(name=name):
                p = fixture(4331)
                damage(p["adc"], p["actualPwmServices"][0])
                self.assertRaises(AssertionError, check_tail, p)
                self.assertRaises(AssertionError, adc_margin, p, p["stopCycle"])
        for stop in (4352, 4352+13*128):
            p = fixture(stop-1)
            p["stopCycle"] = stop
            self.assertRaises(AssertionError, check_tail, p)
            self.assertRaises(AssertionError, adc_margin, p, stop)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    unittest.main()
