#!/usr/bin/env python3
"""Declared heterogeneous oracle/domain controls; no AVR or synthetic timing proof."""
from bisect import bisect_right
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools/task0032'))
from advance_arrival import fixed_profile_slots,profile_slot_ledger
from g1_heterogeneous import (ACCELERATION,BOARDS,CASE,CASE_NAME,PREFIX_RATES,
    declared_oracle,make_manifest,verify_declared_chain,verify_physical_cadence)
from g1_manifest import expected_feed_sequence
from g1_period_scope import LEGACY_SINGLE_READ_SCHEMA
from g1_queue_witness import LOOKAHEAD_SCHEMA
import printline_layout as pl

# Fixed before this implementation: the exact-Fraction design and complete
# independently calculated integer ledgers, not observations from firmware.
FRAMES = (
    '8d11000001000100bb141d4100009644a9bf',
    '8d1100000200010064852a41000025446096',
    '8d11000003000100b766454100006144ec7e',
)
NUMERIC = (
    (3047,5250,0x41a00000,0x3ed70a95,0x3e34a2c7,0x48a41043,0x419ff7ef,0x3d4cd721),
    (1676,9545,0x41300000,0x3f570a95,0x3f34a2c7,0x4995260f,0x412ffb29,0x3dba33aa),
    (2285,7000,0x41700000,0x3fd70a95,0x4034a2c7,0x49dac05a,0x416fed2e,0x3d88933e),
)
LEDGERS = {
    (True,True): (71,3564981,(
        '8182867480dc4fcd0094af8785b951e51f0d11e8748112c92c06e3b34ebfc2b0',
        'b6920774de1d3597abb5e0146a17d83cb6f224932072b0a9845c81f8ff54f4f6',
        '8c8214521a8ab3a5360ee514f81e041489ebd18a5d8d48a76d0ac5c6d4d7831f')),
    (False,True): (77,3708795,(
        '5b3db253e2a1d512407f0718aac3f5768058f0714be3f7ad2834d5f15f78cf30',
        'b49c486723cebf69b8f713e539a7157e952e9e365d27a755b4339205636c7fcd',
        '8c8214521a8ab3a5360ee514f81e041489ebd18a5d8d48a76d0ac5c6d4d7831f')),
    (True,False): (77,3698034,(
        '8182867480dc4fcd0094af8785b951e51f0d11e8748112c92c06e3b34ebfc2b0',
        '70e9dcb15c6eabac60074d86b0494a3f42d0f4bb30083d76ad2ca8a7415b5622',
        'a285e740a03284104b7cd2c897e8d5185c6dd823861b43b7d153509e5ffbb0e0')),
    (False,False): (83,3841848,(
        '5b3db253e2a1d512407f0718aac3f5768058f0714be3f7ad2834d5f15f78cf30',
        '2b5627e4bd1ef2c9a79359826c736128105101123ece079094c5c60dea862741',
        'a285e740a03284104b7cd2c897e8d5185c6dd823861b43b7d153509e5ffbb0e0')),
}


def rejected(call,reason=None):
    try:
        call()
    except (AssertionError,ValueError) as error:
        if reason is not None:
            assert reason in str(error),(reason,str(error))
    else:
        raise AssertionError('negative control was accepted')


