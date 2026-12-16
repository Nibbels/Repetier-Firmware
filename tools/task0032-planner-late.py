"""Check zero final E balance at this image's actual latest-service phases.

Historical held reverses have their own fixed payload and timing controls.
No exceptions on adaptive arrivals. Keep the original strict trial.
"""
import os
from pathlib import Path
import sys
from unittest.mock import patch

import late_frontier as lf


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source, zipname, board, count = sys.argv[1:]
    lf.self_test()
    with patch.multiple(lf, SHA=os.environ['TARGET_SHA'], DIGEST=os.environ['ZIP_SHA'], EXPECTED={}):
        lf.run(Path(source), Path(zipname), board, int(count))
