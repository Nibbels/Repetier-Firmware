#!/usr/bin/env python3
"""Verify and concatenate the immutable S3.132 evidence parts."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--parts', type=Path, default=Path(__file__).resolve().parent)
    p.add_argument('--out', type=Path, default=Path('e-restart-s3-132.zip'))
    a=p.parse_args();assert __debug__ and not a.out.exists()
    info=json.loads((a.parts/'parts.json').read_text());total=hashlib.sha256();count=0
    with tempfile.NamedTemporaryFile(dir=a.out.resolve().parent,delete=False) as f:
        staged=Path(f.name)
        try:
            for row in info['parts']:
                data=(a.parts/row['name']).read_bytes()
                assert hashlib.sha256(data).hexdigest()==row['sha256'] and len(data)==row['bytes'],row['name']
                total.update(data);count+=len(data);f.write(data)
            assert total.hexdigest()==info['sha256'] and count==info['bytes']
            f.flush();staged.replace(a.out)
        finally:
            staged.unlink(missing_ok=True)
    print(info['sha256'],a.out)


if __name__=='__main__':main()
