"""One declared X+F chain and its independent finite slot contract.

This module never runs firmware. Binary32 arithmetic uses the maintained
exact Fraction oracle; energy slots use the shared immutable-profile oracle.
Observed rates, roots and periods are comparisons, never expected inputs.
The prepared three-slot prefix remains explicitly declared warm prehistory.
"""
from bisect import bisect_right
from fractions import Fraction
import hashlib
from math import isqrt
import struct

from advance_arrival import fixed_profile_slots, profile_slot_ledger
from advance_chain_linked import primary_edge_timing
from ecmp_float_linked import positive_bits, positive_value
from g1_manifest import G1Manifest
import printline_layout as pl


CASE_NAME = 'x-heterogeneous-64-128-256'
CASE = dict(count=3, eQuantum=0., prefixSlots=144, start=65536,
            finishMs=620, scopeMs=690, thermalPasses=6)
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
SEGMENTS = ((64,1200), (128,660), (256,900))
CLOCK = 16000000
ACCELERATION = 228570
PREFIX_RATES = dict(maximum=5000, joins=[0,1000,1000,0],
                    segmentSlots=[144]*3, acceleration=ACCELERATION)


def _number(bits):
    return float(positive_value(bits))


def _hex(bits):
    return struct.pack('<I', bits).hex()


def _multiply(a, b):
    return positive_bits(positive_value(a)*positive_value(b))


def declared_initial(board):
    """The existing four-image initialization domain, not an observed profile."""
    assert board in BOARDS
    x = positive_bits(Fraction('152.38'))
    scales = [_number(x), _number(x), 1280., 256. if board == 'RF2000v2' else 280.]
    return dict(stepsPerMm=scales, prefixEndpointXYZ=[1432,1000,1000],
        extrusionPlannerFloats=[0.,0.,0.],
        moveTargetFloats=[_number(positive_bits(Fraction(n)/Fraction.from_float(s)))
            for n,s in zip((1432,1000,1000),scales)]+[0.]*8)


def _profiles():
    """Exact rounding at each declared feed/geometry/interval operation."""
    rn, value = positive_bits, positive_value
    scale = _multiply(rn(Fraction('4.761875')), rn(32))
    assert scale == rn(Fraction('152.38'))
    mm = rn(1/value(scale))
    acceleration = int(value(_multiply(rn(1500), scale)))
    assert acceleration == ACCELERATION
    profiles = []
    for generation,(steps,wire_feed) in enumerate(SEGMENTS,1):
        feed = _multiply(_multiply(rn(wire_feed),rn(100)),rn(Fraction('0.00016666666')))
        distance = _multiply(rn(steps),mm)
        argument = _multiply(distance,distance)
        lower = (value(distance-1)+value(distance))/2
        upper = (value(distance)+value(distance+1))/2
        # Strict rational midpoint bounds fix the correctly rounded root.
        assert lower**2 < value(argument) < upper**2, 'ambiguous declared geometry root'
        ticks = rn(value(_multiply(rn(CLOCK),distance))/value(feed))
        assert value(ticks) > 250000, 'short-queue pacing must be inactive at every count'
        interval = int(value(rn(value(ticks)/steps)))
        axis_limit = int(value(rn(value(_multiply(distance,rn(Fraction(CLOCK,steps))))/150)))
        assert interval > max(512,axis_limit) and value(feed) > value(distance)/steps
        maximum = CLOCK//interval
        speed = _multiply(distance,rn(Fraction(maximum,steps)))
        inverse = rn(1/value(speed))
        profiles.append(dict(generation=generation, primarySteps=steps, wireFeed=wire_feed,
            feedBits=feed, distanceBits=distance, sqrtArgumentBits=argument,
            squaredMidpointBounds=dict(lower=str(lower**2),argument=str(value(argument)),upper=str(upper**2)),
            segmentTicksBits=ticks, requestedInterval=interval, maximum=maximum,
            acceleration=acceleration, fullSpeedBits=speed, inverseSpeedBits=inverse,
            # PrintLine bytes [4,V_START): deltas, full/axis speed, inverse,
            # distance, acceleration and maximum. No observed geometry enters.
            immutableGeometryHex=(struct.pack('<4I',steps,0,0,0)+
                struct.pack('<7I',speed,speed,0,0,0,inverse,distance)+
                struct.pack('<IH',acceleration,maximum)).hex()))
    budget = rn(Fraction(13)-value(rn(3*value(rn(2*value(mm))))))
    junctions = []
    for a,b in zip(profiles,profiles[1:]):
        request = min(a['fullSpeedBits'],b['fullSpeedBits'])
        jump = rn(abs(value(_multiply(a['fullSpeedBits'],a['inverseSpeedBits']))-
                      value(_multiply(b['fullSpeedBits'],b['inverseSpeedBits']))))
        assert value(_multiply(request,jump)) < value(budget)
        def rate(profile):
            return min(profile['maximum'],int(value(rn(profile['maximum']*
                value(_multiply(request,profile['inverseSpeedBits']))))))
        exit_rate,entry_rate = rate(a),rate(b)
        assert exit_rate**2 <= 2*acceleration*a['primarySteps']
        assert entry_rate**2 <= 2*acceleration*b['primarySteps']
        assert exit_rate != entry_rate
        junctions.append(dict(generations=(a['generation'],b['generation']),
            exitRate=exit_rate,entryRate=entry_rate,requestSpeedBits=request,
            jerkProductBits=_multiply(request,jump),jerkBudgetBits=budget))
    return profiles,junctions


