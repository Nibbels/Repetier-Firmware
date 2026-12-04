"""Compare exact-image service endpoints on the same checked private G1 manifests."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import sys
from unittest.mock import patch

import ecmp_service
import manifest_service
import noadvance_service
import signed_envelope


def positive(source, archive, name, occ, supply):
    from advance_arrival import NominalChainEnvelope
    d=json.loads(name.read_bytes())
    observed=manifest_service.manifest(d)
    probe=json.loads(occ.read_bytes())
    assert len(observed)==len(probe)==d['sourceCount']
    upper=[]
    lead=0
    for (n,e,v,g),p in zip(observed,probe):
        rates=p['rates']
        assert (n,e,g)==(p['n'],p['e'],p['gain']) and len(rates)==25 and rates[p['original']]==v
        assert min(rates)>0 and max(rates)<=31250
        cap=max(rates)
        upper.append((n,e,1,-(-16_000_000//cap)))
        lead=max(lead,cap*g>>16)
    chain=NominalChainEnvelope(upper)
    gap=chain.minimum_span(2)
    own,lat,arm=supply(archive,d)
    h1,h2=[arm+manifest_service.deadlines(n,own,lat) for n in (1,2)]
    ratio=d['ecmpRatio']
    assert ratio in (0,419430) and gap>h2
    # An opposite unaligned singleton may carry in to a new batch.
    bound=3 if ratio else 2
    edges=[(kind,sgn) for t,kind,sgn in d['signedEvents']]
    assert all(sign==1 for kind,sign in edges if kind in ('base','ecmp'))
    observed_times=[t for t,kind,_ in d['signedEvents'] if kind=='base']
    assert len(observed_times)==chain.nominal
    assert all(b-a >= chain.prefix(i+1)-chain.prefix(i) for i,(a,b) in enumerate(zip(observed_times,observed_times[1:])))
    pressure=0
    for kind,delta in edges:
        if kind=='lead':
            pressure+=delta
            assert 0<=pressure<=lead
    assert pressure==0
    extras=(d['initialEcmpRemainder']+chain.nominal*ratio)//(1<<23)
    assert extras==sum(kind=='ecmp' for kind,_ in edges)==d['extraE']
    net=chain.nominal+extras
    assert net==d['physicalSignedE'] and d['finalPending']==0
    for key,hi in [('baseSignedLagRange',bound),('targetSignedLagRange',bound+lead)]:
        assert -lead<=d[key][0]<=d[key][1]<=hi
    return dict(sourceCommands=len(observed),checkedOccupancies=len(observed)*25,
                inputTraceSha256=manifest_service.digest(name.read_bytes()),
                primarySlots=sum(n for n,e,s,v in upper),nominalE=chain.nominal,
                preparedMeshRatioQ23=ratio,observedECMPExtras=extras,
                onePulseClocks=h1,twoPulseClocks=h2,baseGroupMinimumSeparation=gap,
                baseMinusPhysical=[-lead,bound],targetMinusPhysical=[-lead,bound+lead],
                guaranteedNetAtLastBaseAtLeast=net-bound,finalSettledNet=net,
                effectiveDrainBoundClocks=manifest_service.deadlines(max(lead,bound),own,lat),
                observedPhysicalForwardReverse=[d['physicalForward'],d['physicalReverse']],
                observedBaseLag=d['baseSignedLagRange'],observedPressureLag=d['targetSignedLagRange'],
                thermalPasses=d['thermalPasses'],compensationRecalculations=d['foregroundCompensationUpdates'],
                zCorrectionPulses=d['zCorrectionPulseCounts'])


def compare(source,archive,paths,crosscheck):
    sys.path.insert(0,str(source/'tools/task0032'))
    base=json.loads(paths['signed'].read_bytes())
    assert crosscheck['sha']==base['testedSha'] and crosscheck['elfSha256']==base['elfSha256']
    probes=json.loads(paths['signed_occupancies'].read_bytes())
    results={}
    for latency in (crosscheck['earlierHostedResponse'],
                    crosscheck['withoutPrivatePWMCounterPremise'],crosscheck['withPrivatePWMCounterPremise']):
        def source_supply(archive,trace):
            own,old,arm=manifest_service.supply(archive,trace)
            assert crosscheck['sha']==trace['testedSha'] and old==crosscheck['earlierHostedResponse']>=latency
            return own,latency,arm
        # Change only the one response parameter imported by the three
        # unmodified proof kernels. Each still verifies the original linked
        # archive, typed manifest, source identities, charging and controls.
        with ExitStack() as context:
            for module in (signed_envelope,ecmp_service,noadvance_service):
                context.enter_context(patch.object(module,'supply',source_supply))
            signed=signed_envelope.envelope(source,archive,base,probes)
            no_a=noadvance_service.check(source,archive,paths['noadvance'])
            def compact(row):
                keys=('conditionalBaseError','conditionalTargetError','coastSameSignPulseGuarantee',
                      'continuousSameSignSupplyOnGap','conditionalMinimumReversePulses','conditionalMinimumForwardPulsesThroughSettledDrain',
                      'baseMinusPhysical','targetMinusPhysical','netStepsThroughSettledDrain','terminalDebtMax',
                      'maximumDebtAtEffectiveFinalDrain','effectiveFinalDrainUpperClocks','minimumGrossReverseBySettledRetract',
                      'minimumGrossForwardThroughSettledDrain','reversePulsesRequiredByLastRetractBase','guaranteedReverseByLastRetractBase')
                return {k:row[k] for k in keys if k in row}
            results[latency]=dict(noMeshSigned=compact(signed),
                variableFadeSigned=compact(ecmp_service.analyze(source,archive,base,probes,False)),
                constantMaximumFadeSigned=compact(ecmp_service.analyze(source,archive,base,probes,True)),
                noAdvance=dict(exactForwardReverse=no_a['exactForwardReversePulses'],unsignedDebtCap=no_a['guaranteedMaximumUnsignedDebt'],
                               clocks1and2=no_a['conditionalUpperFromFirstStoreThroughServiceClocksForSinglesAndDoubles']),
                positiveMesh=[positive(source,archive,paths[k],paths[k+'_probes'],source_supply) for k in ('sixty','thirty_two')])
    return dict(sha=crosscheck['sha'],elfSha256=crosscheck['elfSha256'],releaseProof=False,byPendingToSelectionUpperClocks=results)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    names=('signed','signed_occupancies','noadvance','sixty','sixty_probes','thirty_two','thirty_two_probes')
    for name in ('source','archive','crosscheck',*names,'out'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    a.out.write_text(json.dumps(compare(a.source,a.archive,{k:getattr(a,k) for k in names},json.loads(a.crosscheck.read_bytes())),indent=2)+'\n')
