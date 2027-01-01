"""Compare #3007 with its strict rerun and optionally the #3006 strict review.

Usage: python3 -B reloc_strict.py 3007.zip STRICT_3007 [3006.zip STRICT_3006].
Never qualify an image from the comparison with the older run.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

CURRENT = ('64cd6eefc3847c3d96bcda732c37d0db136f45ec',
           '78a96fe7ba4edc5f2908aedf3a4604f1ad2c786110e41f0b335129613b82c16c',
           '514ce9ff2f060f3976c4362d73e7e78fdef64ce402e837ba976384fe3c7d3231')
PREVIOUS = ('f37aed6bc53913fe7100cc0869e352e302e53b6a',
            '5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb',
            'f5e59badb4e0e5ccb3771d02f85241cc7bd448986520b9e847f652e8450dc0b0')


def digest(data):
    return sha256(data).hexdigest()


def checked(path, report, pins):
    assert digest(path.read_bytes()) == pins[1]
    raw = report.read_bytes()
    assert digest(raw) == pins[2]
    data = json.loads(raw)
    assert data['merge'] == pins[0] and data['archiveSha256'] == pins[1]
    assert data['releaseProof'] and not data['archiveFailures']
    gate = data['p0SoftwareGate']
    boards = {'RF1000','RF2000','RF2000v2','RF2000-X44'}
    assert set(gate['boardChecks']) == boards == set(data['boards'])
    checks = list(gate['sharedChecks'].values())
    assert len(checks) == 4
    for b in boards:
        checks.extend(gate['boardChecks'][b].values())
    assert len(checks) == 48 and all(x is True for x in checks)
    assert gate['negativeMutationCases'] == 470 and gate['releaseProof']
    assert gate['task0036StillMandatory'] and not gate['physicalAcceptance']
    with ZipFile(path) as z:
        if pins == CURRENT:
            embedded = z.read('a73-linked.json')
            assert digest(embedded) == '30f12250d0d24816540b1932c1830d5269a736553758c4c9a5f2165702e26cac'
            other = json.loads(embedded)
            assert other.pop('archiveSha256') == '45e313081acf46bdc7be9927f9a91cc63a22724e690cfe67b24a8a2f0d664629'
            assert other == {k:v for k,v in data.items() if k != 'archiveSha256'}
        for board in sorted(boards):
            hashes = data['boards'][board]['hashes']
            assert len(hashes) == 7
            for name,pin in hashes.items():
                assert digest(z.read(board+'/'+name)) == pin
            # A single temporary path for this build. A single GCC prefix
            # for all LTO partitions in this map. Keep every other byte.
            listing = z.read(board+'/disassembly.txt')
            layout = z.read(board+'/build/firmware.map')
            prefix, = set(re.findall(rb'/tmp/rfx000-p0-[a-z0-9_]{8}/',listing))
            obj, = set(re.findall(rb'/tmp/cc[A-Za-z0-9]{6}(?=\.ltrans)',layout))
            assert prefix in layout and listing.count(prefix) == 1
            hashes['disassembly.txt'] = digest(listing.replace(prefix,b'<build>/'))
            hashes['build/firmware.map'] = digest(layout.replace(prefix,b'<build>/').replace(obj,b'<object>'))
    del data['archiveSha256'], data['merge']
    return digest(json.dumps(data,sort_keys=True,separators=(',',':')).encode())


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3,5):
        raise SystemExit(__doc__)
    first = checked(*map(Path,sys.argv[1:3]),CURRENT)
    print('Strict #3007, embedded match, 48 decisions, 470 controls',first)
    if len(sys.argv) == 5:
        old = checked(*map(Path,sys.argv[3:]),PREVIOUS)
        assert old == first
        print('Separate #3006 strict review matches. Original #3006 decision unchanged.')