def make_manifest(initial):
    """Seal coordinates, feeds and logical commits before any instruction runs."""
    scales = initial['stepsPerMm']
    assert len(scales) == 4 and scales[3] in (256.,280.)
    board = 'RF2000v2' if scales[3] == 256. else 'RF1000'
    declared = declared_initial(board)
    assert all(initial[key] == value for key,value in declared.items()), 'heterogeneous initialization domain'
    profiles,_ = _profiles()
    target = list(declared['moveTargetFloats'])
    endpoint = list(declared['prefixEndpointXYZ'])
    scale = positive_bits(Fraction.from_float(scales[0]))
    before_feed = positive_bits(10)
    rows,expected = [],[]
    for profile in profiles:
        line,steps = profile['generation'],profile['primarySteps']
        endpoint[0] += steps
        x = positive_bits(Fraction(endpoint[0])/positive_value(scale))
        recovered = positive_value(_multiply(x,scale))
        assert int(recovered+Fraction(1,2)) == endpoint[0]
        target[0] = _number(x)
        target[4] = 0.
        fields = dict(x=target[0],f=profile['wireFeed'])
        rows.append(dict(line=line,fields=fields))
        expected.append(dict(line=line,deltaSigned=[steps,0,0,0],endpointXYZ=endpoint[:],
            primaryAxis=0,primarySteps=steps,leadGain=0,requestedESteps=0.,
            ePlannerHex=struct.pack('<3f',0.,0.,0.).hex(),
            moveTargetHex=struct.pack('<11f4B',*target,0,0,0,0).hex(),
            maximumRateUpper=profile['maximum'],
            feedrateBeforeHex=_hex(before_feed),feedrateAfterHex=_hex(profile['feedBits'])))
        before_feed = profile['feedBits']
    return G1Manifest(rows),expected


def _contracts(profiles, junctions):
    # Reuse the maintained saturating continuation contract. Import lazily
    # because g1_period_scope also dispatches this module's offline consumer.
    from g1_period_scope import continuation_rate
    contracts = {}
    for allowed in ((True,True),(False,True),(True,False),(False,False)):
        starts = [0]+[j['entryRate'] if yes else 0 for j,yes in zip(junctions,allowed)]
        ends = [j['exitRate'] if yes else 0 for j,yes in zip(junctions,allowed)]+[0]
        contract = dict(case=CASE_NAME,generations=(1,2,3),xGenerations=(1,2,3),
            profiles={},slots={},joins=tuple(j['generations'] for j,yes in zip(junctions,allowed) if yes))
        old_nominal = old_actual = 0
        for i,p in enumerate(profiles):
            g,n,maximum,acc = p['generation'],p['primarySteps'],p['maximum'],p['acceleration']
            entry = continuation_rate(starts[i],old_nominal,old_actual) if i else 0
            ledger = profile_slot_ledger(n,maximum,acc,entry,ends[i])
            assert ledger[-1]['endRoot'] == ends[i], 'declared terminal reserve not reached'
            nominal = dict(startRate=starts[i],endRate=ends[i],maximumRate=maximum,acceleration=acc)
            horizon = (maximum**2+2*acc-1)//(2*acc)
            contract['profiles'][g] = dict(primarySteps=n,profile=nominal)
            contract['slots'][g] = tuple(dict(entryRate=s['startRoot'],exitEnergy=ends[i]**2,
                clock=dict(ticks=s['afterEnergy'],steps=horizon,peak=s['endRoot'],epochs=0),
                period=s['period'],profile=dict(nominal),ordinal=s['slotOrdinal'],
                remainingBefore=s['remainingBefore'],periodStoreExpected=s['periodStoreExpected']) for s in ledger)
            old_nominal,old_actual = ends[i],ledger[-1]['endRoot']
        contracts[allowed] = contract
    return contracts


