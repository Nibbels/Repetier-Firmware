"""Credit after the productive X cut. End at the first RX RETI with no backlog.

python3 -B -m parallel.d.next_ack SOURCE 3006.json 3006.zip 1442.zip
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from parallel.d import x_pair, x_required, x_services, x_topology

FRAME = 640


def gate(last, before, during=None):
    """Five lines, ACKs strictly in sequence after N14 M110, no resends.

    Last packet of the old tail, highest numbered ACK LF already written
    to UDR and optional numbered ACK LF written at this TX selection.
    An unnumbered line, a normal data byte or no store counts as None.
    """
    if any(type(n) is not int for n in (last, before)) or not 19 <= last <= 272:
        raise ValueError('outside the five-line cut')
    if not last-5 <= before < last:
        raise ValueError('incompatible old credit')
    if during is not None and (type(during) is not int or during != before+1 or during >= last):
        raise ValueError('out of order or premature ACK')
    needed = last+1-5
    if before >= needed:
        return 'earlier'
    return 'current' if during == needed else 'later'


def first_end(write, shift_until=0, extra=0):
    """Lower bound for the first new completion relative to the selected TX."""
    if any(type(t) is not int for t in (write, shift_until, extra)) or min(write, shift_until, extra) < 0:
        raise ValueError('invalid credit times')
    # Serialize LF, wait one frame after LF, serialize first new byte.
    return max(shift_until, write) + 3*FRAME + extra


def need_first(old, reti):
    """Enough to prevent a third end by the two-byte bound, inclusive."""
    if type(old) is not int or old not in (1, 2) or type(reti) is not int or reti < FRAME:
        raise ValueError('expected one or two old ends')
    return reti + 1 - (2-old)*FRAME


def age_limit(old, first, tx, tail, pauses=0):
    """Maximum independent read age guaranteeing a gap before the first new end."""
    if type(old) is not int or old not in (1, 2):
        raise ValueError('bad tail size')
    if any(type(t) is not int or t < 0 for t in (first, tx, tail, pauses)) or not 0 < tx < FRAME:
        raise ValueError('invalid time')
    return first-1-tx-(old-1)*FRAME-pauses-tail


def linked(source, pair, z, n):
    board = x_pair.BOARD+'/'
    sketch = board+'build/sketch/'
    names = [name for name in z.namelist() if name.startswith(sketch)
             and name.endswith(('.c','.cpp','.h','.hpp','.ino','.inc','.S'))
             and re.search(br'\bUDR0\b', z.read(name))]
    assert names == [sketch+'UsbSerial.cpp']
    raw = (source/'Repetier/UsbSerial.cpp').read_bytes()
    assert z.read(names[0]).partition(b'\n')[2] == raw
    assert [s.strip() for s in raw.splitlines() if b'UDR0' in s] == [
        b'const uint8_t byte = UDR0;', b'UDR0=tx_.bytes[tail];']
    irq = x_topology.tools(source)
    vectors, _ = x_topology.capture(irq, z, n)
    site = {25:0x339aa, 26:0x33966}
    direct = set()
    for archive in (z, n):
        listing = archive.read(board+'disassembly.txt').decode()
        direct = {int(pc,16) for pc in re.findall(
            r'^\s*([0-9a-f]+):[^\n]*\b(?:lds|sts)\s+[^\n]*0x00[Cc]6\b', listing, re.M)}
        assert direct == set(site.values())
    result = {}
    for vec in (25, 26):
        g, blocked, price, ins = vectors[vec]
        assert set(g) == set(blocked)
        root, = (u for u in g if not g.in_degree(u))
        end, = (u for u in g if not g[u])
        assert ins[end[0]][1] == 'reti' and irq['cost']('reti') == 5
        pc = site[vec]
        op = 'lds' if vec == 25 else 'sts'
        assert ins[pc][1] == op and irq['cost'](op) == 2
        assert '0x00c6' in x_services.args(ins, pc)
        assert all(len(g[u]) == 2 for u in g if ins[u[0]][1].startswith('br'))
        routes = sorted((t[pc]+2 if pc in t else 0, endtime)
                        for t, endtime in x_services.paths(g, root, end, price))
        result[vec] = routes
    assert result[26] == [(0,61), (42,74), (42,78), (42,84)]
    assert result[25] == [(33,66), (33,66), (33,79), (33,82)]
    assert pair['services']['tx'] == 84 and pair['services']['rx'] == [82,33]
    return result


def run(root, report, arduino, native):
    commit, pins = x_pair.INPUTS['3006']
    for path, digest in zip((report, arduino, native),
                            (x_required.PAIRS['3006'], *pins), strict=True):
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('wrong paired input '+str(path))
    pair = json.loads(report.read_bytes())
    assert pair['sha'] == commit
    with ZipFile(arduino) as z, ZipFile(native) as n:
        assert [x_pair.verify(archive, commit) for archive in (z, n)] == pair['elf']
        costs = linked(root.resolve(), pair, z, n)
    write, tx = costs[26][-1]
    read, rx = costs[25][-1]
    first = first_end(write)
    rows = {k:[need_first(m, s['reti'][1])-first for m in (1, 2)]
            for k, s in pair['limits']['gap'].items()}
    ages = [age_limit(m, first, tx, rx-read) for m in (1, 2)]
    return dict(sha=commit, costs=costs, earliest=first, extra=rows,
                maxAge=ages, conditional=True, releaseProof=False, runHistory=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit(__doc__)
    print(json.dumps(run(*map(Path,sys.argv[1:])), sort_keys=True))
