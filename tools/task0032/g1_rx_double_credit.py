"""Derive a 6,144 X / 768 E diagnostic from the exact short credit meter.

Run with a fresh destination. Both generated scripts stay outside the repo.
Keep the 48 prefix slots, 127 host credit, 18 bytes per G1, all negative
controls and the unchanged speed, spacing and heater requirements.
A count of 256 repeats the 24-X/3-E spacing of the short 128-command run.
"""
from hashlib import sha256
from pathlib import Path
import re
import sys

PINS = {
    'g1_rx_credit.py': '0c2a7a314a4fe7f75dd23fd8856748cd866f525d529837221abe1039f4366aac',
    'g1_rx_credit_check.py': '497a2ee90694bc4191a9e8f7fba00438a26309f1b1fbe9c732aca69d50d21831',
}


def make(dest):
    dest.mkdir(exist_ok=False)
    counts = '(12, 24, 32, 48, 64, 96, 128)'
    lengths = {384:768, 768:1536, 1536:3072, 2304:4608, 3071:6143, 3072:6144}
    for name, digest in PINS.items():
        data = Path(__file__).with_name(name).read_bytes()
        assert sha256(data).hexdigest()==digest
        s = data.decode()
        assert counts in s
        s = s.replace(counts,'(24, 48, 64, 96, 128, 192, 256)')
        s = re.sub(r'\b(?:384|768|1536|2304|3071|3072)\b',lambda m:str(lengths[int(m[0])]),s)
        if name=='g1_rx_credit.py':
            s=s.replace('finish=940','finish=1740').replace('default=940','default=1740')
        else:
            src='g1_rx_credit.py'
            assert s.count(PINS[src])==1
            s=s.replace(PINS[src],sha256((dest/src).read_bytes()).hexdigest())
        compile(s,name,'exec')
        (dest/name).write_bytes(s.encode())


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    make(Path(sys.argv[1]))