def _grid_contract(profiles, junctions):
    """The predeclared fully joined 64/128/256 X grid case, no repeats.

    Compute each suffix's greatest braking-feasible boundary directly from
    every downstream speed limit and the final rest constraint. No recorded
    grid bytes, cached gain, rate, root, period or timing supplies a value.
    All segments exceed their stopping horizon; the short-hump policy is
    outside this contract. The two pair endpoints still have their original
    independently quantized rates, but the grid transfers attained energy.
    """
    gains = [min(1 << 30, 2*p['acceleration']*p['primarySteps']) for p in profiles]
    maxima = [p['maximum'] for p in profiles]
    exits = {}
    for i in range(len(profiles)-1):
        downstream = 0
        bounds = []
        for j in range(i+1,len(profiles)):
            bounds.append(downstream+min(maxima[j-1],maxima[j])**2)
            downstream += gains[j]
        exits[i+1] = min(downstream,*bounds)
    contract = dict(case=CASE_NAME,generations=(1,2,3),xGenerations=(1,2,3),
        profiles={},slots={},joins=((1,2),(2,3)),gridJoins=((1,2),(2,3)),
        gridExitEnergies=exits)
    before = 0
    for i,p in enumerate(profiles):
        g,n,maximum,acc = p['generation'],p['primarySteps'],p['maximum'],p['acceleration']
        nominal = dict(startRate=junctions[i-1]['entryRate'] if i else 0,
            endRate=junctions[i]['exitRate'] if i<len(junctions) else 0,
            maximumRate=maximum,acceleration=acc)
        ceiling,drop = maximum**2,2*acc
        horizon = (ceiling+drop-1)//drop
        assert n>=horizon and 0<=before<=ceiling
        exit_energy = exits.get(g,0)
        ledger=[]
        previous_before=None
        for k in range(n):
            remaining = n-k
            # Independent per-position reachable interval and stop corridor.
            target = min(ceiling,exit_energy+drop*(remaining-1))
            lo,hi = max(0,before-drop),min(ceiling,before+drop,target)
            assert lo<=hi
            after=hi
            r0,r1=isqrt(before),isqrt(after)
            denominator=r0+r1 or isqrt(min(ceiling,acc))
            assert denominator
            reuse=k>0 and previous_before==before==ceiling and (remaining>horizon or ceiling<=exit_energy)
            ledger.append(dict(entryRate=r0,exitEnergy=exit_energy,
                clock=dict(ticks=after,steps=horizon,peak=r1,epochs=0),
                period=(2*CLOCK+denominator-1)//denominator,profile=dict(nominal),
                ordinal=k+1,remainingBefore=remaining,periodStoreExpected=not reuse))
            previous_before,before=before,after
        assert before==exit_energy
        contract['profiles'][g]=dict(primarySteps=n,profile=nominal)
        contract['slots'][g]=tuple(ledger)
    return contract


def declared_oracle(board, *, grid=False):
    """All four admission outcomes are derived before an observed row is read."""
    initial = declared_initial(board)
    manifest,expected = make_manifest(initial)
    profiles,junctions = _profiles()
    return dict(board=board,initial=initial,manifest=manifest,expected=expected,
        profiles=profiles,junctions=junctions,contracts=_contracts(profiles,junctions),
        gridContract=_grid_contract(profiles,junctions) if grid else None,
        mm=[_number(positive_bits(1/Fraction.from_float(s))) for s in initial['stepsPerMm']],
        wireSha256=hashlib.sha256(b''.join(manifest.frames)).hexdigest(),
        prefixPeriods=fixed_profile_slots((144,144,144),5000,ACCELERATION,1000)[0])


def _one(rows, predicate, label):
    result = [r for r in rows if predicate(r)]
    assert len(result) == 1, (label,len(result))
    return result[0]


def _census(rows, generations, label):
    assert [r['generation'] for r in rows] == list(generations), ('complete generation census',label)
    return {r['generation']:r for r in rows}


