"""Restore the S3.134 tar.zst from the adjacent parts and verify its SHA-256."""
import argparse
import hashlib
from pathlib import Path

EXPECTED = 'b3a3221245ec3a6b4ad15d0970ce42e2ac81bdd3f7307b4a22c859f246c81186'
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('output', type=Path)
args = p.parse_args()
parts = sorted((Path(__file__).resolve().parent / 'parts').glob('ci.tar.zst.part*'))
hash_value = hashlib.sha256()
with args.output.open('xb') as output:
    for part in parts:
        raw = part.read_bytes()
        output.write(raw)
        hash_value.update(raw)
if hash_value.hexdigest() != EXPECTED:
    args.output.unlink()
    raise ValueError('Part digest mismatch')
print(hash_value.hexdigest())