def fixture(oracle,allowed=(True,True)):
    """Synthetic ledger fixture only, with declared positive/guarded joins.

    Timings isolate the offline domain checker; they are not an executed AVR
    schedule. Mathematical goldens above independently constrain the oracle.
    """
    contract = oracle['contracts'][allowed]
    order = [-3,-2,-1,1,2,3]
    planner = {k:[] for k in ('generations','publications','activations','retirements',
        'pointerSelections','oldTailTransactions','logicalCommits','completedCalls',
        'physicalXYZEdges','countEvents')}
    planner['lookaheadSchema'] = LOOKAHEAD_SCHEMA
    row = dict(case=CASE_NAME,board=oracle['board'],inputs=deepcopy(CASE),
        initialPlanner=dict(deepcopy(oracle['initial']),mmPerStep=oracle['mm'],
            printAccelerationSteps=[ACCELERATION,ACCELERATION,128000,1680000],
            travelAccelerationSteps=[ACCELERATION,ACCELERATION,128000,1680000],
            maxFeedrate=[150.,150.,9.,60.],effectiveJerks=[13.,.3],
            initialExecutedXYZ=[1000]*3,declaredHomedXYZ=[True]*3,preparedPrefixRates=deepcopy(PREFIX_RATES)),
        inputBytes=54,inputFrameSha256=oracle['wireSha256'],actualPlanner=planner,
        preparedPrefixPeriodsExact=True,observedXPrimaryCadence=None,
        newGenerationExactPeriodProof=False,releaseProof=False,irqSpans=[],armedPrimaryPeriods=[],
        extrusion=dict(nominalSteps=0,signedPhysicalSteps=0,maximumObservedPending=0,
            finalPending=0,finalLead=0,pulses=[],publications=[],alignments=[]))
    specs = {s['line']:s for s in oracle['expected']}
    def modal(feed):
        return {'Printer::gcodeModes':'0000','Printer::feedrate':feed,'Printer::feedrateMultiply':'6400'}
    row['actualCommands'] = dict(initialModalState=modal('00002041'),modalState=modal('00007041'),
        manifest=[dict(line=e.line,fields=dict(e.fields),frameHex=e.frame.hex()) for e in oracle['manifest'].entries],
        declaredFeedTransitions=[dict(line=g,feedrateBeforeHex=specs[g]['feedrateBeforeHex'],
            feedrateAfterHex=specs[g]['feedrateAfterHex']) for g in (1,2,3)],
        executions=[dict(decoded=dict(line=g),modal=modal(specs[g]['feedrateBeforeHex']),
            modalAfter=modal(specs[g]['feedrateAfterHex']),callerRestored=True,expectedMotionPublication=True) for g in (1,2,3)])
    t = 1000
    def add_irq(start):
        if not row['irqSpans'] or row['irqSpans'][-1]['start'] != start:
            row['irqSpans'].append(dict(start=start,end=start+100,vector=17,nested=False))
    for g in order:
        prefix = g < 0
        n = 144 if prefix else contract['profiles'][g]['primarySteps']
        nominal = (dict(startRate=0 if g == -3 else 1000,endRate=0 if g == -1 else 1000,
                        maximumRate=5000,acceleration=ACCELERATION) if prefix else contract['profiles'][g]['profile'])
        slot = order.index(g)
        snapshot = dict(slot=slot,address=hex(0x600+slot*pl.SLOT_SIZE),
            joinFlags=7 if prefix else 5,flags=2 if prefix else 0,primaryAxis=0,
            direction=0x11,delta=[n,0,0,0],deltaSigned=[n,0,0,0],remaining=n,
            maximumRate=nominal['maximumRate'],acceleration=nominal['acceleration'],
            startRate=nominal['startRate'],endRate=nominal['endRate'] if prefix else 0,
            leadGain=0,task=0,immutableHex='00'*55 if prefix else
                '0011'+oracle['profiles'][g-1]['immutableGeometryHex']+'000000')
        latest = dict(snapshot,endRate=nominal['endRate'],joinFlags=7 if prefix or nominal['endRate'] else 5)
        add_irq(t)
        state = dict(generation=g,slot=slot,publication=deepcopy(snapshot),latest=deepcopy(latest),
            publicationCycle=0,activationCycle=t+80,retirementCycle=None,consumed=n,
            nominal=[n,0,0,0],physicalXYZ=[n,0,0],expected={} if prefix else deepcopy(specs[g]))
        planner['generations'].append(state)
        planner['activations'].append(dict(generation=g,cycle=t+80,**latest))
        planner['pointerSelections'].append(dict(generation=g,cycle=t+70,slot=slot))
        periods = oracle['prefixPeriods'][slot*144:(slot+1)*144] if prefix else [s['period'] for s in contract['slots'][g]]
        row['armedPrimaryPeriods'].extend(dict(generation=g,period=p) for p in periods)
        for p in periods:
            t += 2000 if prefix else p+100
            add_irq(t)
            planner['physicalXYZEdges'].extend(dict(generation=g,cycle=t+offset,axis='X',value=v,sign=1)
                                               for offset,v in ((10,1),(45,0)))
        state['retirementCycle'] = t+60
        planner['retirements'].append(dict(generation=g,cycle=t+60,slot=slot,countAfter=0))
        if g == -1 or (g > 0 and (g,g+1) not in contract['joins']):
            t += 500
    states = {s['generation']:s for s in planner['generations']}
    # Choose the already declared count outcome, not a rate from a report.
    # Helper samples belong to foreground. Offset from the retirement's
    # within-vector store so the synthetic read does not land in a later
    # prefix IRQ (the original +20000 contradicted this own fixture).
    late = states[-2]['retirementCycle']+20500
    publications = [100000,200000,300000] if allowed[0] else [late,late+10000,late+20000]
    if not allowed[1]:
        publications[2] = states[-1]['retirementCycle']+240
    for g,pub in zip((1,2,3),publications):
        states[g]['publicationCycle'] = pub
    changes = sorted([(states[g]['publicationCycle'],'publish',g) for g in (1,2,3)]+
                     [(s['retirementCycle'],'retire',g) for g,s in states.items()])
    count = 3
    events = planner['countEvents'] = [dict(cycle=0,count=3,kind='declared-prefix')]
    for cycle,kind,g in changes:
        count += 1 if kind == 'publish' else -1
        events.append(dict(cycle=cycle,count=count,kind=kind))
        if kind == 'retire':
            next(r for r in planner['retirements'] if r['generation'] == g)['countAfter'] = count
    stamps = [e['cycle'] for e in events]
    count_at = lambda cycle: events[bisect_right(stamps,cycle)-1]['count']
    guard_name = 'MotionPlanner::updateLookahead(MoveQueue&)'
    address = 0x600+pl.QUEUE_METADATA+4
    bindings = {phase:dict(schema=LOOKAHEAD_SCHEMA,phase=phase,function=guard_name,
        start=0x1000,bytes=128,readPc=pc,countAddress=address,
        gateBytes='f8948091'+struct.pack('<H',address).hex()+'833008f402c0')
        for phase,pc in (('selection',0x1004),('commit',0x1044))}
    raw_calls, masks = [], []
    for g in (1,2,3):
        state = states[g]; pub = state['publicationCycle']
        planner['publications'].append(dict(generation=g,cycle=pub,countBefore=count_at(pub)-1,
            countAfter=count_at(pub),readIndex=0,writeIndex=g+3,**state['publication']))
        first = dict(cycle=pub-45,pc=bindings['selection']['readPc'],address=address,
            value=count_at(pub-45),interruptsEnabled=False,binding=deepcopy(bindings['selection']))
        masks.append([pub-46,pub-44])
        newest_before = dict(deepcopy(state['publication']),startRate=0,endRate=0,joinFlags=0)
        candidate = None
        if first['value'] >= 3:
            previous = -1 if g == 1 else g-1
            candidate = dict(generation=previous,snapshot=deepcopy(states[previous]['publication']))
        record = dict(schema=LOOKAHEAD_SCHEMA,bindings=deepcopy(bindings),selection=first,commit=None,
            candidate=candidate,newestBefore=newest_before,newestAfter=deepcopy(state['publication']),
            tailAfter=deepcopy(candidate['snapshot']) if candidate is not None else None,
            tailActivatedDuringCall=False,tailActivatedBeforeCommit=False,publication=None,
            outcome=dict(admitted=False,reason='ineligible-tail' if candidate is not None else 'protected-count'))
        if g > 1 and allowed[g-2]:
            assert candidate is not None
            commit = dict(cycle=pub-30,pc=bindings['commit']['readPc'],address=address,
                value=count_at(pub-30),interruptsEnabled=False,binding=deepcopy(bindings['commit']))
            before, after = candidate['snapshot'], deepcopy(states[g-1]['latest'])
            stores = []
            for index,offset in enumerate((pl.V_END,pl.V_END+1,0)):
                shift = 8*(offset-pl.V_END)
                old = before['joinFlags'] if offset == 0 else (before['endRate'] >> shift) & 255
                value = after['joinFlags'] if offset == 0 else (after['endRate'] >> shift) & 255
                stores.append(dict(cycle=pub-29+index,pc=0x1050+2*index,
                    address=int(before['address'],16)+offset,offset=offset,old=old,value=value,
                    interruptsEnabled=False))
            transaction = dict(schema=LOOKAHEAD_SCHEMA,generation=g-1,slot=before['slot'],line=g,
                start=commit['cycle'],end=stores[-1]['cycle'],countAtSelection=first['value'],
                countAtCommit=commit['value'],before=deepcopy(before),after=after,stores=stores)
            planner['oldTailTransactions'].append(transaction)
            record.update(commit=commit,tailAfter=deepcopy(after),publication=deepcopy(transaction),
                outcome=dict(admitted=True,reason='committed'))
            masks.append([pub-31,pub-26])
        for kind,start,end,extra in (
            ('PrintLine::setSegmentGeometry(',pub-90,pub-80,{}),
            ('MotionPlanner::prepareCheckedMove(',pub-70,pub-60,dict(returnValue=1,requestedEStepsHex='00000000')),
            ('MotionPlanner::updateLookahead(',pub-50,pub-10,dict(lookahead=record)),
            ('PrintLine::prepareQueueMove(',pub-100,pub+20,dict(returnValue=2))):
            call = dict(kind=kind,line=g,start=start,end=end,countAtEntry=count_at(start),
                writeAtEntry=state['slot'],callerRestored=True,**extra)
            planner['completedCalls'].append(call)
            if kind.startswith('MotionPlanner::updateLookahead'):
                raw_calls.append(dict(start=start,end=end,planner={k:deepcopy(v) for k,v in call.items()
                    if k not in ('start','end','callerRestored')}))
        planner['logicalCommits'].append(dict(line=g,cycle=pub+20,endpointXYZ=specs[g]['endpointXYZ'],
            extrusionPlannerHex=specs[g]['ePlannerHex'],moveTargetHex=specs[g]['moveTargetHex'],published=True))
    row['actualForeground'] = dict(completedCalls={guard_name:raw_calls},
        foregroundSlices=[[p-100,p+20] for p in publications],
        observedIclearIntervals=masks)
    planner.update(signedNominalXYZ=[880,0,0],signedPhysicalXYZ=[880,0,0],nominalESteps=0)
    return row


