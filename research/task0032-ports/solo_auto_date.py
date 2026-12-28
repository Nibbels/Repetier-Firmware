"""Generate exact candidate P0 fingerprints for an M115 date change only.

Offline review aid. Does not write pins or approve a build. A distinct
full P0 run with the candidate's actual ELF and listing is still required.
"""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile


def evidence(z, board):
    prefix = board + '/'
    elf = z.read(prefix + 'build/Repetier.ino.elf')
    symbols = z.read(prefix + 'symbols.txt')
    blank, header, body = z.read(prefix + 'disassembly.txt').split(b'\n', 2)
    assert not blank and header.endswith((board + '/build/Repetier.ino.elf:     file format elf32-avr').encode())
    return elf, symbols, body


def identity(elf, symbols, body):
    return sha256(elf).hexdigest(), sha256(symbols + b'\0' + body).hexdigest()


def date_only(before, after):
    """Fixed AVR ELF layout and the two objdump data rows of Com::tFirmware."""
    old, symbols, body = before
    new, current, other = after
    assert symbols == current and len(old) == len(new)
    (start,size), = re.findall(rb'^([a-f0-9]+) ([a-f0-9]+) t Com::tFirmware$', symbols, re.M)
    addr = int(start,16)
    offset = 148 + addr
    n = int(size,16)
    obj = old[offset:offset+n]
    assert obj.startswith(b'FIRMWARE_NAME:Repetier_') and obj.endswith(b'\0')
    marker = b' COMPILED:'
    assert obj.count(marker) == 1
    pos = offset + obj.index(marker) + len(marker)
    assert pos == offset + 40 and old[pos+11:pos+25] == b' FIRMWARE_URL:'
    assert old[:pos] == new[:pos] and old[pos+11:] == new[pos+11:]
    assert new != old
    date = new[pos:pos+11].decode('ascii')
    when = datetime.strptime(date,'%b %d %Y')
    assert date == when.strftime('%b ') + f'{when.day:2d} {when.year:04d}'

    def line(image,i):
        chunk = image[offset+i:offset+i+16]
        return f'{addr+i:8x}:\t'.encode() + chunk.hex(' ').encode() + b'     ' + chunk + b'\n'
    for i in (32,48):
        expected = line(old,i)
        assert body.count(expected) == 1
        body = body.replace(expected,line(new,i))
    assert body == other
    return date


def controls(before, after):
    new, symbols, listing = after
    for i in (0, len(new)-1, new.index(b' COMPILED:')+10):
        damage = new[:i] + bytes([new[i]^1]) + new[i+1:]
        try:
            date_only(before, (damage,symbols,listing))
        except (AssertionError, ValueError):
            continue
        raise AssertionError('unmatched ELF mutation')
    for candidate in ((new,symbols+b' ',listing), (new,symbols,listing+b' ')):
        try:
            date_only(before,candidate)
        except AssertionError:
            continue
        raise AssertionError('unmatched input mutation')


def propose(tools, reference, candidate):
    sys.path.insert(0,str(tools / 'tools/task0034'))
    import linked_ownership as owner
    import linked_structure as structure
    result = {}
    with ZipFile(reference) as a, ZipFile(candidate) as b:
        for z in (a,b):
            assert len(z.namelist()) == len(set(z.namelist()))
        ref = json.loads(a.read('a73-linked.json'))
        actual = json.loads(b.read('a73-linked.json'))
        assert ref['releaseProof'] and not actual['archiveFailures']
        for board in structure.IMAGES:
            before, after = evidence(a,board), evidence(b,board)
            old, listing = identity(*before)
            proof = ref['boards'][board]['reviewedImageOwnership']
            assert structure.IMAGES[board][old] == listing == proof['inputDigest']
            assert old == proof['elf'] and proof['board'] == board
            assert owner.digest(proof) == owner.REVIEW[board]
            assert proof['sourceFingerprint'] == structure.SOURCE
            assert actual['boards'][board]['sourceOwnershipFingerprint'] == structure.SOURCE
            date = date_only(before,after)
            controls(before,after)
            elf, body = identity(*after)
            assert elf == actual['boards'][board]['hashes']['build/Repetier.ino.elf']
            result[board] = dict(date=date, elf=elf, listing=body,
                                 ownership=owner.digest(dict(proof,elf=elf,inputDigest=body)))
    assert len(result) == 4 and len({v['date'] for v in result.values()}) == 1
    return result


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit('Use python3 -B solo_auto_date.py integration-tree 2997.zip candidate.zip')
    print(json.dumps(propose(*(Path(x).resolve() for x in sys.argv[1:])), indent=2))
