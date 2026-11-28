#!/usr/bin/env python3
"""Candidate-only explicit low time between base and ECMP extra STEP."""
import argparse
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--root", type=Path, required=True)
args = parser.parse_args()
p = args.root / "Repetier/StepExecutor.cpp"
s = p.read_text()
old = """                        // Normalize the remainder between the two step pulses.
                        Extruder::unstep();
                        Printer::extrusionCompensation.consumeExtraStep(forward);
                        Extruder::step();"""
new = """                        // The fixed-point normalization is not a timing guarantee.
                        Extruder::unstep();
#ifdef __AVR__
                        static_assert(F_CPU == 16000000UL, "requalify ECMP pulse timing for another clock");
                        // Minimum 31 CPU cycles (1.9375 us), independent of optimizer.
                        asm volatile(".rept 31\\n\\tnop\\n\\t.endr" ::: "memory");
#endif
                        Printer::extrusionCompensation.consumeExtraStep(forward);
                        Extruder::step();"""
assert s.count(old) == 1, "unexpected ECMP source"
p.write_text(s.replace(old, new))
