#!/usr/bin/env python3
"""Verify retained Canonical members and replay the immutable S3.131 case."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--canonical', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    inputs = json.loads((here / 'inputs.json').read_text())
    with tempfile.TemporaryDirectory() as work:
        linked = Path(work) / 'linked.zip'
        with zipfile.ZipFile(linked, 'w', compression=zipfile.ZIP_DEFLATED) as image:
            for name, expected in inputs['usedCanonicalMembers'].items():
                data = (args.canonical / name).read_bytes()
                assert hashlib.sha256(data).hexdigest() == expected, name
                if name in inputs['linkedZipMembers']:
                    image.writestr(name, data)
        subprocess.run([sys.executable, '-B', str(here / 'verify_witness.py'),
                        '--predecessor', '--source', str(args.source),
                        '--evidence', str(args.canonical), '--linked-zip', str(linked),
                        '--out', str(args.out)], check=True)
    assert args.out.read_bytes() == (here / 'reset-witness-1853.json').read_bytes()


if __name__ == '__main__':
    main()
