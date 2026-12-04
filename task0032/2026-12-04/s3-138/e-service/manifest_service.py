"""Join exact-image Timer0 supply to an ordered positive-base pressure manifest."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

sys.dont_write_bytecode = True
CLOCK = 16_000_000
BOARD = 'RF2000'
PERIOD = 36
SOURCE = {
    'Repetier/StepExecutor.cpp': 'ae20e61f8cc52d3e9b690728b344949816d7d340b69216e3c03c9ca3ef91e795',
    'Repetier/ExtrusionOutput.h': '4fbb352094b4b40d866ff4cfc0b0266c03d62dffac41245facd65c6f69f01d92',
    'Repetier/PhysicalEClock.h': 'f447f1b6dc4189d4bbe3efcf36b2c488cd79ae1694802bf4f8d7eab59b9e64f1',
    'Repetier/HAL.cpp': '3057a2443746ee6f1188610de7a38a87bfdbddf828b0de6ec0af56a0cdeb260d',
    'Repetier/PreparedQueuedProfile.h': '99f2f917c29922d2b922fd2d2fefff5199cbc868d3baaf3545b25b29dde98f0b',
    'tools/task0032/advance_service.py': '193811e20fdb4813a691895a321636f4e09c225ec14ef84503fad7f3c0aa7a2f',
    'tools/task0032/advance_arrival.py': 'a143f6412d984b3a5c973920e6219ee32c87acf7031cdd6baf9c59b05a1714fa',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(trace):
    assert trace['board'] == BOARD and trace['calibration'][3] == 280 and trace['advanceMs'] == 35
    assert trace['hotendTargetC'] == 130 and trace['thermalPasses'] and trace['grants']
    assert len(trace['creditReport']['hostReceivedAckCycles']) == trace['sourceCount']
    assert trace['creditReport']['inputFormat'] == 'binary-v2'
    rows = [r for r in trace['queue'] if 'flags' in r and not r['flags'] & 1]
    assert len(rows) == trace['sourceCount'] == len(trace['primaryByMove']) == len(trace['activeProfiles'])
    result = []
    for row, (count, first, last), (start, end, vmax, e) in zip(rows, trace['primaryByMove'], trace['activeProfiles']):
        n = max(row['x'], row['y'])
        assert n == count and first <= last and 1 <= n and 0 <= e == row['e'] <= n
        assert not e or (row['direction'] & 0x88) == 0x88, 'requires all forward base additions'
        assert not row['direction'] & 0x40, 'constant Z required'
        assert 1 <= vmax == row['maxRate'] <= 31250 and max(start, end) <= vmax
        assert 0 <= row['gain'] <= 32768
        result.append((n, e, vmax, row['gain']))
    assert sum(r[1] for r in result) == trace['nominalE'] and trace['finalPending'] == 0
    return result


def supply(archive, trace):
    with ZipFile(archive) as z:
        def report(name):
            return json.loads(z.read(name+'.json'))
        meta = report('summary')
        a = report('task0032/advance-service')
        interrupts = report('task0032/irq-cpu')
        elf = digest(z.read(BOARD+'/build/Repetier.ino.elf'))
        service = a['boards'][BOARD]
        assert trace['testedSha'] == a['testedMerge'] == interrupts['testedMerge'] == meta['sha']
        assert elf == trace['elfSha256'] == service['elfSha256'] == meta['targets'][BOARD]['elf_sha256']
        irq = interrupts['boards'][BOARD]['17']
        assert irq['unresolvedAdmissionMaskedCycles'] == 0
        pending = service['pendingAdmission']
        assert pending['conditional'] and not pending['releaseProof']
        own = service['ownInvocationUpperCycles']
        latency = pending['pendingToSelectionUpperCycles']
        arm = irq['acyclicAdmissionMaskedBodyCycles']
        assert arm > 0 and pending['charges']['currentTimer1BlackoutIncludingEntry'] == arm + 10
        # From the first completed base store, IRQs are already closed. The same
        # masked stretch contains the existing-enable check or successful arm.
        # Charging a full vector-entry-inclusive blackout also covers its prefix.
        arm += 10
        assert set(pending['nonTimer1InvocationUpperCycles']) == {'21','22','23','25','26','32'}
        assert own == pending['nonTimer1InvocationUpperCycles']['21']
        assert sum(pending['charges'].values()) == latency
        assert service['flagToRearmOrDisarmUpperCycles'] < service['flagToNextUnchangedEqualityCycles']
        return own, latency, arm


def deadlines(count, own, pending):
    from advance_service import response_limited_lower_bound
    def pulses(window):
        return response_limited_lower_bound(window, PERIOD, own, pending, 1)['completePulseLower']
    lo, hi = 0, 1
    while pulses(hi) < count:
        lo, hi = hi, 2*hi
    while hi-lo > 1:
        mid = (lo+hi)//2
        if pulses(mid) < count:
            lo = mid
        else:
            hi = mid
    assert pulses(hi) >= count and pulses(hi-1) < count
    return hi


def summarize(source, archive, trace_paths, occupancy_paths):
    from advance_arrival import NominalChainEnvelope
    # Reuse the current task's source-reviewed ordered-manifest assumptions.
    pins = runpy.run_path(str(source/'tests/task0032-refill-arrival.py'))['PINS']
    for name, expected in {**pins, **SOURCE}.items():
        assert digest((source/name).read_bytes()) == expected, 'review changed '+name
    result = []
    if occupancy_paths:
        assert len(occupancy_paths) == len(trace_paths)
        assert '#define MOVE_CACHE_LOW 10' in (source/'Repetier/RF2000.h').read_text()
    for i,path in enumerate(trace_paths):
        raw = path.read_bytes()
        trace = json.loads(raw)
        rows = manifest(trace)
        original_digest = digest(json.dumps(rows,separators=(',',':')).encode())
        count_changed = 0
        occupancy_digest = None
        if occupancy_paths:
            probe_bytes = occupancy_paths[i].read_bytes()
            occupancy_digest = digest(probe_bytes)
            probes = json.loads(probe_bytes)
            assert len(probes) == len(rows)
            upper = []
            for (n,e,v,g),p in zip(rows,probes):
                assert (p['n'],p['e'],p['gain']) == (n,e,g)
                rates = p['rates']
                assert len(rates)==25 and rates[p['original']] == v
                assert all(1 <= rate <= 31250 for rate in rates)
                count_changed += max(rates) > v
                upper.append((n,e,max(rates),g))
            rows = upper
        own, pending, arm = supply(archive, trace)
        chain = NominalChainEnvelope([(n, e, 1, -(-CLOCK//vmax)) for n,e,vmax,gain in rows])
        gap = chain.minimum_span(2)
        lead = max(vmax * gain >> 16 for n,e,vmax,gain in rows)
        h1, h2 = [arm+deadlines(k,own,pending) for k in (1,2)]
        assert gap > h1, 'one pending base service cannot be guaranteed before next base publication'
        # B-X can be negative. X never exceeds the largest prior B+L.
        # The largest prior B is the current B throughout a positive chain.
        base_range = [-lead, 2]
        target_range = [-lead, 2+lead]
        for observed, allowed in [(trace['targetSignedLagRange'],target_range),(trace['baseSignedLagRange'],base_range)]:
            assert allowed[0] <= observed[0] <= observed[1] <= allowed[1]
        assert gap > h2, 'two-pulse ECMP batch does not fit this sufficient admission bound'
        # For every forward group the Q23 accumulator normalizes once, even if
        # ratios vary. A legal initial remainder below one adds at most ceil(sum).
        maximum_extras = -(-(chain.nominal*419430)//(1<<23))
        ecmp_family = dict(maximumNonnegativeRatioQ23UnderRegularFade=419430,
            maximumExtrasWithArbitraryInitialRemainder=maximum_extras,
            lowerSeparationAfterTwoServiceClocks=gap-h2, baseMinusPhysicalSteps=[-lead,3],
            targetMinusPhysicalSteps=[-lead,3+lead],
            endNetWithEffectiveDrain=[chain.nominal,chain.nominal+maximum_extras],
            actualMeshReplayed=False)
        result.append(dict(sourceCommands=len(rows), firstSourceLine=trace['firstSourceLine'],
            sha=trace['testedSha'], elfSha256=trace['elfSha256'], privateTraceSha256=digest(raw),
            observedManifestSha256=original_digest,
            admittedManifestSha256=digest(json.dumps(rows,separators=(',',':')).encode()),
            occupancyVariantsPerCommand=25 if occupancy_paths else 1, raisedCeilings=count_changed,
            privateOccupancySidecarSha256=occupancy_digest,
            nominalSteps=chain.nominal, primarySlots=sum(r[0] for r in rows),
            lowerSeparationClocks=gap, maximumAdmittedLeadSteps=lead, periodTicks=PERIOD,
            ownCycles=own, pendingToSelectionCycles=pending, maskedStoreToArmCycles=arm,
            firstEligiblePulseFromBaseClocks=h1, eligibleSecondMilestoneFromBaseClocks=h2,
            firstPulseSlackClocks=gap-h1, baseMinusPhysicalSteps=base_range,
            targetMinusPhysicalSteps=target_range, guaranteedNetAtLastBaseAtLeast=chain.nominal-2,
            effectiveFinalDrainClocks=deadlines(max(2,lead),own,pending),
            finalNetAfterSettledDrain=chain.nominal, regularFadeManifestFamily=ecmp_family, actualSignedSteps=[trace['physicalForward'],trace['physicalReverse']],
            actualTargetErrorSteps=trace['targetSignedLagRange'], actualBaseErrorSteps=trace['baseSignedLagRange']))
    return dict(schema=1, releaseProof=False, privateWireAndCoordinatesPublished=False,
                clockHz=CLOCK, physicalStepsPerMM=280, qualifiedUnderDeclaredPremises=result)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('canonical_zip',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('traces',nargs='+',type=Path)
    p.add_argument('--occupancies',type=Path,nargs='+')
    args=p.parse_args()
    sys.path.insert(0,str(args.root/'tools/task0032'))
    args.output.write_text(json.dumps(summarize(args.root,args.canonical_zip,args.traces,args.occupancies),indent=2)+'\n')
