"""N59 published before dispatch of N58. Optional raw 144024319 capture."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import credit_bound as bound, credit_reg as wire

F = wire.F
BASE = 18709 - 16640  # current_floor, N59 end through TX head
SHIFT = BASE - bound.BASE


def check():
    data = wire.profile()
    c = wire.terms(data, 59)
    assert [len(data[i]) for i in range(59, 65)] == [19] * 6
    assert list(c.values()) == [80, 80, 68, 56, 44, 32, 20]
    assert wire.ack(59) == wire.ack(58) == wire.ack(60) == 7
    for j in c:
        lf = wire.grants(59, j)
        ends = wire.send(data, 59, lf)
        assert ends[-1] - lf[59] == c[j] * F
    # Same five 19-byte successors and ACK length as for N58. Only BASE changes.
    assert BASE == 2069 and bound.earliest(SHIFT) == 2315
    for g in range(65, 71):
        for k in (16, 17, 18):
            d = max(0, bound.required(g, k) - SHIFT)
            assert d == max(0, 558 * (88 - g - k) - 2029)
            assert bound.count(g, SHIFT + d) <= k
            if d:
                assert bound.count(g, SHIFT + d - 1) == k + 1
    assert [bound.count(67, SHIFT + d) for d in (0, 202, 203, 760, 761)] == [18, 18, 17, 17, 16]
    assert [bound.count(67, SHIFT, wait) for wait in (842, 843)] == [17, 16]


def capture(raw):
    assert sha256(raw).hexdigest() == '8c79cfd35a7c37b32a4e4f571a26fb16fcd4e3f2ea56bb6a9ca6c64119c6c42e'
    d = json.loads(raw)
    s = d['start']
    assert s == 144024319 and d['done']
    heads = [r[0] - s for r in d['txevents'] if r[0] > s and r[2] == 0x672]
    assert heads[:2] == [13685, 25986] and heads[85:87] == [59264, 74568]
    assert d['commands'][50] - s == 27856
    text, busy = d['tx'].split('ok 58\r\nok 59\r\n')[1].split('ok 60\r\n')[0].split('busy:')
    assert text.startswith('T:') and len(text) == 66 and busy == ' processing\r\n'
    assert [r[1] - s for r in d['rows']['26'] if r[1] > s][8] == 25997
    assert [t - s for n, t in d['acks'][43:46]] == [18218, 30519, 88759]
    assert not any(s <= t <= s + 88759 for t, _ in d['controllers'])
    assert [t - s for _, t, _ in d['packets'][49:51]] == [65280, 89399]
    assert d['packets'][49][2] - s == 77440
    sample, = [r for r in d['samples'] if r['t'] - s == 73525]
    assert sample['event'] == 'command' and sample['lines'] == 2
    assert bytes.fromhex(sample['tx']) == b'y: processing\r\n'
    assert sample['udrEnd'] - s == 74679
    ends = list(range(65280 + F, 77440 + 1, F))
    assert wire.remaining(ends, 73525) == (7, 75)
    r = 30519 + 67 * F
    assert r == 73399 and wire.remaining(ends, r) == (7, 201)
    assert [wire.remaining([v + p for v in ends], r)[0] for p in (6199, 6200)] == [16, 17]


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (1, 2):
        raise SystemExit(__doc__)
    check()
    if len(sys.argv) == 2:
        capture(Path(sys.argv[1]).read_bytes())
    print('N59 before M105 dispatch, conditional, capture checked:', len(sys.argv) == 2)