def math_controls():
    checked = 0
    reference = None
    for board in BOARDS:
        oracle = declared_oracle(board)
        assert [f.hex() for f in oracle['manifest'].frames] == list(FRAMES)
        assert oracle['wireSha256'] == '2eb1e6f7aaf8a7550b153602edb2267731fedea608b7482ad862da22a95bcab3'
        keys = ('maximum','requestedInterval','feedBits','distanceBits','sqrtArgumentBits',
                'segmentTicksBits','fullSpeedBits','inverseSpeedBits')
        assert [tuple(p[k] for k in keys) for p in oracle['profiles']] == list(NUMERIC)
        assert [(j['exitRate'],j['entryRate']) for j in oracle['junctions']] == [(1676,1675),(1675,1676)]
        feeds = expected_feed_sequence(oracle['manifest'],oracle['expected'])
        assert list(feeds.values()) == [('00002041','0000a041'),('0000a041','00003041'),('00003041','00007041')]
        for allowed,(stores,total,hashes) in LEDGERS.items():
            contract = oracle['contracts'][allowed]
            assert contract['generations'] == contract['xGenerations'] == (1,2,3)
            assert sum(len(s) for s in contract['slots'].values()) == 448
            assert sum(s['periodStoreExpected'] for slots in contract['slots'].values() for s in slots) == stores
            assert sum(s['period'] for slots in contract['slots'].values() for s in slots) == total
            for g,golden in zip((1,2,3),hashes):
                profile = contract['profiles'][g]
                nominal = profile['profile']
                slots = profile_slot_ledger(profile['primarySteps'],nominal['maximumRate'],nominal['acceleration'],
                    contract['slots'][g][0]['entryRate'],nominal['endRate'])
                actual = hashlib.sha256(json.dumps(slots,sort_keys=True,separators=(',',':')).encode()).hexdigest()
                assert actual == golden, ('preimplementation complete slot golden',allowed,g)
                assert [s['ordinal'] for s in contract['slots'][g]] == list(range(1,len(slots)+1))
                checked += len(slots)
        if reference is None: reference = oracle['contracts']
        else: assert oracle['contracts'] == reference
    # Existing fixed equal-join contract: periods, ordinary-plan flags,
    # next-arm recompute flags and reached roots, including cache boundaries.
    assert fixed_profile_slots((1,1),1523,228570,676) == ([47338,47338],[0,0],[0,0],[676,0])
    assert fixed_profile_slots((1,),2560,1536000,0) == ([25828],[0],[0],[0])
    assert fixed_profile_slots((8,),2,1,0) == (
        [32000000,10666667,8000000,8000000,8000000,8000000,10666667,32000000],
        [1,1,1,1,1,1,1,0],[1,1,0,0,0,1,1,0],[1,2,2,2,2,2,1,0])
    assert fixed_profile_slots((3,3),2,1,1) == (
        [32000000,16000000,16000000,16000000,16000000,32000000],
        [1,1,0,1,1,0],[1,1,0,1,1,0],[1,1,1,1,1,0])
    return checked


