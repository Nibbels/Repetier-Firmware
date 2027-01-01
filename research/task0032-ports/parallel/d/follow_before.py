"""X44 #3002/#1438. One more RX backlog after a shifted retirement or pulse."""
import json
from parallel.d.before_current import FRAME, bounds


def window(early_b, immediate):
    # The first modified RX precedes the original A. The replacement A
    # follows that RX. Keep x in the bound so its phase cancels at byte 2.
    prior = bounds(71,36,25,235,207,66,82,33)
    tx = 84
    first_tx = prior['firstCompletion'] + FRAME - tx
    assert first_tx > prior['requireABy']
    count = 2 if immediate else 3
    assert (not immediate or not early_b) and 0 <= early_b <= 333
    competitors = 1 + bool(early_b)  # overflow and, optionally, B
    assert competitors + count <= (3 if immediate else 5)
    own = 36 + 28 + 249
    base = tx + own + 392 + 85 + early_b + 2*competitors
    if immediate:
        base += 204
    picks = [base+i*(82+2) for i in range(count)]
    reads = [p+33 for p in picks]
    end = picks[-1]+82
    assert all(t <= (i+2)*FRAME for i,t in enumerate(reads))
    assert end < count*FRAME and end < 4096
    # TX one clock before the second completion in the worst
    # phase. Require the next A strictly later than the final selection.
    slack = 66 + 2544 - FRAME - picks[-1]
    assert slack >= 0
    return dict(firstTX=first_tx, reads=reads, lastSelection=picks[-1],
                lastReturn=end, extraWireGap=slack)


def check():
    if not __debug__:
        raise ValueError('Enable assertions')
    return dict(lateTimer=window(333,False), freshTimer=window(0,True),
                conditional=True, replayed=False, releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(),sort_keys=True))