def verify_grid_publications(row,oracle,layout,states,pubs,count_at):
    """Bind every expected grid store to the independent declared suffix.

    With all targets published before execution and the two independently
    admitted pair edges, each new successor permits one nine-byte update.
    The second suffix cannot improve the first edge (its old speed ceiling
    is already reached), so a further backward write is illegal here.
    """
    planner=row['actualPlanner'];fg=row['actualForeground']
    contract=oracle['gridContract'];exits=contract['gridExitEnergies']
    maxima=[p['maximum'] for p in oracle['profiles']]
    assert exits[1]==exits[2]==min(maxima)**2
    assert all(p['cycle']<states[1]['activationCycle'] for p in pubs.values())
    calls=[c for c in planner['completedCalls'] if c['kind']=='MoveQueue::extendLookahead(']
    assert [c['line'] for c in calls]==[1,2,3]
    raw=fg['completedCalls'][layout['function']]
    assert len(raw)==3
    for c,r in zip(calls,raw):
        assert c['callerRestored'] is True and (c['start'],c['end'])==(r['start'],r['end'])
        assert {k:v for k,v in c.items() if k not in ('start','end','callerRestored','ownBodyCycles','inclusiveBodyCycles')}==r['planner']
        assert pubs[c['line']]['cycle']<c['start']<c['end']<states[1]['activationCycle']
        assert c['countAtEntry']==count_at(c['start'])
    assert [c['gridCount'] for c in calls]==[0,1,1]
    assert [c['gridBefore'] for c in calls]==[0,0,1]
    records=planner['gridTransactions']
    assert [(r['generation'],r['line']) for r in records]==[(1,2),(2,3)]
    result={}
    for g,record in zip((1,2),records):
        line=g+1;call=calls[g];slot=g+2
        before=record['before'];after=record['after']
        assert record['slot']==before['slot']==after['slot']==slot
        assert record['callStart']==call['start']
        pair=_one(planner['oldTailTransactions'],lambda t:t['generation']==g,'grid predecessor pair')
        assert before==pair['after'] and before['joinFlags']==135
        assert pair['end']<pubs[line]['cycle']<call['start']
        gain=min(1<<30,2*oracle['profiles'][g]['acceleration']*oracle['profiles'][g]['primarySteps'])
        raw_before=bytes.fromhex(before['immutableHex'])
        new_bytes=struct.pack('<II',exits[g],gain)
        expected_after=dict(before,joinFlags=199,
            immutableHex=(raw_before[:38]+new_bytes+raw_before[46:]).hex())
        assert after==expected_after
        stores=record['stores'];cycles=[s['cycle'] for s in stores]
        assert len(stores)==9 and cycles==sorted(set(cycles))
        assert call['start']<cycles[0]<cycles[-1]<call['end']
        mask,=[(a,b) for a,b in fg['observedIclearIntervals'] if all(a<=t<b for t in cycles)]
        assert record['maskStart']==mask[0]
        count=record['count'];write=record['writeIndex'];read=record['readIndex']
        assert count>=4 and write==line+3 and read==(write-count)%pl.QUEUE_CAPACITY
        assert (slot-read)%pl.QUEUE_CAPACITY==count-2>=2
        assert record['suffix']==[[slot,[g,None]],[slot+1,[line,None]]]
        expected={i+40:(raw_before[i+38],value) for i,value in enumerate(new_bytes)}
        expected[0]=(135,199)
        assert set(s['offset'] for s in stores)==set(expected)
        for store in stores:
            offset=store['offset'];t=store['cycle']
            assert store['interruptsEnabled'] is False and count_at(t)==count
            assert store['address']==int(before['address'],16)+offset
            assert (store['old'],store['value'])==expected[offset]
            assert store['pc'] in layout['storePcs']
            assert any(a<=t<b for a,b in fg['foregroundSlices'])
            assert not any(i['start']<=t<i['end'] for i in row['irqSpans'])
        result[g]=record
    assert planner['foregroundStoreCounts']['grid']==18
    return result