def lookahead_calls(row,g=None):
    calls = [c for c in row['actualPlanner']['completedCalls']
             if c['kind'] == 'MotionPlanner::updateLookahead(' and (g is None or c['line'] == g)]
    calls += [c['planner'] for name,group in row['actualForeground']['completedCalls'].items()
              if name.startswith('MotionPlanner::updateLookahead(') for c in group
              if g is None or c['planner']['line'] == g]
    return calls


def profile_snapshots(row,g):
    """All independent report copies, only for coherent negative controls."""
    planner = row['actualPlanner']
    state = next(s for s in planner['generations'] if s['generation'] == g)
    snapshots = [state['publication'],state['latest']]
    snapshots += [s for kind in ('publications','activations') for s in planner[kind] if s['generation'] == g]
    snapshots += [t[side] for t in planner['oldTailTransactions'] if t['generation'] == g
                  for side in ('before','after')]
    for call in lookahead_calls(row):
        record = call['lookahead']
        if call['line'] == g:
            snapshots.extend((record['newestBefore'],record['newestAfter']))
        candidate = record['candidate']
        if candidate is not None and candidate['generation'] == g:
            snapshots.extend((candidate['snapshot'],record['tailAfter']))
        transaction = record['publication']
        if transaction is not None and transaction['generation'] == g:
            snapshots.extend((transaction['before'],transaction['after']))
    return list({id(snapshot):snapshot for snapshot in snapshots}.values())


