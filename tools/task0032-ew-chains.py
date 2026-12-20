"""Compare #2943 to the #2952 E-wait change across four linked AVR targets.

Run with two unmodified evidence ZIPs (reference, candidate). Set both
TARGET_SHA and ZIP_SHA for an integration run with the identical four ELFs.
The serial E service model and the nested cases are separate diagnostics.
"""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import runpy
import sys

READER = Path(__file__).with_name('task0032-planner-chains.py')
if sha256(READER.read_bytes()).hexdigest() != 'dc17bd72a87d3fd240298f42956a82ec8f1aa6bddaf8695c2fbeaa567d015f49':
    raise SystemExit('Unexpected projection reader')
planner = runpy.run_path(str(READER))
read = planner['read']
fingerprint = planner['fingerprint']
Z, SERIAL, NESTED, CMP = planner['GROUPS']
REFERENCE = ('32aaa27be99367a2d2836580fc2b2e042d80c9e8',
             'e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870')
CANDIDATE = ('67dfd05ec956c7ec7939debe17346897646fde0e',
             '7ed778c405b22d910d14942b8dd51c26f961fa066162a5cfdee9d37c0e33de52')
CANDIDATE_ELF = (
    'e07ddcf805389d5be1ab777eb7aea30ab5eb91dd6946674b542ac2556d62513d',
    'a21af3b85ae9041d15991d1f692f8ba1fb344fee3474ce30ebf590782346739f',
    '307fb4dddddd747b9255afe6da20fd202e53be3b5aa36f7a0d34c21b96008806',
    'b0d264367b8022de6dd4062f49a91d51010dfeab787e6ae01941549e2db35a2c',
)
EDGE = 'observedPrimaryEdgeTiming'
EXTRA = {Z: ('stack', 'max_raw_I_clear'),
         SERIAL: ('retirementWaits', 'joins', 'overlapXYZSlots', 'elapsedCycles', 'timer1Invocations',
                  'maximumObservedCompareResponseCycles', 'minimumCompareAnchorSlack', EDGE)}

# Signed #2952 minus #2943 deltas by board and zero-based serial case.
# The E suffix recheck changes 1000 -> 1280 ticks. Even with no extra poll,
# the interrupt gate and TCNT1 snapshot can shift the next compare phase.
FIELDS = ('nominalDebtRetries', 'retirementWaits', 'timer1Invocations', 'elapsedCycles',
          'maximumObservedCompareResponseCycles', 'minimumCompareAnchorSlack')
# Last column = actual elapsed cycles from the first to the last primary rise.
DELTAS = {
    ('RF1000', 0):     ( 0,  -2,  -2,  -256,  17,   0,  -239),
    ('RF1000', 1):     ( 0,  -2,  -2,  -320,  36,   0,  -320),
    ('RF1000', 2):     ( 0, -16, -16, -1207, -55,   0,  -640),
    ('RF1000', 3):     ( 0,   0,   0,     0,   3,   0,     3),
    ('RF1000', 7):     ( 0,  -2,  -2,  -256, -27,   0,  -256),
    ('RF1000', 13):    ( 0,   0,   0,     0,   3,   0,     3),
    ('RF2000', 0):     ( 0,  -2,  -2,  -256, -35,   0,  -227),
    ('RF2000', 1):     ( 0,  -2,  -2,  -256,   0,   0,  -196),
    ('RF2000', 2):     (-1, -15, -16,  -951, -43,   0,  -384),
    ('RF2000', 3):     ( 0,   0,   0,     0,   3,   0,     3),
    ('RF2000', 7):     ( 0,  -2,  -2,  -256,   6,   0,  -256),
    ('RF2000', 13):    ( 0,   0,   0,     0,   3,   0,     3),
    ('RF2000v2', 0):   ( 0,   0,   0,  1024, -15,   0,   817),
    ('RF2000v2', 1):   ( 0,   0,   0,   896, -25,   0,   768),
    ('RF2000v2', 2):   (-1, -16, -18, -1921,   0,   0, -1024),
    ('RF2000v2', 3):   ( 0,   0,   0,     0,   3,   0,     3),
    ('RF2000v2', 7):   ( 0,   0,   0,  1024,   9,   0,   832),
    ('RF2000v2', 10):  ( 0,   0,   0,    64,   0,   0,    64),
    ('RF2000v2', 13):  ( 0,   0,   0,     0,   3,   0,     3),
    ('RF2000-X44', 0): ( 0,  -2,  -2,  -256,  20,   0,  -236),
    ('RF2000-X44', 1): ( 0,  -2,  -2,  -320,  39,   0,  -320),
    ('RF2000-X44', 2): (-1, -16, -17, -1719, -55,   0, -1152),
    ('RF2000-X44', 3): ( 0,   0,   0,     0,   3, -18,   -15),
    ('RF2000-X44', 7): ( 0,  -2,  -2,  -256, -11,   0,  -256),
    ('RF2000-X44', 13): ( 0,   0,   0,     0,   3,   0,     3),
}


