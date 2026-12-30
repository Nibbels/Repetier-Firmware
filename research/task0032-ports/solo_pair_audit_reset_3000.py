"""RF2000-X44 reset and marker checks. Pass Arduino #3000 and native #1436 ZIPs."""
from pathlib import Path
import sys
from unittest.mock import patch

from solo_compare import verify
import solo_pair_audit as reset
import solo_pair_audit_marker as marker
from solo_pair_audit_watchdog_3000 import ARDUINO, NATIVE, BUILD, IMAGES


def run(arduino, native):
    verify(arduino, ARDUINO)
    verify(native, NATIVE)
    pins = tuple((archive, image['ELF'], image['PINS']['build/Repetier.ino.hex'])
                 for archive, image in zip((ARDUINO, NATIVE), IMAGES, strict=True))
    with patch.multiple(reset.raw, REV=BUILD, PINS=pins):
        reset.run(arduino, native)
        marker.run(arduino, native)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(p).resolve() for p in sys.argv[1:]))
