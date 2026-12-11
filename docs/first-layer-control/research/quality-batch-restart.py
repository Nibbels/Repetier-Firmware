"""Task0043: conditional quality-only partial batch reset, no shipping change.
Usage: python3 quality-batch-restart.py Repetier scratch_directory
The caller's classification, fresh sequence, motion/thermal context and
absolute deadline are independent premises, not supplied by the average.
"""
from pathlib import Path
import hashlib
import subprocess
import sys

fw = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
raw = (fw / 'PressureMeasurement.h').read_bytes()
assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == '67a8861de9a453f301c7e0775565a054df01ca5f'
s = raw.decode()
anchor = '    void readFailed() { result_ = Result::ReadError; }'
assert s.count(anchor) == 1
s = s.replace(anchor, '''    // Research overlay only. Call for a fresh, otherwise eligible sample
    // whose independently witnessed motion quality alone is unsuitable.
    // The next conversion may start at this publication's same timestamp.
    bool discardPartialBatchAfter(uint32_t rejectedStartedAtMs) {
        if (!acceptsSample(rejectedStartedAtMs)) return false;
        startBatch(rejectedStartedAtMs, 0);
        return true;
    }

''' + anchor)
(out / 'PressureMeasurement.h').write_text(s)
subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                '-fno-sanitize-recover=all','-I',str(out),
                str(Path(__file__).with_suffix('.cpp')),'-o',str(out/'quality-batch-restart')],check=True)
subprocess.run([str(out/'quality-batch-restart')],check=True)