def compare(a, b):
    assert a.keys() == b.keys() and len(a) == 400
    assert fingerprint(sorted(a.items())) == '8d7322d5b9a8faa228fb27489b1f62618d64e3d6b8c2f259f15ae7c973520272'
    edges = []
    observed = {}
    for key in sorted(a):
        board, group, index = key
        before, after = dict(a[key]), dict(b[key])
        assert before.keys() == after.keys(), key
        if group == SERIAL:
            edges.append((key, after[EDGE]))
            target = after[EDGE]['allEdgeGaps']
            assert after[EDGE]['releaseProof'] is False
            assert target['gaps'] == after['completedSlots'] - 1
            assert target['minimumGapExcessCycles'] > 0
            slack = after['minimumCompareAnchorSlack']
            assert slack is None or slack > 0
        if group == SERIAL and (board, index) in DELTAS:
            assert before['advance'] is False
            assert all(type(after[f]) is int for f in FIELDS)
            delta = tuple(after.pop(f) - before.pop(f) for f in FIELDS)
            assert max(delta[:3]) <= 0
            old, new = (row.pop(EDGE)['allEdgeGaps'] for row in (before, after))
            assert old['requestedCycles'] == new['requestedCycles']
            observed[board, index] = delta + (new['actualCycles'] - old['actualCycles'],)
            assert observed[board, index] == DELTAS[board, index], (key, observed[board, index])
        assert fingerprint(before) == fingerprint(after), key
    assert observed == DELTAS
    # Bind all reported edge statistics, including gap extrema and plateau metrics.
    assert fingerprint(edges) == '1d19e50167f9ffa97c8a964e229ddf24577b1eeed85630976b8e7949942fcfdc'
    for i, field in enumerate((*FIELDS, 'primaryEdgeSpan')):
        diffs = [values[i] for values in observed.values() if values[i]]
        print(field, len(diffs), 'changed, range', min(diffs), max(diffs), 'sum', sum(diffs))


def controls(a, b):
    # Mutate the just-read rows, including a reviewed timing field. No fixture
    # or alternative projection may substitute for either archive above.
    board = 'RF2000'
    changes = ((Z, 0, 'z_net'), (SERIAL, 2, 'retirementWaits'),
               (SERIAL, 0, EDGE), (SERIAL, 2, 'nominalDebtRetries'),
               (SERIAL, 2, 'maximumPending'), (SERIAL, 15, 'heldSingleton'),
               (NESTED, 3, 'finalPending'), (CMP, 0, 'minimumObservedDirectionSetupCycles'))
    for group, i, field in changes:
        key = board, group, i
        row = deepcopy(b[key])
        if field == EDGE:
            row[EDGE]['allEdgeGaps']['maximumGapExcessCycles'] += 1
        else:
            row[field] += 1
        try:
            compare(a, {**b, key: row})
        except AssertionError:
            continue
        raise AssertionError(('accepted mutation', key, field))
    print('Rejected', len(changes), 'one-field changes')


def main(old, new):
    if not __debug__:
        raise SystemExit('Enable assertions')
    if ('TARGET_SHA' in os.environ) != ('ZIP_SHA' in os.environ):
        raise SystemExit('Specify both TARGET_SHA and ZIP_SHA')
    sha = os.environ.get('TARGET_SHA', CANDIDATE[0])
    digest = os.environ.get('ZIP_SHA', CANDIDATE[1])
    if sha == CANDIDATE[0]:
        assert digest == CANDIDATE[1], 'Unexpected #2952 ZIP'
    before = read(old, *REFERENCE, planner['EXPECTED_ELF'][1], EXTRA)
    after = read(new, sha, digest, CANDIDATE_ELF, EXTRA)
    compare(before, after)
    controls(before, after)
    print('PASS 264 Z and 136 E projections. 12 held reverse singletons remain. No release proof.')


if __name__ == '__main__':
    main(*sys.argv[1:])
