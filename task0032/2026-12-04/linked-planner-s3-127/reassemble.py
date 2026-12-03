#!/usr/bin/env python3
"""Reassemble the exact qualified ZIP after checking every ordered part."""
import hashlib
import json
from pathlib import Path

if not __debug__: raise RuntimeError("Part verification requires Python assertions enabled")


def main():
    base = Path(__file__).resolve().parent
    manifest = json.loads((base / 'package-parts.json').read_text())
    assert manifest['format'] == 'sha256-ordered-binary-parts-v1'
    pieces = []
    for row in manifest['parts']:
        assert Path(row['name']).name == row['name']
        data = (base / row['name']).read_bytes()
        assert len(data) == row['bytes'], row['name']
        assert hashlib.sha256(data).hexdigest() == row['sha256'], row['name']
        pieces.append(data)
    data = b''.join(pieces)
    assert len(data) == manifest['bytes']
    assert hashlib.sha256(data).hexdigest() == manifest['sha256']
    assert Path(manifest['filename']).name == manifest['filename']
    output = base / manifest['filename']
    if output.exists():
        assert output.read_bytes() == data, 'existing ZIP differs; refusing overwrite'
    else:
        with output.open('xb') as handle:
            handle.write(data)
    print(json.dumps(dict(file=output.name, bytes=len(data),
                         sha256=manifest['sha256'], status='PASS')))


if __name__ == '__main__':
    main()
