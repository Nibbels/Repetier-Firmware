#!/usr/bin/env python3
"""Independent counted-event admission/identity and actual page regression.

Retains the Stage B admission oracle against the current production headers;
physical EEPROM, scheduler timing and linked AVR are outside this test.
"""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
    exe = Path(d) / 'admission'
    subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=undefined', '-fno-sanitize-recover=all',
                    '-I', str(root / 'Repetier'), str(root / 'tests/cu066-counted-admission.cpp'),
                    '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True, timeout=30)
