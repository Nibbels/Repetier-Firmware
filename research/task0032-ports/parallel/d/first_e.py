"""X44 #3000 / #1436. Direct queue admission after a normal stationary exit.

Run with both original ZIPs, in that order. See first_e.md for the linked
timing lemmas and the state required at TX. No motion trace is assumed.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

PINS = ('a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a',
        '3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc')
BOARD = 'RF2000-X44'
# joint/wait_live, zqueue_entry, pwmprice and wait_reverse, da1be986.
DIRECT = (169, 171, 173, 175, 178, 180, 182)
LIMIT = (230, 232, 234, 236, 239, 241, 243)
PWM = (728, 837, 797, 797)
EMPTY, OVF, RX, READ = 145, 85, 82, 33


def bind(paths):
    for path, pin in zip(paths, PINS, strict=True):
        if sha256(Path(path).read_bytes()).hexdigest() != pin:
            raise ValueError(f'Unexpected X44 input: {path}')


def stationary(z):
    """Guard the zero-lead and restart argument at the exact sketch."""
    def source(name):
        return z.read(f'{BOARD}/build/sketch/{name}').decode()
    step = source('StepExecutor.cpp')
    start = step.split('uint32_t StepExecutor::startQueuedEnergy(')[1].split('\n}')[0]
    assert 'return initializeQueuedEnergy(move,0);' in start
    init = step.split('uint32_t StepExecutor::initializeQueuedEnergy(')[1].split('\n}')[0]
    assert init.index('updateAdvanceSteps(move,entry);') < init.index('armQueuedEnergy(move)')
    activate = step.split('long StepExecutor::performQueueMove()')[1].split('return startQueuedEnergy')[0]
    assert activate.index('if (move == nullptr)') < activate.index('initializeQueuedPath(*move);')
    assert all(x not in activate for x in ('performMove<', 'addSteps(', 'trackLead('))
    output = source('ExtrusionOutput.h')
    assert 'if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;' in output
    assert 'if (difference) {' in output and 'else if (leadSteps_) {' in output
    assert 'onIdleTick();' in source('HAL.cpp')


def geometry():
    """Flag times after TX selection with no old B/O (solo_tx_grid)."""
    for wrap in range(1, 16385):
        b = 1 + (wrap+63) % 4096
        row = ((b-wrap-64)//4096) % 4
        if b <= 1920 and wrap <= 1920:
            assert row == 0 and b == wrap+64
        yield wrap, b, row


def window(openings, a, tx=84):
    """Bound each k-th read and return while RX is continuously pending."""
    if openings not in (DIRECT, LIMIT) or a not in (0, EMPTY, 168, 183, 186, 231):
        raise ValueError('Unsupported entry or COMPA service')
    if tx not in (61, 74, 78, 84):
        raise ValueError('Unsupported TX')
    # One A, at most one B and one O by 1920. Charge every potential
    # competitor even before RX1. The inequalities close the horizon.
    def select(k, cost, count):
        return tx + a + cost + openings[k-1+count+int(a > 0)] + (k-1)*RX

    starts = [max(select(k, PWM[0]+OVF, 2), select(k, max(PWM), 1))
              for k in (1, 2, 3)]
    reads = [t+READ for t in starts]
    assert starts[-1]+RX < 1920 < min(2470, 4096, 16384)
    assert reads[1] < 1920
    return dict(first=reads[0], strictFrom=max(1, reads[0]+1-1280),
                reads=reads, last=starts[-1]+RX)


def run(paths):
    if not __debug__:
        raise ValueError('Enable assertions')
    bind(paths)
    with ZipFile(paths[0]) as z:
        stationary(z)
    assert sum(1 for _ in geometry()) == 16384
    rows = {route: {str(a): window(op, a) for a in (0, EMPTY, 231)}
            for route, op in (('direct', DIRECT), ('limit', LIMIT))}
    assert rows['direct']['145']['first'] == 1272
    assert rows['direct']['145']['last'] == 1490
    assert rows['limit']['0']['first'] == 1186
    assert rows['direct']['231']['strictFrom'] > 1
    return dict(images=[3000, 1436], phases=16384, rows=rows, conditional=True,
                firstGapOnly=True, runHistory=False, releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(run(sys.argv[1:]), sort_keys=True))