def verify_declared_chain(row, oracle, *, grid_layout=None):
    """Bind inputs, geometry and legal tail admission before slot selection.

    A measured protected count may select a declared stationary alternative.
    It cannot create a new expected rate, change a manifest or choose a subset.
    Image/source authentication remains the CLI adapter's prerequisite.
    """
    from g1_period_scope import verify_lookahead_admissions
    assert row['case'] == CASE_NAME and row['inputs'] == CASE
    assert row['board'] == oracle['board'] in BOARDS
    assert row['releaseProof'] is False and row['newGenerationExactPeriodProof'] is False
    assert row['observedXPrimaryCadence'] is None, 'heterogeneous cadence needs per-profile classes'
    initial = row['initialPlanner']
    for key,value in oracle['initial'].items():
        assert initial[key] == value, ('declared initialization',key)
    assert initial['mmPerStep'] == oracle['mm']
    assert initial['printAccelerationSteps'][:3] == [ACCELERATION,ACCELERATION,128000]
    assert initial['travelAccelerationSteps'][:3] == [ACCELERATION,ACCELERATION,128000]
    assert initial['maxFeedrate'][:3] == [150.,150.,9.] and initial['effectiveJerks'][0] == 13.
    assert initial['initialExecutedXYZ'] == [1000,1000,1000] and initial['declaredHomedXYZ'] == [True]*3
    assert initial['preparedPrefixRates'] == PREFIX_RATES and row['preparedPrefixPeriodsExact'] is True
    manifest = oracle['manifest']
    specs = {r['line']:r for r in oracle['expected']}
    order = [1,2,3]
    assert row['inputBytes'] == 54 and row['inputFrameSha256'] == oracle['wireSha256']
    commands = row['actualCommands']
    assert commands['manifest'] == [dict(line=e.line,fields=dict(e.fields),frameHex=e.frame.hex())
                                    for e in manifest.entries]
    def modal(feed):
        return {'Printer::gcodeModes':'0000','Printer::feedrate':feed,'Printer::feedrateMultiply':'6400'}
    assert commands['initialModalState'] == modal('00002041')
    assert commands['modalState'] == modal('00007041')
    assert commands['declaredFeedTransitions'] == [dict(line=g,
        feedrateBeforeHex=specs[g]['feedrateBeforeHex'],feedrateAfterHex=specs[g]['feedrateAfterHex']) for g in order]
    assert [r['decoded']['line'] for r in commands['executions']] == order
    for execution in commands['executions']:
        g = execution['decoded']['line']
        assert execution['modal'] == modal(specs[g]['feedrateBeforeHex'])
        assert execution['modalAfter'] == modal(specs[g]['feedrateAfterHex'])
        assert execution['callerRestored'] is True and execution['expectedMotionPublication'] is True
    extrusion = row['extrusion']
    assert all(extrusion[k] == 0 for k in ('nominalSteps','signedPhysicalSteps','maximumObservedPending','finalPending','finalLead'))
    assert all(extrusion[k] == [] for k in ('pulses','publications','alignments')), 'pure X scope'

    planner = row['actualPlanner']
    grid = oracle['gridContract'] is not None
    if grid:
        assert grid_layout is not None, 'authenticated suffix store sites required'
        assert planner['gridSchema']=='live-suffix-generation-mask-v1'
        assert planner['repeatSchema']=='shared-slot-logical-generations-v1'
        assert planner['repeatTransactions']==[], 'heterogeneous case has distinct slots'
    else:
        assert not planner.get('gridTransactions') and not planner.get('repeatTransactions')
    all_order = [-3,-2,-1]+order
    states = _census(planner['generations'],all_order,'states')
    pubs = _census(planner['publications'],order,'publications')
    acts = _census(planner['activations'],all_order,'activations')
    rets = _census(planner['retirements'],all_order,'retirements')
    selections = _census(planner['pointerSelections'],all_order,'pointer selections')
    events = planner['countEvents']
    count = 3
    ledger = [dict(cycle=0,count=count,kind='declared-prefix')]
    changes = sorted([(s['publicationCycle'],'publish') for g,s in states.items() if g > 0]+
                     [(s['retirementCycle'],'retire') for s in states.values()])
    assert len({t for t,_ in changes}) == len(changes)
    for t,kind in changes:
        count += 1 if kind == 'publish' else -1
        ledger.append(dict(cycle=t,count=count,kind=kind))
    assert events == ledger, 'complete publication/retirement count ledger'
    assert all(0 < e['count'] <= 6 for e in events[:-1])
    assert events[-1] == dict(cycle=states[3]['retirementCycle'],count=0,kind='retire')
    stamps = [e['cycle'] for e in events]
    assert stamps == sorted(set(stamps)) and stamps[0] == 0
    def count_at(cycle):
        return events[bisect_right(stamps,cycle)-1]['count']
    irqs = [r for r in row['irqSpans'] if r['vector'] == 17 and not r['nested']]
    def irq(cycle):
        return _one(irqs,lambda i:i['start'] <= cycle < i['end'],'Timer1 owner')
    assert all(a['end'] <= b['start'] for a,b in zip(irqs,irqs[1:]))

    admissions = verify_lookahead_admissions(row,order,required=True,host_publication=grid)
    allowed = tuple(admissions[g]['admitted'] for g in (2,3))
    if grid:
        assert allowed==(True,True), 'declared grid case requires both pair admissions'
        contract=oracle['gridContract']
        grid_transactions=verify_grid_publications(row,oracle,grid_layout,states,pubs,count_at)
    else:
        contract=oracle['contracts'][allowed]
        grid_transactions={}
    tails = planner['oldTailTransactions']
    assert [(t['generation'],t['line']) for t in tails] == [(g-1,g) for g in (2,3) if admissions[g]['admitted']], (
        'complete admitted heterogeneous tail chain')
    for transaction in tails:
        admission = admissions[transaction['line']]
        first, commit = admission['selection'], admission['commit']
        assert first['cycle'] < commit['cycle'] == transaction['start'] < transaction['end'] < admission['callEnd']
        assert transaction['countAtSelection'] == first['value']
        assert transaction['countAtCommit'] == commit['value'] == count_at(transaction['start']) >= 3
        assert count_at(transaction['end']) == commit['value']
        # The shared verifier binds both endpoint bytes and END_FIXED to
        # the same continuous mask as this actual second admission read.
        assert transaction == admission['record']['publication']
    first_activation = states[1]['activationCycle']
    assert all(p['cycle'] < first_activation for p in pubs.values()), 'all targets published before first activation'
    assert all(t['end'] < first_activation for t in tails), 'complete tail updates before first activation'

    prefixes = []
    for g in (-3,-2,-1):
        state = states[g]
        assert state['publication'] == state['latest']
        assert all(acts[g][k] == v for k,v in state['latest'].items())
        snapshot = state['latest']
        assert snapshot['joinFlags'] == 7 and snapshot['maximumRate'] == 5000
        assert snapshot['startRate'] == (0 if g == -3 else 1000)
        assert snapshot['endRate'] == (0 if g == -1 else 1000)
        assert snapshot['acceleration'] == ACCELERATION and snapshot['remaining'] == 144
        assert snapshot['deltaSigned'] == [144,0,0,0] and snapshot['leadGain'] == 0
        assert state['publicationCycle'] == 0 and state['consumed'] == 144
        assert state['nominal'] == [144,0,0,0] and state['physicalXYZ'] == [144,0,0]
        prefixes.append(g)
    assert states[-1]['retirementCycle'] < first_activation
    assert irq(states[-1]['retirementCycle']) != irq(first_activation), 'fixed zero prefix exit must stop'

    numeric,chains = [],[]
    for p in oracle['profiles']:
        g,n = p['generation'],p['primarySteps']
        state,pub,act,ret = states[g],pubs[g],acts[g],rets[g]
        assert state['expected'] == specs[g]
        assert state['slot'] == g+2 and pub['slot'] == act['slot'] == ret['slot'] == g+2
        assert state['publicationCycle'] == pub['cycle'] < state['activationCycle'] == act['cycle']
        assert act['cycle'] < state['retirementCycle'] == ret['cycle']
        assert pub['countBefore']+1 == pub['countAfter'] == count_at(pub['cycle'])
        assert ret['countAfter'] == count_at(ret['cycle'])
        assert all(pub[k] == v for k,v in state['publication'].items())
        nominal = contract['profiles'][g]['profile']
        latest = state['publication']
        assert latest['startRate'] == nominal['startRate'] and latest['endRate'] == 0
        assert latest['joinFlags'] == (133 if grid else 5)
        for transaction in [t for t in tails if t['generation'] == g]:
            assert state['publicationCycle'] < transaction['start'] < transaction['end'] < act['cycle']
            assert transaction['before'] == latest
            after = transaction['after']
            assert set(after) == set(latest)
            assert all(after[k] == v for k,v in latest.items() if k not in ('endRate','joinFlags'))
            latest = after
        if g in grid_transactions:
            transaction=grid_transactions[g]
            assert transaction['before']==latest
            latest=transaction['after']
        assert latest == state['latest'] and all(act[k] == v for k,v in latest.items())
        assert latest['startRate'] == nominal['startRate'] and latest['endRate'] == nominal['endRate'], (
            'independent heterogeneous endpoints',g)
        assert latest['joinFlags'] == (7 if nominal['endRate'] else 5) | (128 if grid else 0) | (64 if g in grid_transactions else 0)
        for snapshot in (state['publication'],latest,act):
            assert snapshot['maximumRate'] == p['maximum'] and snapshot['acceleration'] == p['acceleration']
            assert snapshot['deltaSigned'] == snapshot['delta'] == [n,0,0,0]
            assert snapshot['primaryAxis'] == snapshot['task'] == snapshot['flags'] == snapshot['leadGain'] == 0
            assert snapshot['remaining'] == n and snapshot['direction'] & 0xf1 == 0x11
            immutable = bytes.fromhex(snapshot['immutableHex'])
            assert len(immutable) == 55 and immutable[:2] == bytes((0,snapshot['direction']))
            geometry=bytes.fromhex(p['immutableGeometryHex'])
            if snapshot['joinFlags'] & 64:
                assert grid and g in grid_transactions
                gain=min(1<<30,2*oracle['profiles'][g]['acceleration']*oracle['profiles'][g]['primarySteps'])
                geometry=geometry[:36]+struct.pack('<II',contract['gridExitEnergies'][g],gain)+geometry[44:]
            assert immutable[2:52] == geometry, ('independent immutable geometry/profile',g)
            assert immutable[52:] == b'\0\0\0'
        assert state['consumed'] == n and state['nominal'] == [n,0,0,0] and state['physicalXYZ'] == [n,0,0]
        selection = selections[g]
        assert selection['slot'] == state['slot'] and selection['cycle'] < act['cycle']
        assert irq(selection['cycle']) == irq(act['cycle'])
        previous = g-1 if g > 1 else -1
        assert states[previous]['retirementCycle'] < selection['cycle']
        same_vector = irq(states[previous]['retirementCycle']) == irq(act['cycle'])
        assert same_vector is ((previous,g) in contract['joins']), 'actual admitted or protected handoff'
        def call(kind):
            item = _one(planner['completedCalls'],lambda c:c['line'] == g and c['kind'] == kind,kind)
            assert item['callerRestored'] is True
            assert item['countAtEntry'] == count_at(item['start'])
            return item
        prepare = call('PrintLine::prepareQueueMove(')
        geometry = call('PrintLine::setSegmentGeometry(')
        checked = call('MotionPlanner::prepareCheckedMove(')
        lookahead = call('MotionPlanner::updateLookahead(')
        assert prepare['returnValue'] == 2 and checked['returnValue'] == 1
        assert checked['requestedEStepsHex'] == '00000000'
        assert prepare['start'] < geometry['start'] < geometry['end'] < checked['start'] < checked['end']
        assert checked['end'] < lookahead['start'] < lookahead['end'] < pub['cycle'] < prepare['end']
        # All occupancy values in the complete prepare span are below ten:
        # the earlier shared count read must select ordinary libc geometry.
        counts = [count_at(prepare['start'])]+[e['count'] for e in events if prepare['start'] < e['cycle'] <= prepare['end']]
        assert 0 < min(counts) <= max(counts) <= 6
        logical = _one(planner['logicalCommits'],lambda c:c['line'] == g,'logical commit')
        assert logical == dict(line=g,cycle=prepare['end'],endpointXYZ=specs[g]['endpointXYZ'],
            extrusionPlannerHex=specs[g]['ePlannerHex'],moveTargetHex=specs[g]['moveTargetHex'],published=True)
        numeric.append(dict(generation=g,primarySteps=n,maximum=p['maximum'],
            requestedInterval=p['requestedInterval'],distanceBits=f"0x{p['distanceBits']:08x}",
            sqrtArgumentBits=f"0x{p['sqrtArgumentBits']:08x}",squaredMidpointBounds=p['squaredMidpointBounds'],
            prepareCountRange=[min(counts),max(counts)]))
        chains.append(dict(generation=g,startRate=nominal['startRate'],endRate=nominal['endRate'],
            publicationCycle=pub['cycle'],activationCycle=act['cycle'],retirementCycle=ret['cycle']))
    assert [c['line'] for c in planner['logicalCommits']] == order
    assert planner['signedNominalXYZ'] == planner['signedPhysicalXYZ'] == [880,0,0]
    assert planner['nominalESteps'] == 0 and rets[3]['countAfter'] == 0
    assert contract['joins'], 'required unequal admitted transition coverage'
    periods = row['armedPrimaryPeriods']
    expected_periods = [dict(generation=g,period=p) for g,segment in zip(prefixes,
        (oracle['prefixPeriods'][i:i+144] for i in (0,144,288))) for p in segment]
    expected_periods += [dict(generation=g,period=s['period']) for g in order for s in contract['slots'][g]]
    assert periods == expected_periods, 'complete independent heterogeneous consumed periods'
    return contract,dict(numericalProfiles=numeric,chains=chains,
        admissionReads=[admissions[g] for g in order],admittedJoins=[list(p) for p in contract['joins']],
        **(dict(gridJoins=[list(p) for p in contract['gridJoins']],gridExitEnergies=contract['gridExitEnergies'],
                gridTransactionsChecked=len(grid_transactions)) if grid else {}),
        stationaryPairs=[[a,b] for a,b in ((1,2),(2,3)) if (a,b) not in contract['joins']],
        initialGenerationsChecked=3,logicalSlotsChecked=448,
        periodStoresExpected=sum(s['periodStoreExpected'] for slots in contract['slots'].values() for s in slots),
        reusedArmsExpected=sum(not s['periodStoreExpected'] for slots in contract['slots'].values() for s in slots),
        prefixFixedExitChecked=True,terminalDrainChecked=True)


