"""One early COMPB before RX after a quiet eC26. CPU cycles at 16 MHz."""
import json


def window(tail, grant, pwm, resume=2):
    """The resume instruction following RETI is charged separately."""
    if any(type(x) is not int or x <= 0 for x in (tail, grant, pwm, resume)):
        raise ValueError('positive instruction costs required')
    # No extra contender between the last open CLI and RX selection.
    read = tail + grant + pwm + resume + 33
    return dict(read=read, strictFrom=max(1, read-1279),
                lossThrough=max(0, read-1313), tie=read-1312,
                modelSafeFrom=max(1, read-1311))


def fourth(read, x, gap, peripheral_first):
    """x is measured from the last open CLI. Gap delays frame 4 only."""
    if x < 1 or gap < 0 or read <= x or type(peripheral_first) is not bool:
        raise ValueError('outside the prepared reception window')
    start = x + 3*640 - 608 + gap
    return start < read or (start == read and peripheral_first)


def check():
    if not __debug__:
        raise ValueError('enable assertions')
    broad = [window(595,392,b) for b in (258,264,333)]
    assert [r['strictFrom'] for r in broad] == [1,7,76]
    assert [r['modelSafeFrom'] for r in broad] == [1,1,44]
    hot = [window(592,g,333) for g in (379,381)]
    assert [r['read'] for r in hot] == [1339,1341]
    return dict(upper=broad, prepared=hot, runHistory=False, releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(), sort_keys=True))
