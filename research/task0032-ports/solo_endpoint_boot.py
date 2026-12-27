"""Both startup banks and the B4096 stop sweep, using #2995."""
from pathlib import Path
import sys
from unittest.mock import patch

import joint_auto
import joint_three_start as base
from solo_endpoint_inputs import PINS
from solo_endpoint_packets import validate


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 7:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995')
    *args, root, archive = (Path(arg).resolve() for arg in sys.argv[1:])
    validate(root, archive)
    with patch.dict(joint_auto.PINS, PINS), patch.object(base.Shifted, 'flag_offset', 14784 - 4096):
        base.run(*args, root, m400=True)
