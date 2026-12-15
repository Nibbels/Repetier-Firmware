"""Compare verified long on/off captures at a common wire byte count.

Run g1_rx_full_period.py (or --verify-only) for each capture first.
A loss prefix counts as failure even when more bytes were admitted.
"""
import argparse
from bisect import bisect_left
import json
from pathlib import Path
from rx_long_compare import load, DUE


def collect(path, mode):
    trace, meta = load(path, mode)
    receipt = json.loads(path.with_suffix('.json').read_bytes())
    assert (meta['archive'], meta['sha'], meta['elf']) == (
        receipt['archiveSha256'], receipt['sha'], receipt['elf'])
    assert not receipt['releaseProof'] and receipt['checked']['offset'] == 0
    assert meta['work']['start'] == 54400000 and meta['work']['transportStart'] == 56320000
    a = next(v for v in trace['anchors'] if v['generation'] == 1)
    assert a['entry'] == a['exit'] == 0 and a['at'] == trace['anchors'][3]['at']
    row = trace.pop('raw')
    failed = row['status'] == 'rx-loss'
    label = 'prefix' if failed else 'full'
    data = receipt[label]
    assert data['slack'] > 0
    s, t = trace['start'], trace['end']
    def n(key):
        return bisect_left(trace[key], t) - bisect_left(trace[key], s)
    assert bisect_left(trace['reads'], s) == bisect_left(trace['freed'], s)
    peak = n('reads') - n('freed')
    if failed:
        loss = receipt['checked']['loss']
        assert peak == loss['offered'] - loss['consumed'] == 256
        assert loss['cycle'] == row['loss']['cycle'] and loss['cycle'] >= t
        stop = loss['cycle']
    else:
        assert data['irqDue'] == DUE and data['visitMax'] <= 127 and peak == data['peak']
        assert len(trace['reads']) == len(trace['freed']) == 10112
        stop = data['elapsed']
    report = dict(sha=meta['sha'], archive=meta['archive'], elf=meta['elf'], capture=trace['sha'],
                  status=row['status'], stop=stop, firstActivation=a['at'], slack=data['slack'],
                  offered=len(trace['reads'])-112, peak=peak,
                  peakWindow=dict(start=s, endExclusive=t, arrived=n('reads'), freed=n('freed'),
                                  x=n('x'), e=n('e')))
    return trace, meta['work'], report


def compare(paths, mode):
    rows = [collect(p, mode) for p in paths]
    assert all(w == rows[0][1] for _, w, _ in rows)
    common = min(len(r['wire']) for r, _, _ in rows)
    assert common > 112
    for trace, _, report in rows:
        assert trace['wire'][:common] == rows[0][0]['wire'][:common]
        # Align to completion of UDR read N, not to an identical CPU time.
        # The Nth byte has not been committed to the parser yet. If it is
        # lost, backlog=256 denotes demand, not actual buffer occupancy.
        t = trace['reads'][common-1]
        assert trace['x'][0] < t
        report['commonRead'] = dict(cycle=t, backlog=common-bisect_left(trace['freed'],t),
                                    x=bisect_left(trace['x'],t), e=bisect_left(trace['e'],t))
    return dict(advance=mode, commonCommentBytes=common-112,
                rows=[r for _, _, r in rows], releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--advance', choices=('on','off'), default='on')
    arg.add_argument('paths', type=Path, nargs='+')
    args = arg.parse_args()
    assert len(args.paths) >= 2
    print(json.dumps(compare(args.paths, args.advance), indent=2))