def sync_publication_stores(row):
    """Keep byte witnesses coherent when testing deliberately wrong numbers."""
    transactions = row['actualPlanner']['oldTailTransactions'] + [
        c['lookahead']['publication'] for c in lookahead_calls(row) if c['lookahead']['publication'] is not None]
    for transaction in transactions:
        for store in transaction['stores']:
            offset = store['offset']
            for key,side in (('old','before'),('value','after')):
                snapshot = transaction[side]
                store[key] = snapshot['joinFlags'] if offset == 0 else (
                    snapshot['endRate'] >> (8*(offset-pl.V_END))) & 255


def edit_lookahead(row,g,change):
    for call in lookahead_calls(row,g):
        change(call['lookahead'])


def edit_tail_publication(row,g,change):
    for transaction in row['actualPlanner']['oldTailTransactions']:
        if transaction['line'] == g:
            change(transaction)
    for call in lookahead_calls(row,g):
        change(call['lookahead']['publication'])


def domain_controls():
    oracle = declared_oracle('RF1000')
    for allowed in ((True,True),(False,True),(True,False)):
        row = fixture(oracle,allowed)
        contract,result = verify_declared_chain(row,oracle)
        assert contract is oracle['contracts'][allowed]
        assert result['logicalSlotsChecked'] == 448
        assert [r['admitted'] for r in result['admissionReads']] == [False,*allowed]
        records = [c['lookahead'] for c in lookahead_calls(row)[:3]]
        assert records[0]['commit'] is None
        assert [r['commit'] is not None for r in records[1:]] == list(allowed)
        physical = verify_physical_cadence(row,contract)
        assert physical['physicalTargetGapsChecked'] == 447
        assert [p['nominalMaximumPeriodCycles'] for p in physical['profiles']] == [5252,9547,7003]
    rejected(lambda:verify_declared_chain(fixture(oracle,(False,False)),oracle),
             'required unequal admitted transition coverage')
    base = fixture(oracle)
    def wrong_geometry(row):
        for snapshot in profile_snapshots(row,1):
            raw = bytearray.fromhex(snapshot['immutableHex'])
            raw[44-2] ^= 1  # One distance bit; keep every stored view coherent.
            snapshot['immutableHex'] = raw.hex()
    mutations = {
        'wrong_initial_feed':lambda r:r['actualCommands']['initialModalState'].__setitem__('Printer::feedrate','0000a041'),
        'changed_multiplier':lambda r:r['actualCommands']['executions'][1]['modalAfter'].__setitem__('Printer::feedrateMultiply','6500'),
        'wrong_geometry':wrong_geometry,
        'missing_admission':lambda r:r['actualPlanner']['completedCalls'][2].pop('lookahead'),
        'missing_admitted_tail':lambda r:r['actualPlanner']['oldTailTransactions'].pop(0),
        'missing_generation':lambda r:r['actualPlanner']['generations'].pop(4),
        'missing_count_event':lambda r:r['actualPlanner']['countEvents'].pop(1),
        'missing_logical_slot':lambda r:r['armedPrimaryPeriods'].pop(500),
        'wrong_consumed_period':lambda r:r['armedPrimaryPeriods'][500].__setitem__('period',1),
        'positive_E':lambda r:r['extrusion'].__setitem__('nominalSteps',1),
        'global_plateau_claim':lambda r:r.__setitem__('observedXPrimaryCadence',{}),
    }
    for name,mutate in mutations.items():
        row = deepcopy(base); mutate(row)
        rejected(lambda:verify_declared_chain(row,oracle),
                 'independent immutable geometry/profile' if name == 'wrong_geometry' else None)
    def split_commit_mask(row):
        record = lookahead_calls(row,2)[0]['lookahead']
        start = record['commit']['cycle']
        intervals = row['actualForeground']['observedIclearIntervals']
        mask = next(i for i in intervals if i[0] <= start < i[1])
        intervals.remove(mask)
        # Every store is individually masked, but the publication is torn.
        intervals.extend(([start-1,start+2],[start+2,start+5]))
        intervals.sort()
    protocol_mutations = {
        'legacy_schema':lambda r:r['actualPlanner'].__setitem__('lookaheadSchema',LEGACY_SINGLE_READ_SCHEMA),
        'missing_second_read':lambda r:edit_lookahead(r,2,lambda x:x.__setitem__('commit',None)),
        'first_read_cannot_authorize_commit':lambda r:edit_lookahead(r,2,
            lambda x:x['commit'].__setitem__('value',2)),
        'commit_read_wrong_pc':lambda r:edit_lookahead(r,2,
            lambda x:x['commit'].__setitem__('pc',x['selection']['pc'])),
        'commit_read_unmasked':lambda r:edit_lookahead(r,2,
            lambda x:x['commit'].__setitem__('interruptsEnabled',True)),
        'missing_endpoint_byte':lambda r:edit_tail_publication(r,2,
            lambda x:x['stores'].__setitem__(slice(None),[s for s in x['stores'] if s['offset'] != pl.V_END+1])),
        'duplicate_endpoint_byte':lambda r:edit_tail_publication(r,2,
            lambda x:x['stores'].__setitem__(1,dict(x['stores'][0],cycle=x['stores'][1]['cycle']))),
        'missing_fixed_publication':lambda r:edit_tail_publication(r,2,
            lambda x:x['stores'].__setitem__(slice(None),[s for s in x['stores'] if s['offset'] != 0])),
        'unmasked_endpoint_store':lambda r:edit_tail_publication(r,2,
            lambda x:x['stores'][0].__setitem__('interruptsEnabled',True)),
        'split_commit_mask':split_commit_mask,
    }
    for mutate in protocol_mutations.values():
        row = deepcopy(base); mutate(row)
        rejected(lambda:verify_declared_chain(row,oracle))
    # Coherently replace endpoints and consumed periods with the protected
    # alternative while retaining actual gate>=3 and the full legal tail.
    wrong = deepcopy(base)
    guarded = fixture(oracle,(False,True))
    for snapshot in profile_snapshots(wrong,1):
        snapshot['endRate'] = 0
    for snapshot in profile_snapshots(wrong,2):
        snapshot['startRate'] = 0
    sync_publication_stores(wrong)
    wrong['armedPrimaryPeriods'] = guarded['armedPrimaryPeriods']
    rejected(lambda:verify_declared_chain(wrong,oracle),'independent heterogeneous endpoints')
    # A protected pair cannot be reported as an admitted transaction.
    protected = fixture(oracle,(False,True))
    protected['actualPlanner']['oldTailTransactions'].insert(0,deepcopy(base['actualPlanner']['oldTailTransactions'][0]))
    rejected(lambda:verify_declared_chain(protected,oracle),'complete successful endpoint publication census')
    # Physical shortened gaps and a missing complete pulse are independent
    # from the period ledger; exercise the physical consumer directly.
    contract = oracle['contracts'][(True,True)]
    wrong = deepcopy(base)
    xs = [e for e in wrong['actualPlanner']['physicalXYZEdges'] if e['generation'] == 2]
    previous = xs[0]['cycle']
    shift = xs[2]['cycle']-(previous+contract['slots'][2][1]['period']-1)
    original = xs[2]['cycle']
    for edge in xs[2:4]: edge['cycle'] -= shift
    span = next(i for i in wrong['irqSpans'] if i['start'] <= original < i['end'])
    span['start'] -= shift; span['end'] -= shift
    rejected(lambda:verify_physical_cadence(wrong,contract))
    wrong = deepcopy(base); wrong['actualPlanner']['physicalXYZEdges'].pop(900)
    rejected(lambda:verify_physical_cadence(wrong,contract))
    wrong_initial = deepcopy(oracle['initial']); wrong_initial['prefixEndpointXYZ'][0] += 1
    rejected(lambda:make_manifest(wrong_initial),'heterogeneous initialization domain')
    return len(mutations)+len(protocol_mutations)+6


