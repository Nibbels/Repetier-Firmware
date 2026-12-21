"""Measure both sides of the three affected native X windows.

Pass the same five arguments as task0032-rise-avr.py, then a case name
(fast, burst or restart) and signed initial interval offset in us (-500, 0, 500).
The reference windows are anchored to the first affected G1 in either build.
Keep the same windows even when changing the initial interval removes the
filter event. Only the timestamps of physical X rises enter the speeds.
"""
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

probe = runpy.run_path(str(Path(__file__).with_name('task0032-rise-avr.py')))
anchors = {'fast': 43, 'burst': 59, 'restart': 59}


def measure(edges, ends):
    data = probe['measurements'](edges, ends)
    assert len(ends) == 256 and len(edges) == ends[-1]

    def speed(n, size):
        # Exclude the entering period like the native inner-window metric.
        first, last = ends[n-2], ends[n+size-2]-1
        assert first < last
        return probe['HZ'] * (last-first) / (probe['XY'] * (edges[last]-edges[first]))

    n = anchors[sys.argv[-1]]
    data['anchor'] = n
    data['before8'] = speed(n-8, 8)
    data['after8'] = speed(n, 8)
    data['localChange'] = data['after8'] - data['before8']
    data['rolling8'] = [speed(i, 8) for i in range(2, 250)]
    data['crossing'] = edges[ends[n-2]] - edges[ends[n-2]-1]
    return data


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 8:
        raise SystemExit(__doc__)
    offset = int(sys.argv.pop())
    case = sys.argv[-1]
    assert case in anchors and offset in (-500, 0, 500)
    initial, *rest = probe['CASES'][case]
    with patch.dict(probe['CASES'], {case: (initial + offset, *rest)}), \
         patch.dict(probe['main'].__globals__, measurements=measure):
        probe['main']()
