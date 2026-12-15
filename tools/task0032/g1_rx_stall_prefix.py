"""Reproduce the 2901 RF1000/150 forced stall and account for the open ISR.

The original observer records a span only after clock.run returns. Cut
instead interrupts the foreground's pending watchdog feed inside vector 22.
Require a byte-for-byte match of the decoded original capture before
accounting for the observed prefix. Do not invent a return or extra cycles.
"""
import json
from pathlib import Path
import sys
import zlib


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    source, archive, evidence, original, output = map(Path, sys.argv[1:])
    sys.path.insert(0, str((source / 'tools/task0032').resolve()))
    import g1_progress_stall as stall
    assert stall.SHA == '2a9faa7748b776846e344bdc8363e7fd20c6e409'
    assert not output.exists()
    saved = zlib.decompress(original.read_bytes())
    doc = json.loads(saved)
    assert (doc['board'], doc['feed']) == ('RF1000', 150)
    assert doc['sha'] == stall.SHA and doc['digest'] == stall.DIGEST
    setup = stall.Stalled.setup
    current = []

    def observe(work, fg, *args):
        setup(work, fg, *args)
        write = fg.peripherals.write

        def watch(*params):
            try:
                return write(*params)
            except stall.Cut as stop:
                event = fg.peripherals.current
                assert event['vector'] == 22
                assert fg.clock.vector == 17 and fg.clock.resume is not None
                assert event['start'] == fg.clock.peripheral_active['start']
                current.append((fg.clock.entry, event['start'], stop.args[0]['clock']))
                raise

        fg.peripherals.write = watch

    stall.Stalled.setup = observe
    try:
        stall.run(archive, evidence, 'RF1000', output, feed=150)
    except AssertionError:
        if not output.exists():
            raise
        assert zlib.decompress(output.read_bytes()) == saved
    else:
        raise AssertionError('Expected the original accounting failure')
    (start, nested, end), = current
    cut = doc['cut']
    assert cut['foreground'][-1][1] == start
    assert max(r['end'] for r in cut['irqSpans']) <= start
    assert start < nested < end
    assert end == cut['clock']
    deadline = cut['deadline5'] * 256
    assert start < deadline < cut['heaterEdges'][-1][0] < end
    cut['irqSpans'].append(dict(vector=17, start=start, end=end, nested=False, partial=True))
    cut['irqSpans'].append(dict(vector=22, start=nested, end=end, nested=True, partial=True))
    result = stall.check(cut, doc['stall'])
    assert result['deadline'] == deadline
    print(json.dumps(dict(timer1=[start, end], pwm=[nested, end], missing=deadline-start,
                          result=result, releaseProof=False)))


if __name__ == '__main__':
    main()
