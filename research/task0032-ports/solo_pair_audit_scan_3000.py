"""Recheck scan-point selection on the exact X44 #3000 / #1436 pair.

Usage: python3 -B solo_pair_audit_scan_3000.py 3000.zip 1436.zip
"""
from pathlib import Path
import sys
from unittest.mock import patch

from solo_compare import verify
import solo_pair_audit_scan as scan
from solo_pair_audit_watchdog_3000 import ARDUINO, NATIVE, BUILD, IMAGES


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    verify(Path(scan.__file__), '071bc4b1490f51447215531ca84cabf7e4143437dec398c27d47b46cb35e104d')
    # Reject swapped or mixed builds before either linked sweep starts.
    verify(Path(sys.argv[1]), ARDUINO)
    verify(Path(sys.argv[2]), NATIVE)
    pins = tuple((archive, image['ELF'], image['PINS']['build/Repetier.ino.hex'])
                 for archive, image in zip((ARDUINO, NATIVE), IMAGES, strict=True))
    with patch.multiple(scan.raw, REV=BUILD, PINS=pins):
        scan.main()