def source_root_controls():
    """Reject mixed consumer roots before any report/archive/image work."""
    import g1_heterogeneous_scope as scope
    foreign = ROOT/'tests'
    assert foreign.resolve() != ROOT
    actual_hash = hashlib.sha256((ROOT/'tools/task0032/g1_period_scope.py').read_bytes()).hexdigest()
    assert scope.bind_consumer_root(ROOT) == (ROOT,actual_hash)
    rejected(lambda:scope.bind_consumer_root(foreign),'own resolved source root')
    original_file = scope.period_scope.__file__
    try:
        scope.period_scope.__file__ = str(foreign/'tools/task0032/g1_period_scope.py')
        rejected(lambda:scope.bind_consumer_root(ROOT),
                 'consumer must be loaded from the own source root')
    finally:
        scope.period_scope.__file__ = original_file
    reached = []
    def forbidden(*args,**kwargs):
        reached.append(True)
        raise AssertionError('artifact/image/row processing reached')
    saved = (scope.period_scope.load_timer_image,scope.bind_declared_sources,
             scope.heterogeneous.verify_row,sys.argv)
    output = foreign/'heterogeneous-foreign-root-must-not-be-created.json'
    assert not output.exists()
    try:
        scope.period_scope.load_timer_image = forbidden
        scope.bind_declared_sources = forbidden
        scope.heterogeneous.verify_row = forbidden
        sys.argv = ['g1_heterogeneous_scope.py','missing-rf1000.json','missing-rf2000.json',
            'missing-v2.json','missing-x44.json','--root',str(foreign),
            '--timer-evidence','missing-evidence','--timer-archive','missing-archive.zip',
            '--output',str(output)]
        rejected(scope.main,'own resolved source root')
    finally:
        (scope.period_scope.load_timer_image,scope.bind_declared_sources,
         scope.heterogeneous.verify_row,sys.argv) = saved
    assert not reached and not output.exists()
    return 4


def main():
    slots = math_controls()
    controls = domain_controls()
    source_controls = source_root_controls()
    print(json.dumps(dict(case=CASE_NAME,boards=4,predeclaredAdmissionScenarios=4,
        completeIndependentSlotGoldensChecked=slots,legacyFixedOracleCases=4,
        positiveDomainScenarios=3,negativeDomainControls=controls,
        sourceRootBindingControls=source_controls,
        firmwareExecuted=False,releaseProof=False),sort_keys=True))


if __name__ == '__main__':
    main()
