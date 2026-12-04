"""Compare two RF2000 application image archives with the actual linked oracle."""
import argparse
import json
from pathlib import Path
import runpy
import statistics
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('checkout', type=Path)
parser.add_argument('before', type=Path)
parser.add_argument('after', type=Path)
args = parser.parse_args()
root = args.checkout.resolve() / 'tools/task0032'
sys.path.insert(0, str(root))
limits = runpy.run_path(str(root / 'current-ramp-linked.py'))['linked_caps']
interpreter = runpy.run_path(str(root / 'current-direct-energy-linked.py'))['sl'].lt.load_interpreter()
rows = [limits(interpreter.Image(image, 'RF2000'), interpreter) for image in (args.before, args.after)]
assert [(r['input'], r['resultBits']) for r in rows[0]] == [(r['input'], r['resultBits']) for r in rows[1]]
for group in rows:
    for clipped in (True, False):
        clocks = [row['cycles'] for row in group if row['clipped'] == clipped]
        print(json.dumps(dict(clipped=clipped, count=len(clocks), minimum=min(clocks), mean=statistics.mean(clocks), maximum=max(clocks))))