def verify_physical_cadence(row, contract):
    """All X edges and all 447 target gaps, with three separate plateau classes."""
    planner = row['actualPlanner']
    states = {g['generation']:g for g in planner['generations']}
    edges = planner['physicalXYZEdges']
    order = [-3,-2,-1]+list(contract['generations'])
    sizes = {g:144 if g < 0 else contract['profiles'][g]['primarySteps'] for g in order}
    assert [e['generation'] for e in edges] == [g for g in order for _ in range(2*sizes[g])]
    assert all(a['cycle'] < b['cycle'] for a,b in zip(edges,edges[1:]))
    irqs = [r for r in row['irqSpans'] if r['vector'] == 17 and not r['nested']]
    rises,per_profile = {},[]
    for g in order:
        selected = [e for e in edges if e['generation'] == g]
        assert [(e['axis'],e['value'],e['sign']) for e in selected] == [('X',v,1) for _ in range(sizes[g]) for v in (1,0)]
        seen = []
        for rise,fall in zip(selected[::2],selected[1::2]):
            assert states[g]['activationCycle'] < rise['cycle'] < fall['cycle'] < states[g]['retirementCycle']
            owner = _one(irqs,lambda r:r['start'] <= rise['cycle'] < fall['cycle'] < r['end'],'physical X vector')
            seen.append(owner['start'])
        assert seen == sorted(set(seen)), 'at most one primary pulse per Timer1 vector'
        rises[g] = [e['cycle'] for e in selected[::2]]
        if g > 0:
            periods = [s['period'] for s in contract['slots'][g]]
            per_profile.append(dict(generation=g,primarySteps=sizes[g],
                **primary_edge_timing(periods,rises[g],contract['profiles'][g]['profile']['maximumRate'])))
    boundaries = []
    for a,b in zip(contract['generations'],contract['generations'][1:]):
        period = contract['slots'][b][0]['period']
        gap = rises[b][0]-rises[a][-1]
        assert gap >= period, ('shortened inter-profile X gap',a,b,gap,period)
        boundaries.append(dict(generations=[a,b],admitted=(a,b) in contract['joins'],
            nominalPeriod=period,physicalGap=gap,excessCycles=gap-period))
    assert sum(p['allEdgeGaps']['gaps'] for p in per_profile) == 445 and len(boundaries) == 2
    return dict(physicalPrimarySlotsChecked=448,physicalTargetGapsChecked=447,
                profiles=per_profile,boundaries=boundaries,releaseProof=False)


def verify_row(row, oracle, layout):
    """Complete exact-case domain, shared energy/Timer core, then physical gaps."""
    from g1_energy_witness import _verify_slot_boundaries, _verify_slot_timer_commits
    assert layout is not None, 'heterogeneous slot proof requires authenticated raw Timer1 layout'
    contract,preparation = verify_declared_chain(row,oracle,grid_layout=layout.get('gridPublication'))
    energy = _verify_slot_boundaries(row,contract)
    timer = _verify_slot_timer_commits(row,contract,layout)
    cadence = verify_physical_cadence(row,contract)
    assert timer['nominalTargetsExact'] is True
    return dict(board=row['board'],case=CASE_NAME,preparationScope=preparation,
        energyBoundary=energy,timerCommitScope=timer,physicalCadence=cadence,
        checkedNewGenerations=3,checkedNominalSlots=448,
        energyBoundaryObserved=True,timerCommitObserved=True,
        armToTimerDeadlineBoundaryObserved=False,fullCaseExactPeriodProof=False,releaseProof=False)
