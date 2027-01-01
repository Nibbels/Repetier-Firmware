"""Wire timing derived from A's published Solo V2 trace, without private raw data."""
from hashlib import sha256
import json
from pathlib import Path
from struct import calcsize
import sys

REV = 'b6828e224f912ce7d25fabdaac55db65783523a8'
FILES = {
    'solo_route_check.py':'e3d644323f50c7c7f6a216c92229461bc97db50e28f7ab0e000562b726ff7fe7',
    'solo_endpoint_print_check.py':'24c309671de4920c5842b51625851bc5c1a2bca5e5c22f9100c0946094422c8f',
    'joint/solo_credit.py':'eb8c5826e8d17fba715820854459402c057dfce81ff45d0abdfc1c13a991e5c8',
    'solo_endpoint_pause.py':'ac4c1f44cad63b3b8e324703f532d9620c37ffc78c460ee5a2b86ffa098f0afa',
    'solo_endpoint_binary.py':'b4a2bed1ddfc323b5d64c74e4ada5752be360cfa99425d48eac3574c73364b06',
    'parallel/a/reloc_v2.md':'a41d6cdac25ce06131ed152237ce05f41442a33207e560a24af93e4d70eff087',
    'parallel/a/reloc_v2.py':'7301ee0e358b2d46480948e266503e47484fec6d56ccf5dfe0e2653eac6821cc',
    'parallel/a/reloc_v2_check.py':'eadd5ab2b85f5982c89626e6ae7bb38b338380d265cb2ece70deddd9d507bab6',
}
MS, BYTE = 16_000, 640
FRAME = calcsize('<HHHHfff')+2
ORIGIN, REMOVED, TEST = 143_644_506, 148_514_341, 148_166_726
MIN_READ, MAX_READ, MAX_FULL = 33, 898, 107_230


def wire(delay):
    """First bit, first completed character and frame completion of N238."""
    if type(delay) is not int or delay < 0:
        raise ValueError('extra pause in whole CPU cycles')
    start = ORIGIN + delay
    return start, start + BYTE, start + FRAME*BYTE


def cut():
    start, first, last = wire(275*MS)
    # The measured upper bound for reading any received byte applies to the
    # last one as well. This makes no assumption about parser scheduling.
    if not start < first < last+MIN_READ <= last+MAX_READ < TEST:
        raise ValueError('wire/read overlap')
    late, _, _ = wire(500*MS)
    if late != 151_644_506 or late <= REMOVED:
        raise ValueError('500 ms origin')
    # Only an unchanged prehistory supports moving the cut. Allow neither
    # an equal start bit nor an equal byte end at the removal cycle.
    bit = REMOVED-ORIGIN+1
    end = bit-BYTE
    return dict(firstBit275=start, firstEnd275=first, frameEnd275=last,
                beforeTest=TEST-last, readBeforeTestAtLeast=TEST-last-MAX_READ,
                readBeforeTestAtMost=TEST-last-MIN_READ,
                beyondOneFull=TEST-last-MAX_READ-MAX_FULL,
                noBit500=late-REMOVED, firstBitAfter=bit, firstEndAfter=end,
                noBitWholeMs=(bit+MS-1)//MS, noEndWholeMs=(end+MS-1)//MS)


def verify(root):
    for name, digest in FILES.items():
        if sha256((root/name).read_bytes()).hexdigest()!=digest:
            raise ValueError(name)
    return cut()


if __name__ == '__main__':
    if len(sys.argv)!=2:
        raise SystemExit('supply A research/task0032-ports at '+REV)
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True))
