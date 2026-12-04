"""Check a private RF2000 trace and emit public aggregate measurements only."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('fixture_driver', type=Path)
p.add_argument('source', type=Path)
p.add_argument('trace', type=Path)
p.add_argument('summary', type=Path)
args = p.parse_args()
j = json.loads(args.trace.read_text())
assert j['board'] == 'RF2000' and j['hotendTargetC'] == 130 and not j['releaseProof']
first = j['firstSourceLine']
n = j['sourceCount']
advance = j['advanceMs']
credit = j['creditReport']
mode = credit['inputFormat']
assert (n, first, j['initialRemainder']) in [(60,102255,0.03870713710784912),(32,30946,-0.22853979468345642)]
assert advance in (0,35) and j['calibration'][3] == 280
driver = runpy.run_path(str(args.fixture_driver))
f32 = driver['f32']
modal, positions, frames = driver['load_slice'](args.source, first, n, mode)
assert bytes.fromhex(j['wire']) == b''.join(frames)
pubs = [q for q in j['queue'] if 'gain' in q and not q['flags'] & 1]
assert len(pubs) == len(positions) == len(j['activeProfiles']) == n
assert len(credit['hostReceivedAckCycles']) == n and j['rxRead'] == sum(map(len,frames))
assert j['finalPending'] == 0 and j['nominalE'] == j['physicalSignedE'] == j['physicalForward']-j['physicalReverse'] == {60:57,32:8}[n]
assert j['effectiveJerkXY_Z_E'] == [17.700000762939453,0.3952847421169281,12.0]
assert j['queue'][-1]['after'] == 0 and all(q['after'] > 0 for q in j['queue'][:-1])
prev = modal['E']
classes = []
empty = 0
remainder = j['initialRemainder']
gains = []
for command, pub in zip(positions, pubs):
    d = f32(f32(command['E'] - prev) * 280)
    assert d >= 0
    integer = int(d + .5)
    remainder = f32(f32(d-integer)+remainder)
    if remainder >= .5:
        integer += 1
        remainder = f32(remainder - 1)
    elif remainder < -.5:
        integer -= 1
        remainder = f32(remainder + 1)
    assert pub['e'] == integer
    primary = max(pub['x'],pub['y'],pub['e'])
    gain = int(f32(f32(d/primary)*f32(advance*f32(65.536))))
    assert pub['gain'] == gain,(command['sourceLine'],pub['gain'],gain)
    gains.append(gain)
    classes.append(int(d > 0))
    empty += int(d>0 and not integer)
    prev = command['E']
profiles = j['activeProfiles']
mixed_integer = 0
stops = 0
for i,(previous, successor) in enumerate(zip(profiles,profiles[1:])):
    stop = previous[1] == 0
    assert stop == (successor[0] == 0)
    assert stop == bool(advance and classes[i] != classes[i+1]),(i,previous,successor)
    mixed_integer += (previous[3] == 0) != (successor[3] == 0)
    stops += stop
assert mixed_integer == {60:37,32:16}[n]
assert classes.count(0) == {60:0,32:1}[n]
if n == 60: assert empty == 19
base_forward = lead_forward = lead_reverse = physical_forward = physical_reverse = 0
debt = low = high = 0
outstanding_since = None
longest_outstanding = 0
for at, kind, change in j['signedEvents']:
    assert change and kind in ('base','lead','pulse')
    if kind == 'base':
        assert change == 1
        base_forward += 1
    elif kind == 'lead':
        lead_forward += max(0,change)
        lead_reverse += max(0,-change)
    else:
        assert abs(change) == 1
        physical_forward += max(0,change)
        physical_reverse += max(0,-change)
        change = -change
    debt += change
    low,high = min(low,debt),max(high,debt)
    if debt and outstanding_since is None:
        outstanding_since = at
    elif debt == 0 and outstanding_since is not None:
        longest_outstanding = max(longest_outstanding,at-outstanding_since)
        outstanding_since = None
assert not debt and outstanding_since is None
assert base_forward == j['nominalE'] and lead_forward == lead_reverse
assert (physical_forward,physical_reverse) == (j['physicalForward'],j['physicalReverse'])
assert [low,high] == j['targetSignedLagRange']
cycles = j['firstAndLastPrimary'][1]-j['firstAndLastPrimary'][0]
summary = dict(tested=j['testedSha'],elfSha256=j['elfSha256'],board=j['board'],first=first,commands=n,protocol=mode,advanceMs=advance,entryStepRemainder=j['initialRemainder'],
    spatialCommandsWithRequestedDeposition=sum(classes),positiveRequestsWithZeroBaseE=empty,
    zeroBaseEWithPositiveGain=sum(q['e']==0 and g>0 for q,g in zip(pubs,gains)),mixedIntegerEJunctions=mixed_integer,
    stoppedJunctions=stops,genuineDepositionTransitions=sum(x!=y for x,y in zip(classes,classes[1:])),
    gainQ16Range=[min(gains),max(gains)],primaryCycles=cycles,primarySeconds=cycles/16000000,
    requestedForwardBase=base_forward,positiveLeadChange=lead_forward,negativeLeadChange=lead_reverse,
    physicalForward=physical_forward,physicalReverse=physical_reverse,netE=base_forward,finalPending=0,
    cancelledPairs=base_forward+lead_forward-physical_forward,longestNonzeroTargetLagCycles=longest_outstanding,
    baseLagSteps=j['baseSignedLagRange'],firmwarePendingSteps=j['pendingRange'],targetLagSteps=j['targetSignedLagRange'],targetLagMM=[v/280 for v in j['targetSignedLagRange']],
    physicalXEdges=j['xEdges'],physicalYEdges=j['yEdges'],receivedBytes=j['rxRead'],acks=n,rxBps=credit['rxBytesPerSecond'],
    throughLastAckBps=credit['acknowledgedRxBytesPerSecond'],thermalPasses=j['thermalPasses'],maxOverflowAckCycles=j['ovfAckMax'],
    txTie=j.get('txStoreTie'),wireSha256=hashlib.sha256(b''.join(frames)).hexdigest(),traceSha256=hashlib.sha256(args.trace.read_bytes()).hexdigest(),
    releaseProof=False)
args.summary.write_text(json.dumps(summary,indent=2)+'\n')
