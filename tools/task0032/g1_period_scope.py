#!/usr/bin/env python3
"""Offline, bounded report review. Never runs firmware or rewrites a report.

The selected generations and all numerical expectations are declared before
reading observed profiles. Existing reports retain consumed-slot scope. New
post-Timer1 observations are always validated; --require-energy-boundaries
rejects their absence. Optional raw Timer1 commits require an authenticated
image and close only the explicitly bounded nominal Arm-to-Commit relation.
"""
import argparse
from bisect import bisect_right
from collections import Counter
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import struct
import sys
from zipfile import ZipFile

sys.dont_write_bytecode = True
import g1_energy_witness as energy_witness
import g1_queue_witness as queue_witness
import printline_layout as pl

DEFAULT_ROOT = Path(__file__).resolve().parents[2]
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
# Fixed before observation; no searching for a favorable candidate subset.
BLOCKS = ((36,38,42,44), (44,47,50,52), (52,54,58,60), (60,62,66,68))
CASE = dict(count=96, xQuantum=.25, eQuantum=.125, prefixSlots=144,
            start=65536, finishMs=620, scopeMs=690, thermalPasses=6)
AX = 228570
MX = 1523
JOIN = math.isqrt(2*AX)
X_GENERATIONS = (2,6,10,14,18,22,26,30,35,38,42,47,50,54,58,62,66,70,74,78,82,86,90,94)
# This reviewed producer predates the additive count-read observation. Its
# reports retain the strict 35-tail / 11-join premise; absence in a new report
# must never select that historical path.
LEGACY_QUEUE_OBSERVER = 'db37d22c421f4a9802e349bf893e42b635b619c5e4d907783e14e9a9b14a8ab7'
SINGLE_GUARD_QUEUE_OBSERVER = 'f711bb208fc4494ecb929f8d4c929ba00c47d3a698cefe85f07772159ca89197'
HISTORICAL_CAPACITY = 24
LEGACY_NO_READ_SCHEMA = 'historical-blocked-tail-no-read'
LEGACY_SINGLE_READ_SCHEMA = 'historical-blocked-tail-single-read'
LOOKAHEAD_SCHEMAS = (queue_witness.LOOKAHEAD_SCHEMA, LEGACY_NO_READ_SCHEMA, LEGACY_SINGLE_READ_SCHEMA)
PLANNER_SOURCE_BY_SCHEMA = {
    # Carrying an existing supply limit into a deep queue cannot raise
    # the requested or axis ceiling. Recheck actual periods and timing.
    queue_witness.LOOKAHEAD_SCHEMA: 'b7fb442fc6f4b2cfa3fd29ac7fcf211cf5811f32775b46ea51b13f5b033b4be8',
    LEGACY_NO_READ_SCHEMA: 'b32f587323d0044fd0a602e184e0b6b055720d0a4f605f17d290222a2f7aeb5e',
    LEGACY_SINGLE_READ_SCHEMA: 'b32f587323d0044fd0a602e184e0b6b055720d0a4f605f17d290222a2f7aeb5e',
}


def capacity_for_schema(schema):
    assert schema in LOOKAHEAD_SCHEMAS
    return pl.QUEUE_CAPACITY if schema == queue_witness.LOOKAHEAD_SCHEMA else HISTORICAL_CAPACITY


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def authenticated_lookahead_schema(document, root):
    """A marker cannot downgrade a new producer or new firmware to history."""
    observer = document['observerSourceSha256']['g1_queue_witness.py']
    assert digest(root/'tools/task0032/g1_queue_witness.py') == observer, 'exact queue observer source'
    schema = {LEGACY_QUEUE_OBSERVER: LEGACY_NO_READ_SCHEMA,
              SINGLE_GUARD_QUEUE_OBSERVER: LEGACY_SINGLE_READ_SCHEMA}.get(observer, queue_witness.LOOKAHEAD_SCHEMA)
    assert digest(root/'Repetier/MotionPlanner.cpp') == PLANNER_SOURCE_BY_SCHEMA[schema], (
        'Lookahead protocol differs from its reviewed firmware source', schema)
    for row in document['rows']:
        marker = row['actualPlanner'].get('lookaheadSchema')
        if schema == queue_witness.LOOKAHEAD_SCHEMA:
            assert marker == schema, 'current producer requires explicit two-guard schema'
        else:
            assert marker in (None, schema), 'historical source cannot claim another protocol'
    return schema


def one(rows, predicate):
    matches = [r for r in rows if predicate(r)]
    assert len(matches) == 1, ('expected one row', len(matches))
    return matches[0]


def declared_oracle(root, board):
    sys.path.insert(0, str(root/'tools/task0032'))
    from g1_stream_linked import make_manifest, f32
    from advance_arrival import fixed_profile_slots
    from advance_chain_linked import primary_edge_timing
    # RF2000.h declares 8*32 E steps/mm for v2, 8.75*32 otherwise.
    e_scale = 256. if board == 'RF2000v2' else 280.
    ae,me = int(6000*e_scale),int(10*e_scale)
    scales = [f32(152.38), f32(152.38), 1280., e_scale]
    mm = [f32(1/s) for s in scales]
    initial = dict(stepsPerMm=scales, prefixEndpointXYZ=[1432,1000,1000],
        extrusionPlannerFloats=[0.,0.,0.],
        moveTargetFloats=[f32(n/s) for n,s in zip((1432,1000,1000),scales)]+[0.]*8)
    manifest, expected = make_manifest(initial, CASE)

    # Independent interval argument using the already qualified FastRoot98
    # positive-normal upper-root contract, not an observed geometry value.
    # The loose u=2^-23 safely covers each binary32 relative rounding.
    u = Fraction(1, 2**23)
    mmx = Fraction.from_float(mm[0])
    lower = mmx*(1-u)
    upper = mmx*(1+u)*(1+Fraction(36622,100000000))
    tick_lower = 16000000*lower/10*(1-u)**2
    tick_upper = 16000000*upper/10*(1+u)**2
    intervals = list(range(math.floor(tick_lower),math.floor(tick_upper)+1))
    assert intervals == [10500,10501,10502,10503]
    assert {16000000//t for t in intervals} == {MX}
    assert f32(f32(mm[0]*16000000)/150) < min(intervals)
    assert min(intervals) > 512 and float(upper) < 10
    assert int(f32(1500*scales[0])) == AX
    e_ticks = int(f32(f32(16000000*mm[3])/10))
    assert e_ticks == (6250 if board == 'RF2000v2' else 5714) and 16000000//e_ticks == me
    assert int(f32(6000*scales[3])) == ae
    assert JOIN == 676 and JOIN**2 <= 2*AX < (JOIN+1)**2

    # Existing junction-reference.h specifies the greatest admissible float.
    # For identical geometry the two maps coincide. Exhibit a rate-676 speed
    # throughout the entire independent distance envelope: no copied planner,
    # no production root evaluation, no observed fullSpeed/inverse as input.
    raw = lambda f: struct.unpack('<I',struct.pack('<f',f))[0]
    lo,hi = raw(float(lower))-1,raw(float(upper))+1
    for bits in range(lo,hi+1):
        distance = struct.unpack('<f',struct.pack('<I',bits))[0]
        full = f32(distance*MX)
        inv = f32(1/full)
        admitted = f32(f32(full*(JOIN+.5))/MX)
        assert 0 < admitted < full
        assert int(f32(MX*f32(admitted*inv))) == JOIN
    periods,_,_,roots = fixed_profile_slots((1,1),MX,AX,JOIN)
    e_periods,_,_,e_roots = fixed_profile_slots((1,),me,ae,0)
    assert periods == [47338,47338] and roots == [676,0]
    assert e_periods == ([25828] if board == 'RF2000v2' else [24692]) and e_roots == [0]
    oracle = dict(initial=initial, mm=mm, manifest=manifest, expected=expected,
        periods=periods, ePeriod=e_periods[0], eMaximum=me, eAcceleration=ae, edgeTiming=primary_edge_timing,
        derivation=dict(xIntervalTicks=intervals, xMaximum=MX, xAcceleration=AX,
            join=JOIN, joinFeasibilityBinary32Patterns=hi-lo+1,
            xPeriods=periods, xBoundaryRoots=roots, eMaximum=me,
            eAcceleration=ae, ePeriod=e_periods[0],
            geometryLower=float(lower), geometryUpper=float(upper)))
    oracle['pacing'] = pacing_expectations(oracle)
    return oracle



# CU062 replaced the fault veto and moved the publication index under
# the lock. Healthy path arithmetic is unchanged. Select one complete
# reviewed family, never a Cartesian product of per-file exceptions.
# Service replay includes the CU062 veto. The only HAL difference
# from the reference here is the short 160-clock arm. Bind the
# corresponding energy helper and its widened signature together.
CU062_HAL = '21a1d75b487a450897af37643cdfc88b861ae01ccf280602ad6781fd0a7e5542'


def cu062(root):
    return digest(root/'Repetier/HAL.cpp') == CU062_HAL


def review_pacing_source(root, lookahead_schema=queue_witness.LOOKAHEAD_SCHEMA):
    """Bind the one-count caller and declared scalar policy, not linked timing.

    CU070 reserves and publishes four warmup entries. No foreground
    pump can invalidate this decision before publication.
    Task0044 still samples physical occupancy once for geometry and pacing.
    Pair storage happens only after checked preparation and modal commit.
    The logical depth can now exceed that sample. No generation mapping,
    linked ordering, arrival envelope or register PC follows from these pins.
    The short-run filter applies only to 2..64 primary steps on XY.
    The eight-interval sample still spans at most 256 primary steps.
    The declared one-step alternating X/E witness cannot enter it.
    Its quarter-step request retains its prior gain. Other lengths and
    elapsed supply histories require fresh rate and timing evidence.
    Task0043 records selected executed-height provenance after geometry has
    been admitted. The extra bit32 does not alias profile or E-intent flags;
    the prepared-source review also binds the new minimum/controller callees.
    The shared occupancy, scale guard, zero-step distance and E commit remain
    unchanged. In the reviewed ace21d8 + 5ce2dcd4 composition, CU070 keeps
    reservation, occupancy and publication at four warmup entries. The
    provenance hook cannot enqueue, postpone relaxation or pump foreground,
    so it preserves the initial empty and relaxed decision. Actual-image caller
    ordering/ABI review remains separate; these pins never infer register PCs.
    Historical single-lock sources are
    admitted only under their explicit historical protocol, never as current.
    """
    current = lookahead_schema == queue_witness.LOOKAHEAD_SCHEMA
    fault_veto = current and cu062(root)
    spans = (
        ('Motion.cpp', 'void PrintLine::setSegmentGeometry', '\n/**',
         ('ce2c58a78dd31f26bc63e424f72296ed4b421186c15c38dc3fd8513428acb934',)),
        ('Motion.cpp', '__attribute__((noinline)) QueueMoveResult PrintLine::prepareQueueMove',
         '\nint32_t PrintLine::guardedAxisPosition',
         ('2fe0cc17257bf1446552d893f177ca4340a774813a2e05418dbd4a379951b2af' if fault_veto else
          'ec123f3190c6c74372200d51fa179f812642e0b6b869bb94050a7d9ee9187e94' if current else
          '455eefa3375e92cc51240527bb14e04b5caa4e162aecc73542f6bf5bd0a0a447',)),
        ('MotionPlanner.cpp', None, None,
         (PLANNER_SOURCE_BY_SCHEMA[lookahead_schema],)),
        ('MoveQueue.h', None, None,
         ('30ec9b6d264a012dec763b67e4e4678656d60c7a75ad578ac4b67f07c8634db2' if fault_veto else
          'c972835029827cd19025d7bda98b712242c87fb128965e6c2012952dafe0eac4' if current else
          '76163e77d6f6282eb13efab2c6d936a424559757e1ff578082b2d62fe5074ce3',)),
        ('MoveQueue.cpp', None, None,
         ('7b7c4274ef75ce75a15c543d0de0a1b049504ebba31f44671ba3738609073793' if fault_veto else
          'f86bb126db524879d997b75f51891bdd88b30ccef6615539040bef87c21bc463' if current else
          '3bafa36ab823a774820d1eef2466990f897e6e2d0b1ae9282eb014bd71f87814',)),
        ('MotionNumericDomain.h', None, None,
         ('b8d8f17d2c992b0ce4edf670c608b45c73ee8c3fd3a39e630d6343a02dcc5611',)),
        ('FastRoot98.h', None, None,
         ('13a652cc952e0a4de58bd4140bef064d69c7805d0c666875891af480debfffd9',)),
    )
    hashes = {}
    for name, start, end, expected in spans:
        source = re.sub(r'^#line .*\n', '', (root/'Repetier'/name).read_text(), flags=re.M)
        if start is not None:
            assert source.count(start) == 1, (name, start)
            i = source.index(start)
            source = source[i:source.index(end, i+len(start))]
        actual = hashlib.sha256(source.encode()).hexdigest()
        assert actual in expected, ('pacing source contract changed', name, start, actual)
        hashes[name+':'+str(start)] = actual
    defaults = (root/'Repetier/RFx000Defaults.h').read_text()
    for name, value in (('MOVE_CACHE_LOW', 10), ('LOW_TICKS_PER_MOVE', 250000)):
        lines = re.findall(r'^#define '+name+r'[^\n]*$', defaults, re.M)
        assert lines == ['#define '+name+' '+str(value)], (name, lines)
        hashes['RFx000Defaults.h:'+name] = hashlib.sha256(lines[0].encode()).hexdigest()
    spec = importlib.util.spec_from_file_location('g1_prepared_source_owner',
        Path(__file__).with_name('joint-chain-window.py'))
    owner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(owner)
    return dict(sourceSpanSha256=hashes, lookaheadSchema=lookahead_schema,
                preparedQueue=owner.review_prepared_queue_source(root/'Repetier'),
                actualImageCallerReviewRequired=True)


def pacing_expectations(oracle):
    """Enumerate the declared geometry envelope, never observed profile values."""
    from g1_stream_linked import f32
    from advance_arrival import fixed_profile_slots
    def ticks(distance, count):
        value = f32(f32(16000000. * distance) / 10.)
        if count < 10 and value < 250000.:
            value = f32(value + f32(f32(f32(250000.-value)*3.) / float(count+1)))
        # One primary step: the host floor and F_CPU cap are inactive.
        assert 512 < value < 16000000
        return int(value)
    raw = lambda f: struct.unpack('<I', struct.pack('<f', f))[0]
    d = oracle['derivation']
    lo, hi = raw(d['geometryLower'])-1, raw(d['geometryUpper'])+1
    geometry = [struct.unpack('<f', struct.pack('<I', b))[0] for b in range(lo, hi+1)]
    assert 0 < min(geometry) <= max(geometry) < 10
    x_axis_limit = int(f32(f32(oracle['mm'][0]*16000000.)/150.))
    x, e = {}, {}
    for count in range(pl.QUEUE_CAPACITY+1):
        if count > 10:
            x[count], e[count] = x[10], e[10]  # Pacing branch is identically absent.
            continue
        intervals = [ticks(distance, count) for distance in geometry]
        assert min(intervals) > max(512, x_axis_limit)
        rates = {16000000//t for t in intervals}
        assert len(rates) == 1, ('ambiguous maximum from geometry', count, rates)
        x[count] = dict(interval=[min(intervals), max(intervals)], maximum=rates.pop())
        et = ticks(oracle['mm'][3], count)
        maximum = 16000000//et
        periods, _, _, roots = fixed_profile_slots((1,), maximum, oracle['eAcceleration'], 0)
        assert len(periods) == 1 and roots == [0]
        e[count] = dict(interval=[et, et], maximum=maximum, restPeriod=periods[0])
    assert x[10]['maximum'] == MX and e[10]['maximum'] == oracle['eMaximum']
    assert e[10]['restPeriod'] == oracle['ePeriod']
    return dict(geometryBits=[lo, hi], geometryPatterns=hi-lo+1, x=x, e=e)


def unique_generations(rows, order, label):
    selected = [r for r in rows if r['generation'] > 0]
    ids = [r['generation'] for r in selected]
    assert ids == order and len(set(ids)) == len(ids), ('generation coverage', label, ids)
    return {r['generation']:r for r in selected}


def board_coverage(results):
    boards = [r['board'] for r in results]
    assert boards and len(boards) == len(set(boards)), ('duplicate/missing boards', boards)
    assert set(boards) <= set(BOARDS), ('unsupported board', boards)
    return dict(observedBoards=boards, allFourBoardsVerified=set(boards) == set(BOARDS))


def verify_pacing_and_e_rest(row, oracle, lookahead_schema=queue_witness.LOOKAHEAD_SCHEMA):
    """One declared workload: 36 input-derived maxima and 12 E rest periods.

    E-return to geometry-entry encloses the single earlier occupancy read.
    A later planner count is never substituted. Reject an ambiguous window;
    do not pick a favorable count or infer it from an observed maximum.
    """
    capacity = capacity_for_schema(lookahead_schema)
    expected = {s['line']:s for s in oracle['expected'] if s['primarySteps']}
    order = list(expected)
    assert len(order) == 36
    planner = row['actualPlanner']
    states = unique_generations(planner['generations'], order, 'states')
    publications = unique_generations(planner['publications'], order, 'publications')
    activations = unique_generations(planner['activations'], order, 'activations')
    periods = unique_generations(row['armedPrimaryPeriods'], order, 'consumed periods')
    events = planner['countEvents']
    stamps = [e['cycle'] for e in events]
    assert stamps and stamps == sorted(set(stamps)) and stamps[0] == 0
    assert all(type(e['count']) is int and 0 <= e['count'] <= capacity for e in events)
    def count_range(start, end):
        assert 0 <= start < end
        before = events[bisect_right(stamps, start)-1]['count']
        values = [before]+[e['count'] for e in events if start < e['cycle'] <= end]
        return min(values), max(values)
    def call(g, kind):
        item = one(planner['completedCalls'], lambda c:c['line'] == g and c['kind'] == kind)
        assert item['callerRestored'] is True, ('unrestored caller', g, kind)
        return item
    # Same positive numerator as feed10, larger divisor: E axis ticks cannot
    # exceed the unpaced request, and pacing only lengthens it in this domain.
    e_limit = row['initialPlanner']['maxFeedrate'][3]
    assert math.isfinite(e_limit) and e_limit > 10
    maxima, e_rest = [], []
    for i, g in enumerate(order):
        state, spec = states[g], expected[g]
        assert state['expected'] == spec
        axis = spec['primaryAxis']
        delta = [0, 0, 0, 0]
        delta[axis] = 1
        assert axis in (0, 3) and spec['primarySteps'] == 1 and spec['deltaSigned'] == delta
        prep = call(g, 'PrintLine::prepareQueueMove(')
        extrusion = call(g, 'ExtrusionPlanner::prepareSteps(')
        geometry = call(g, 'PrintLine::setSegmentGeometry(')
        checked = call(g, 'MotionPlanner::prepareCheckedMove(')
        xyz = [c for c in planner['completedCalls']
               if c['line'] == g and c['kind'] == 'Printer::prepareDestinationSteps(']
        assert len(xyz) == 3 and all(prep['start'] < c['start'] < c['end'] < extrusion['start'] for c in xyz)
        assert prep['start'] < extrusion['start'] < extrusion['end'] < geometry['start']
        assert geometry['start'] < geometry['end'] < checked['start'] < checked['end']
        assert checked['end'] < state['publicationCycle'] < prep['end']
        assert count_range(prep['start'], geometry['start'])[0] > 0, ('warmup not excluded', g)
        assert events[bisect_right(stamps, prep['start'])-1]['count'] == prep['countAtEntry']
        low, high = count_range(extrusion['end'], geometry['start'])
        assert low == high and 0 < low < capacity, ('ambiguous occupancy window', g, low, high)
        selected = oracle['pacing']['x' if axis == 0 else 'e'][low]
        maximum = selected['maximum']
        snapshots = [state['publication'], state['latest'], publications[g], activations[g]]
        assert all(s['maximumRate'] == maximum for s in snapshots), ('independent maximum', g, maximum)
        assert publications[g]['cycle'] == state['publicationCycle'] < state['activationCycle'] == activations[g]['cycle']
        maxima.append(dict(generation=g, axis=axis, occupancy=low,
            countWindow=[extrusion['end'], geometry['start']],
            independentMaximum=maximum, interval=selected['interval']))
        if axis != 3:
            continue
        assert 0 < i < len(order)-1
        for adjacent in (order[i-1], order[i+1]):
            assert expected[adjacent]['deltaSigned'] == [1, 0, 0, 0], ('E rest barrier', g, adjacent)
        for snapshot in snapshots:
            assert snapshot['acceleration'] == oracle['eAcceleration']
            assert snapshot['startRate'] == snapshot['endRate'] == 0
            assert snapshot['leadGain'] == 0 and snapshot['remaining'] == 1
            assert snapshot['deltaSigned'] == [0, 0, 0, 1]
        latest = state['publication']
        assert all(publications[g][k] == v for k, v in latest.items())
        last_change = state['publicationCycle']
        for transaction in [t for t in planner['oldTailTransactions'] if t['generation'] == g]:
            assert last_change < transaction['start'] < transaction['end'] < state['activationCycle']
            assert transaction['before'] == latest
            after = transaction['after']
            assert after['startRate'] == after['endRate'] == 0
            assert all(after[k] == v for k, v in latest.items() if k not in ('endRate', 'joinFlags'))
            latest, last_change = after, transaction['end']
        assert latest == state['latest']
        assert all(activations[g][k] == v for k, v in latest.items())
        assert state['consumed'] == 1 and state['nominal'] == [0, 0, 0, 1]
        assert periods[g]['period'] == selected['restPeriod'], ('E consumed rest period', g)
        e_rest.append(dict(generation=g, maximum=maximum, acceleration=oracle['eAcceleration'],
            nominalConsumedPeriod=selected['restPeriod'], entry=0, exit=0))
    assert len(maxima) == 36 and len(e_rest) == 12
    return dict(checkedMaxima=maxima, eOnlyRestPeriods=e_rest,
                countSource='constant actual E-return to geometry-entry window; warmup excluded',
                energyBoundaryCoverageUnchanged=True, fullCaseExactPeriodProof=False)


def review_geometry_root_witness(document, oracle, root, witness):
    """An explicit same-image libc sqrt witness; absence never implies success."""
    from g1_stream_linked import f32
    raw = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
    value = lambda b: Fraction.from_float(struct.unpack('<f', struct.pack('<I', b))[0])
    argument, expected = raw(f32(oracle['mm'][0]**2)), raw(oracle['mm'][0])
    lower = ((value(expected-1)+value(expected))/2)**2
    upper = ((value(expected)+value(expected+1))/2)**2
    assert lower < value(argument) < upper
    assert isinstance(witness, dict) and witness.get('releaseProof') is False
    assert witness.get('testedMerge') == document['testedMerge'], 'geometry root tested image'
    # Canonical math consumes an intermediate ZIP; the later G1 replay may
    # consume the final artifact ZIP. Bind the actual image, preserve both
    # package identities, and never relabel the math report's archive hash.
    for container in (witness, document):
        assert re.fullmatch(r'[0-9a-f]{64}', container.get('archiveSha256', ''))
    assert witness.get('lowCountGeometrySqrtWitnessSourceSha256') == digest(root/'tools/task0032/linked-fastroot98.py')
    board = document['rows'][0]['board']
    boards = witness.get('boards')
    assert isinstance(boards, dict) and board in boards and set(boards) <= set(BOARDS)
    item = boards[board]
    assert isinstance(item, dict)
    assert item.get('elfSha256') == document['elfSha256'], 'geometry root ELF binding'
    authentication = item.get('imageAuthentication')
    assert isinstance(authentication, dict), 'root image authentication required'
    assert authentication.get('elfSha256') == document['elfSha256']
    assert authentication.get('elfTextMatchesHex') is True
    assert type(authentication.get('authenticatedInstructionCount')) is int and authentication['authenticatedInstructionCount'] > 0
    assert authentication == {k:document['imageAuthentication'][k] for k in authentication}, 'root/G1 image authentication'
    result = item.get('lowCountGeometrySqrt')
    assert isinstance(result, dict), 'explicit libc sqrt witness required'
    for key, expected_value in (
        ('argumentBits', hex(argument)), ('expectedBits', hex(expected)), ('actualBits', hex(expected)),
        ('strictSquaredMidpoint', True), ('sqrtSymbol', 'sqrt'), ('sqrtfAliasSameAddress', True),
        ('abiInputRegisters', 'r22:r25 binary32 little endian'), ('abiChecksPassed', True), ('releaseProof', False),
        ('midpointSquaredBounds', dict(lower=str(lower), argument=str(value(argument)), upper=str(upper)))):
        assert result.get(key) == expected_value, ('geometry root witness', key)
    assert result.get('geometrySymbol') == 'PrintLine::setSegmentGeometry(float const*, bool)'
    for key in ('sqrtAddress', 'geometryAddress', 'geometryCallAddress'):
        address = result.get(key)
        assert isinstance(address, str) and re.fullmatch(r'0x[0-9a-f]+', address)
        assert 0 <= int(address, 16) < 262144 and int(address, 16)%2 == 0
    assert int(result['geometryCallAddress'], 16) > int(result['geometryAddress'], 16)
    encoded = result.get('geometryCallBytes', '')
    assert isinstance(encoded, str) and re.fullmatch(r'[0-9a-f]{8}', encoded)
    first, second = struct.unpack('<HH', bytes.fromhex(encoded))
    assert first & 0xfe0e == 0x940e
    assert 2*(((first & 0x1f0) << 13) | ((first & 1) << 16) | second) == int(result['sqrtAddress'], 16)
    for key in ('sqrtFunctionBytes', 'ownCycles', 'stackIncludingEntryPc'):
        assert type(result.get(key)) is int and result[key] > 0, ('geometry root witness', key)
    assert re.fullmatch(r'[0-9a-f]{64}', result.get('sqrtFunctionSha256', ''))
    return dict(result, sourceArchiveSha256=witness['archiveSha256'], g1ArchiveSha256=document['archiveSha256'],
                identityBasis='same tested commit, whole ELF SHA256 and authenticated ELF/HEX/instruction bytes')


def continuation_rate(next_nominal, previous_nominal, previous_actual):
    """Independent integer fraction, including full-rate saturation."""
    if not previous_actual or not previous_nominal:
        return 0
    return (next_nominal if previous_actual >= previous_nominal else
            next_nominal*previous_actual//previous_nominal)


def x_pair_expectation(oracle, previous_count, next_count):
    """One-step X pair: common physical speed, then independent integer rates.

    High/high uses the retained rate-676 feasibility proof. Otherwise both
    endpoints are below that rest envelope, so junction-reference.h's general
    energy test returns the requested speed unchanged. No second cap search or
    observed geometry/profile values are needed.
    """
    from g1_stream_linked import f32
    mm = oracle['mm'][0]
    square = Fraction.from_float(f32(mm*mm))
    lo, hi = oracle['pacing']['geometryBits']
    upper = [struct.unpack('<f', struct.pack('<I', b))[0] for b in range(lo, hi+1)
             if b%256 == 0]
    upper = [x for x in upper if Fraction.from_float(x)**2 >= square]
    assert len(upper) == 20
    counts = (previous_count, next_count)
    maxima = [oracle['pacing']['x'][q]['maximum'] for q in counts]
    geometry = [[mm] if q < 10 else upper for q in counts]
    endpoints = set()
    for old in geometry[0]:
        for new in geometry[1]:
            # Identical one-step inputs in the same branch share one result.
            if (previous_count < 10) == (next_count < 10) and old != new:
                continue
            full = [f32(d*m) for d,m in zip((old,new), maxima)]
            inverse = [f32(1/x) for x in full]
            requested = min(full)
            components = [f32(f32(mm*m)*inv) for m,inv in zip(maxima, inverse)]
            jump = abs(f32(components[1]-components[0]))
            budget = f32(13.-f32(3.*f32(oracle['mm'][0]+oracle['mm'][1])))
            assert 0 <= f32(requested*jump) < 1 < budget
            if min(counts) >= 10:
                assert maxima == [MX, MX] and old == new
                rates = (JOIN, JOIN)  # Existing greatest-admissible-float proof.
            else:
                rates = tuple(min(m, int(f32(m*f32(requested*inv)))) for m,inv in zip(maxima, inverse))
                assert all(0 < r <= JOIN and r*r <= 2*AX for r in rates)
            endpoints.add(rates)
    assert len(endpoints) == 1, ('ambiguous independent junction', counts, endpoints)
    exit_rate, entry_rate = endpoints.pop()
    # The first one-slot terminal cap is reachable exactly from zero. Its
    # attained root transfers by the ratio contract, not by min(old,new).
    old_actual = math.isqrt(exit_rate*exit_rate)
    new_actual = continuation_rate(entry_rate, exit_rate, old_actual)
    assert new_actual == entry_rate and new_actual*new_actual <= 2*AX
    periods = [(32000000+r-1)//r for r in (old_actual, new_actual)]
    return dict(counts=list(counts), maxima=maxima, exitRate=exit_rate, entryRate=entry_rate,
                nominalConsumedPeriods=periods, upperGeometryCandidates=len(upper))


def _verify_single_lookahead_admissions(row, order):
    """Use the executed IRQ-protected count load, separately from pacing.

    Call-entry occupancy can change before CLI. The read records the existing
    LDS result once and ties it to the linked threshold gate. Missing records
    in a new producer cannot be interpreted as a stationary boundary.
    """
    kind = 'MotionPlanner::updateLookahead('
    planner = row['actualPlanner']
    calls = [c for c in planner.get('completedCalls', []) if c['kind'] == kind]
    foreground = row.get('actualForeground', {})
    groups = {name: values for name, values in foreground.get('completedCalls', {}).items()
              if name.startswith(kind)}
    present = any('lookaheadCountRead' in c for c in calls) or any(
        'lookaheadCountRead' in c.get('planner', {}) for values in groups.values() for c in values)
    assert present, 'historical single-read schema requires its actual reads'
    assert [c['line'] for c in calls] == order, 'complete Lookahead count-read coverage'
    assert len(groups) == 1, 'one linked Lookahead foreground group'
    name, = groups
    assert [c['planner']['line'] for c in groups[name]] == order
    events = planner['countEvents']
    stamps = [e['cycle'] for e in events]
    assert stamps and stamps == sorted(set(stamps)) and stamps[0] == 0
    assert all(type(e['count']) is int and 0 <= e['count'] <= HISTORICAL_CAPACITY for e in events)
    bases = {int(g['publication']['address'], 16)-g['slot']*pl.SLOT_SIZE
             for g in planner['generations']}
    assert len(bases) == 1
    base, = bases
    result, binding = {}, None
    for call, raw in zip(calls, groups[name]):
        g = call['line']
        assert call['callerRestored'] is True
        assert (call['start'], call['end']) == (raw['start'], raw['end'])
        assert {k:v for k,v in call.items() if k not in (
            'start','end','callerRestored','ownBodyCycles','inclusiveBodyCycles')} == raw['planner']
        assert 'lookaheadCountRead' in call, ('missing executed Lookahead count read', g)
        sample = call['lookaheadCountRead']
        current = queue_witness.validate_legacy_lookahead_guard_binding(sample['binding'])
        if binding is None:
            binding = current
        assert current == binding and binding['function'] == name
        assert sample['pc'] == binding['readPc']
        assert sample['address'] == binding['countAddress'] == base+HISTORICAL_CAPACITY*pl.SLOT_SIZE+4
        assert sample['interruptsEnabled'] is False
        assert type(sample['cycle']) is int and call['start'] < sample['cycle'] < call['end']
        assert type(sample['value']) is int and 0 <= sample['value'] <= HISTORICAL_CAPACITY
        assert events[bisect_right(stamps, call['start'])-1]['count'] == call['countAtEntry']
        assert events[bisect_right(stamps, sample['cycle'])-1]['count'] == sample['value'], ('actual guard count', g)
        assert not any(i['start'] <= sample['cycle'] < i['end'] for i in row['irqSpans'])
        assert any(a <= sample['cycle'] < b for a,b in foreground['foregroundSlices'])
        assert any(a <= sample['cycle'] < b for a,b in foreground['observedIclearIntervals'])
        result[g] = dict(sample, callStart=call['start'], callEnd=call['end'])
    return result


def verify_lookahead_admissions(row, order, required=False, schema=None, *, host_publication=False):
    """Current captures require both bound sites and the executed commit gate.

    Historical formats are selected explicitly by their authenticated producer
    and source identity at the document boundary. Missing current metadata is
    never permission to fall back to a stationary or historical interpretation.
    """
    planner = row['actualPlanner']
    schema = schema or planner.get('lookaheadSchema')
    assert schema in LOOKAHEAD_SCHEMAS, 'missing or unknown Lookahead protocol schema'
    if 'lookaheadSchema' in planner:
        assert planner['lookaheadSchema'] == schema
    calls = [c for c in planner.get('completedCalls', [])
             if c['kind'] == 'MotionPlanner::updateLookahead(']
    foreground = row.get('actualForeground', {})
    groups = {name: values for name, values in foreground.get('completedCalls', {}).items()
              if name.startswith('MotionPlanner::updateLookahead(')}
    raw_calls = [c.get('planner', {}) for values in groups.values() for c in values]
    if schema != queue_witness.LOOKAHEAD_SCHEMA:
        assert not required, 'current qualification requires the two-guard schema'
        assert all('lookahead' not in c for c in calls + raw_calls), 'current records in historical schema'
        if schema == LEGACY_SINGLE_READ_SCHEMA:
            return _verify_single_lookahead_admissions(row, order)
        assert all('lookaheadCountRead' not in c for c in calls + raw_calls)
        return None
    assert planner.get('lookaheadSchema') == queue_witness.LOOKAHEAD_SCHEMA
    assert all('lookaheadCountRead' not in c for c in calls + raw_calls), 'single-read record in current schema'
    assert [c['line'] for c in calls] == order, 'complete Lookahead two-guard coverage'
    assert len(groups) == 1, 'one linked Lookahead foreground group'
    name, = groups
    assert [c['planner']['line'] for c in groups[name]] == order
    events = planner['countEvents']
    stamps = [e['cycle'] for e in events]
    assert stamps and stamps == sorted(set(stamps)) and stamps[0] == 0
    assert all(type(e['count']) is int and 0 <= e['count'] <= pl.QUEUE_CAPACITY for e in events)
    count_at = lambda cycle: events[bisect_right(stamps, cycle)-1]['count']
    states = {s['generation']: s for s in planner['generations']}
    generations = list(states)
    assert all(0 <= s['slot'] < pl.QUEUE_CAPACITY for s in states.values())
    bases = {int(s['publication']['address'], 16)-s['slot']*pl.SLOT_SIZE for s in states.values()}
    assert len(bases) == 1
    base, = bases
    result, common_bindings, transactions = {}, None, []

    def foreground_point(cycle):
        assert not any(i['start'] <= cycle < i['end'] for i in row['irqSpans'])
        assert any(a <= cycle < b for a, b in foreground['foregroundSlices'])

    for call, raw in zip(calls, groups[name]):
        g = call['line']
        assert call['callerRestored'] is True
        assert (call['start'], call['end']) == (raw['start'], raw['end'])
        assert {k:v for k,v in call.items() if k not in (
            'start','end','callerRestored','ownBodyCycles','inclusiveBodyCycles')} == raw['planner']
        assert 0 <= call['writeAtEntry'] < pl.QUEUE_CAPACITY
        assert 'lookahead' in call, ('missing two-guard record', g)
        record = call['lookahead']
        assert record['schema'] == schema
        bindings = record['bindings']
        assert set(bindings) == set(queue_witness.LOOKAHEAD_PHASES)
        for phase in queue_witness.LOOKAHEAD_PHASES:
            binding = queue_witness.validate_lookahead_guard_binding(bindings[phase])
            assert binding['phase'] == phase and binding['function'] == name
            assert binding['countAddress'] == base+pl.QUEUE_METADATA+4
        selection_binding, commit_binding = (bindings[p] for p in queue_witness.LOOKAHEAD_PHASES)
        assert selection_binding['readPc'] < commit_binding['readPc']
        assert all(selection_binding[k] == commit_binding[k] for k in ('function','start','bytes','countAddress'))
        if common_bindings is None:
            common_bindings = bindings
        assert bindings == common_bindings
        assert count_at(call['start']) == call['countAtEntry']
        previous_cycle, previous_count = call['start'], call['countAtEntry']
        for phase in queue_witness.LOOKAHEAD_PHASES:
            sample = record[phase]
            if sample is None:
                assert phase == 'commit'
                continue
            binding = bindings[phase]
            assert sample['binding'] == binding
            assert sample['pc'] == binding['readPc'] and sample['address'] == binding['countAddress']
            assert sample['interruptsEnabled'] is False
            assert type(sample['cycle']) is int and previous_cycle < sample['cycle'] < call['end']
            assert type(sample['value']) is int and 0 <= sample['value'] <= previous_count
            assert count_at(sample['cycle']) == sample['value'], ('actual guard count', g, phase)
            foreground_point(sample['cycle'])
            assert any(a <= sample['cycle'] < b for a, b in foreground['observedIclearIntervals'])
            previous_cycle, previous_count = sample['cycle'], sample['value']
        within = [e for e in events if call['start'] < e['cycle'] < call['end']]
        assert all(e['kind'] == 'retire' for e in within), 'another producer inside Lookahead'
        counts = [call['countAtEntry']]+[e['count'] for e in within]
        assert all(b == a-1 for a, b in zip(counts, counts[1:])), 'only single-slot retirement inside Lookahead'
        candidate = record['candidate']
        if candidate is not None:
            target = candidate['generation']
            assert target == generations[generations.index(g)-1]
            state = states[target]
            first_cycle = record['selection']['cycle']
            assert state['publicationCycle'] < first_cycle < state['activationCycle']
            assert candidate['snapshot']['slot'] == state['slot'] == (call['writeAtEntry']-1) % pl.QUEUE_CAPACITY
            expected_before = state['publication']
            for transaction in planner['oldTailTransactions']:
                if transaction['generation'] == target and transaction['end'] < first_cycle:
                    expected_before = transaction['after']
            assert candidate['snapshot'] == expected_before
            activation = state['activationCycle']
            assert record['tailActivatedDuringCall'] is (first_cycle < activation < call['end'])
            second = record['commit']
            assert record['tailActivatedBeforeCommit'] is (
                second is not None and first_cycle < activation < second['cycle'])
        else:
            assert record['tailAfter'] is None
            assert record['tailActivatedDuringCall'] is record['tailActivatedBeforeCommit'] is False
        newest = record['newestAfter']
        if host_publication:
            # In this explicitly selected, nonrepeat host domain, HOST is
            # added after the two-guard pair returns, before publication.
            assert not newest['joinFlags'] & 128
            newest = dict(newest, joinFlags=newest['joinFlags'] | 128)
        assert newest == states[g]['publication']
        assert record['newestBefore']['slot'] == call['writeAtEntry'] == states[g]['slot']
        outcome = queue_witness.lookahead_outcome(record)
        assert record['outcome'] == outcome
        transaction = record['publication']
        if transaction is not None:
            assert transaction['line'] == g
            assert call['start'] < transaction['start'] < transaction['end'] < call['end']
            assert transaction['end'] < states[transaction['generation']]['activationCycle']
            queue_witness.validate_tail_publication(transaction, record, foreground['observedIclearIntervals'])
            for store in transaction['stores']:
                foreground_point(store['cycle'])
                assert count_at(store['cycle']) == transaction['countAtCommit']
            transactions.append(transaction)
        result[g] = dict(**outcome, selection=record['selection'], commit=record['commit'],
                         callStart=call['start'], callEnd=call['end'], record=record)
    assert transactions == planner['oldTailTransactions'], 'complete successful endpoint publication census'
    return result


def verify_x_junctions(row, oracle, pacing, require_admission=False, lookahead_schema=None):
    """All 24 X consumed periods and state chains; no added energy witness."""
    from advance_arrival import fixed_profile_slots
    expected = {s['line']:s for s in oracle['expected'] if s['primarySteps']}
    order = list(expected)
    xs = [g for g,s in expected.items() if s['primaryAxis'] == 0]
    assert tuple(xs) == X_GENERATIONS
    pairs = [(a,b) for a,b in zip(order, order[1:]) if a in xs and b in xs]
    assert len(pairs) == 11 and set(xs)-{g for pair in pairs for g in pair} == {2,94}
    planner = row['actualPlanner']
    def census(records, ids, label):
        assert [r['generation'] for r in records] == ids, ('complete generation census', label)
        return {r['generation']:r for r in records}
    states = census(planner['generations'], [-3,-2,-1]+order, 'states')
    pubs = census(planner['publications'], order, 'publications')
    acts = census(planner['activations'], [-3,-2,-1]+order, 'activations')
    rets = census(planner['retirements'], [-3,-2,-1]+order, 'retirements')
    selections = census(planner['pointerSelections'], [-3,-2,-1]+order, 'pointer selections')
    periods = unique_generations(row['armedPrimaryPeriods'], order, 'consumed periods')
    maxima = census(pacing['checkedMaxima'], order, 'independent maxima')
    events = planner['countEvents']
    stamps = [e['cycle'] for e in events]
    assert stamps == sorted(set(stamps)) and stamps[0] == 0
    schema = lookahead_schema or planner.get('lookaheadSchema')
    capacity = capacity_for_schema(schema)
    assert all(0 < e['count'] <= capacity for e in events[:-1]), 'queue empty before terminal generation'
    assert events[-1] == dict(cycle=states[94]['retirementCycle'], count=0, kind='retire')
    tails = planner['oldTailTransactions']
    admissions = verify_lookahead_admissions(row, order, required=require_admission, schema=schema)
    current = schema == queue_witness.LOOKAHEAD_SCHEMA
    expected_tails = [(a,b) for a,b in zip(order, order[1:])
                      if (admissions[b]['admitted'] if current else admissions is None or admissions[b]['value'] >= 3)]
    assert [(t['generation'],t['line']) for t in tails] == expected_tails, 'complete admitted tail chain'
    if admissions is not None:
        for t in tails:
            admission = admissions[t['line']]
            if current:
                assert admission['commit']['cycle'] == t['start'] < t['end'] < admission['callEnd']
                assert t['countAtCommit'] == admission['commit']['value'] >= 3
            else:
                assert admission['cycle'] < t['start'] < t['end'] < admission['callEnd']
                assert t['countAtAcquire'] == admission['value'], 'guard-to-acquire count changed'
    irqs = [i for i in row['irqSpans'] if i['vector'] == 17 and not i['nested']]
    def irq(cycle):
        return one(irqs, lambda i:i['start'] <= cycle < i['end'])
    profiles, joins, stationary = {}, [], []
    for a,b in pairs:
        admitted = admissions[b]['admitted'] if current else admissions is None or admissions[b]['value'] >= 3
        if admitted:
            result = x_pair_expectation(oracle, maxima[a]['occupancy'], maxima[b]['occupancy'])
        else:
            rest_periods = []
            for g in (a,b):
                rest, _, _, roots = fixed_profile_slots((1,), maxima[g]['independentMaximum'], AX, 0)
                assert roots == [0] and len(rest) == 1
                rest_periods.append(rest[0])
            result = dict(counts=[maxima[g]['occupancy'] for g in (a,b)],
                maxima=[maxima[g]['independentMaximum'] for g in (a,b)], exitRate=0, entryRate=0,
                nominalConsumedPeriods=rest_periods, lookaheadAdmission=admissions[b])
        profiles[a] = (0, result['exitRate'], result['nominalConsumedPeriods'][0])
        profiles[b] = (result['entryRate'], 0, result['nominalConsumedPeriods'][1])
        i = order.index(a)
        previous, following = order[i-1], order[i+2]
        for e in (previous, following):
            assert expected[e]['deltaSigned'] == [0,0,0,1]
            assert states[e]['latest']['startRate'] == states[e]['latest']['endRate'] == 0
        assert states[b]['publicationCycle'] < states[a]['activationCycle']
        assert states[following]['publicationCycle'] < states[a]['activationCycle']
        assert irq(states[previous]['retirementCycle']) != irq(states[a]['activationCycle'])
        assert irq(states[b]['activationCycle']) == irq(selections[b]['cycle'])
        assert (irq(states[a]['retirementCycle']) == irq(states[b]['activationCycle'])) is admitted
        assert states[a]['retirementCycle'] < selections[b]['cycle'] < states[b]['activationCycle']
        assert irq(states[b]['retirementCycle']) != irq(states[following]['activationCycle'])
        (joins if admitted else stationary).append(dict(generations=[a,b], stationaryBarriers=[previous,following], **result))
    for g in (2,94):
        maximum = maxima[g]['independentMaximum']
        rest, _, _, roots = fixed_profile_slots((1,), maximum, AX, 0)
        assert roots == [0]
        profiles[g] = (0,0,rest[0])
    chains = []
    for g in xs:
        state = states[g]
        start, end, period = profiles[g]
        latest = state['publication']
        assert latest['startRate'] == start and latest['endRate'] == 0
        assert latest['joinFlags'] == 13  # ready, fixed start, positive E request
        assert all(pubs[g][k] == v for k,v in latest.items())
        assert pubs[g]['cycle'] == state['publicationCycle'] < state['activationCycle'] == acts[g]['cycle']
        assert state['activationCycle'] < state['retirementCycle'] == rets[g]['cycle']
        last_change = state['publicationCycle']
        for t in [t for t in tails if t['generation'] == g]:
            assert last_change < t['start'] < t['end'] < state['activationCycle'], ('late X tail', g)
            assert t['before'] == latest
            if current:
                assert t['countAtCommit'] >= 3
                assert t['countAtCommit'] == events[bisect_right(stamps,t['start'])-1]['count']
                assert t['countAtCommit'] == events[bisect_right(stamps,t['end'])-1]['count']
            else:
                assert t['countAtAcquire'] >= 3 and t['countAtRelease'] >= 2
                assert t['countAtAcquire'] == events[bisect_right(stamps,t['start'])-1]['count']
                assert t['countAtRelease'] == events[bisect_right(stamps,t['end'])-1]['count']
                assert t['becameFollowing'] is False
            assert set(t['after']) == set(latest)
            assert all(t['after'][k] == v for k,v in latest.items() if k not in ('endRate','joinFlags'))
            latest, last_change = t['after'], t['end']
        assert latest == state['latest'] and all(acts[g][k] == v for k,v in latest.items())
        assert latest['startRate'] == start and latest['endRate'] == end, ('independent X endpoints', g)
        assert latest['joinFlags'] == (15 if end else 13)
        for snapshot in (state['publication'], latest, acts[g]):
            assert snapshot['maximumRate'] == maxima[g]['independentMaximum'] and snapshot['acceleration'] == AX
            assert snapshot['deltaSigned'] == [1,0,0,0] and snapshot['primaryAxis'] == 0
            assert snapshot['remaining'] == 1 and snapshot['task'] == snapshot['flags'] == 0
            assert snapshot['leadGain'] == expected[g]['leadGain'] == 163
            assert snapshot['joinFlags']&(1|4|8) == (1|4|8) and not snapshot['joinFlags']&16
        assert state['consumed'] == 1 and state['nominal'] == [1,0,0,0] and state['physicalXYZ'] == [1,0,0]
        assert periods[g]['period'] == period, ('independent X consumed period', g)
        edges = [e for e in planner['physicalXYZEdges'] if e['generation'] == g]
        assert [(e['axis'],e['value'],e['sign']) for e in edges] == [('X',1,1),('X',0,1)]
        assert edges[0]['cycle'] < edges[1]['cycle'] < state['retirementCycle']
        assert irq(edges[0]['cycle']) == irq(edges[1]['cycle']) == irq(state['retirementCycle'])
        chains.append(dict(generation=g, maximum=maxima[g]['independentMaximum'], entry=start, exit=end,
                           nominalConsumedPeriod=period, lastTailEnd=last_change))
    # First real slot has a declared fixed zero prefix exit. The final slot
    # follows E92, has no successor/tail write, and alone drains the queue.
    assert row['preparedPrefixPeriodsExact'] is True
    assert row['initialPlanner']['preparedPrefixRates'] == dict(
        maximum=5000, joins=[0,1000,1000,0], segmentSlots=[144]*3, acceleration=AX)
    prefix = states[-1]
    assert prefix['publication'] == prefix['latest']
    assert all(acts[-1][k] == v for k,v in prefix['latest'].items())
    assert prefix['latest']['startRate'] == 1000 and prefix['latest']['endRate'] == 0
    assert prefix['latest']['joinFlags'] == 7
    for a,b in ((-1,2),(2,4),(92,94)):
        assert states[a]['retirementCycle'] < states[b]['activationCycle']
        assert irq(states[a]['retirementCycle']) != irq(states[b]['activationCycle'])
    assert states[2]['publicationCycle'] < prefix['activationCycle']
    assert states[94]['publicationCycle'] < states[92]['activationCycle']
    assert rets[94]['countAfter'] == 0
    assert len(joins)+len(stationary) == len(pairs) == 11
    return dict(checkedGenerations=xs, chains=chains, joins=joins, stationaryPairs=stationary,
                adjacentXPairsChecked=len(pairs), sameTimer1HandoffCheckedJoins=len(joins),
                lookaheadCountReadsChecked=0 if admissions is None else (
                    len(admissions)+sum(a['commit'] is not None for a in admissions.values()) if current else len(admissions)),
                lookaheadSchema=schema,
                prefixFixedExitChecked=True, terminalDrainChecked=True,
                fullCaseExactPeriodProof=False, armToTimerDeadlineBoundaryObserved=False)


def one_slot_energy_expectation(maximum, acceleration, entry, exit_rate, period):
    """Exact terminal cap for one independently stoppable, already proved slot."""
    assert 0 <= entry <= maximum and 0 <= exit_rate <= maximum
    assert entry*entry <= 2*acceleration and exit_rate*exit_rate <= 2*acceleration
    assert type(period) is int and period > 0
    horizon = (maximum*maximum+2*acceleration-1)//(2*acceleration)
    return dict(entryRate=entry, exitEnergy=exit_rate*exit_rate,
        clock=dict(ticks=exit_rate*exit_rate, steps=horizon, peak=exit_rate, epochs=0), period=period,
        profile=dict(startRate=entry, endRate=exit_rate, maximumRate=maximum, acceleration=acceleration))


def energy_expectations(oracle):
    """Fixed one-slot boundaries from the retained independent derivation.

    This is not a second recurrence/period planner. The terminal exit cap fixes
    the first X energy at JOIN**2 and the second at zero. All periods already
    come from declared_oracle, never observed profile or executor state.
    """
    d=oracle['derivation']; join=d['join']; maximum=d['xMaximum']; acceleration=d['xAcceleration']
    assert join==676 and join*join<=2*acceleration<(join+1)**2
    assert d['xBoundaryRoots']==[join,0]
    result={}
    for _,a,b,e in BLOCKS:
        for g,start,end,energy,root,mx,acc,period in (
            (a,0,join,join*join,join,maximum,acceleration,oracle['periods'][0]),
            (b,join,0,0,0,maximum,acceleration,oracle['periods'][1]),
            (e,0,0,0,0,oracle['eMaximum'],oracle['eAcceleration'],oracle['ePeriod'])):
            horizon=(mx*mx+2*acc-1)//(2*acc)
            assert horizon==(3 if g==e else 6)
            result[g]=one_slot_energy_expectation(mx,acc,start,end,period)
            assert result[g]['clock']==dict(ticks=energy,steps=horizon,peak=root,epochs=0)
    return result


def full_energy_expectations(oracle, nominal):
    """Reuse independent nominal outputs, never observed profile/clock fields.

    A full-rate one-step pair reaches the first terminal cap exactly. Its
    independently derived successor entry follows the same continuation
    fraction. The stored terminal root is distinct from a rest denominator.
    """
    order = [s['line'] for s in oracle['expected'] if s['primarySteps']]
    assert nominal.get('checkedNewGenerations') == 36
    assert nominal.get('checkedNominalPeriodGenerations') == order
    assert 'geometryRootWitness' in nominal, 'all36 energy requires the explicit same-image root witness'
    xscope = nominal['xJunctionScope']
    assert xscope['checkedGenerations'] == list(X_GENERATIONS)
    expected = {}
    for x in xscope['chains']:
        g = x['generation']
        assert g in X_GENERATIONS and g not in expected
        expected[g] = one_slot_energy_expectation(x['maximum'], AX, x['entry'], x['exit'], x['nominalConsumedPeriod'])
    for e in nominal['preparationScope']['eOnlyRestPeriods']:
        g = e['generation']
        assert g not in expected and e['entry'] == e['exit'] == 0
        expected[g] = one_slot_energy_expectation(e['maximum'], e['acceleration'], 0, 0, e['nominalConsumedPeriod'])
    assert set(expected) == set(order) and len(order) == 36
    blocks, covered = [], []
    for pair in xscope['joins']:
        a,b = pair['generations']
        previous,following = pair['stationaryBarriers']
        assert order[order.index(a)-1:order.index(a)+3] == [previous,a,b,following]
        assert expected[b]['entryRate'] == continuation_rate(expected[b]['profile']['startRate'],
            expected[a]['profile']['endRate'], expected[a]['clock']['peak'])
        assert expected[a]['profile']['endRate'] > 0 and expected[b]['entryRate'] > 0
        blocks.append((previous,a,b,following))
        covered.append((a,b))
    for pair in xscope.get('stationaryPairs', []):
        a,b = pair['generations']
        previous,following = pair['stationaryBarriers']
        assert order[order.index(a)-1:order.index(a)+3] == [previous,a,b,following]
        assert pair['exitRate'] == pair['entryRate'] == 0
        assert all(expected[g]['profile']['startRate'] == expected[g]['profile']['endRate'] == 0 for g in (a,b))
        assert pair['nominalConsumedPeriods'] == [expected[g]['period'] for g in (a,b)]
        covered.append((a,b))
    declared_pairs = [(a,b) for a,b in zip(order, order[1:]) if a in X_GENERATIONS and b in X_GENERATIONS]
    assert len(covered) == len(set(covered)) == 11 and set(covered) == set(declared_pairs), 'complete disjoint adjacent X coverage'
    assert xscope.get('adjacentXPairsChecked', 11) == 11
    legacy = energy_expectations(oracle)
    assert {g:expected[g] for g in legacy} == legacy, 'legacy energy expectations changed'
    return {g:expected[g] for g in order}, tuple(blocks)


def verify_energy_scope(row, oracle, nominal):
    """Dispatch known record scopes after nominal and root verification.

    Legacy12 remains usable without a new root witness. A present full36
    record set must have the complete independent premise; never downgrade it.
    """
    # Keep this verifier's module, loaded before declared_oracle adds the
    # explicitly supplied historical producer root to sys.path.
    SELECTED = energy_witness.SELECTED
    verify_boundaries = energy_witness.verify_boundaries
    selected = row['newGenerationEnergyBoundaries']['selectedGenerations']
    if selected == list(SELECTED):
        return verify_boundaries(row, energy_expectations(oracle))
    order = [s['line'] for s in oracle['expected'] if s['primarySteps']]
    assert selected == order and len(order) == 36, 'unknown or partial energy generation selection'
    assert nominal.get('checkedNewGenerations') == 36 and 'geometryRootWitness' in nominal, (
        'all36 energy requires explicit same-image root witness and complete independent36 nominal proof')
    expected, blocks = full_energy_expectations(oracle, nominal)
    checked = verify_boundaries(row, expected, selected=order, x_selected=X_GENERATIONS, blocks=blocks)
    checked['stationaryAdjacentXPairsChecked'] = len(nominal['xJunctionScope'].get('stationaryPairs', []))
    legacy_row = energy_witness.project_boundaries(row)
    checked['legacySubset'] = verify_boundaries(legacy_row, energy_expectations(oracle))
    checked['legacyProjectionSha256'] = hashlib.sha256(json.dumps(
        legacy_row['newGenerationEnergyBoundaries'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return checked


def review_timer_source(root, *, grid=False):
    """The finite request/guard/rest equations require this source contract."""
    expected = {
        'HAL.cpp':'9f6dbb1c5eacfcd7a54019a8b935eb3d48b6293d692bbc4514f8e846c8dc55f5',
        'CompareDeadline.h':'0247bb334547d9bb8ef1b503d27719083969fd84747822b74bca23fa67585b69',
        'StepExecutor.cpp':('586275ced9a3742f50efe35fdf5544a859616646b5629a654ca28ea2c505f096' if grid else
                            'e9b6065dd4c8fbc4cd0d6d0ca6ffe62fc03437b9001316cef363f40684bfcfb2'),
        'StepExecutor.h':'b6f26c0162e2b67a1acd10fbeee85cb2ad8ac5106f9efd58d9bd105fd3994973',
    }
    if grid and cu062(root):
        expected.update({
            'HAL.cpp': CU062_HAL,
            'StepExecutor.h':'9371beb996302375ece1d0eb7057d823d459ebe98e56b5f62c097c36b4830c49',
            'StepExecutor.cpp':'a74b79d03c29d9a8be5babb36ab344d3f2a8b070a1bed11f91def053c5e45ade',
            'PrintJob.h':'c624c8940fb125c6a29af12f6ccdacfaa55eea70a804d88d7fe7c5f3ee1dbec6',
            'DigitCompensation.h':'879b22bb89fd2542b4d440c6bbee2ca479ee8c0e855495d1f1206dc6ce3ebc51',
        })
    for name, sha in expected.items():
        text = re.sub(r'^#line .*\n', '', (root/'Repetier'/name).read_text(), flags=re.M)
        assert hashlib.sha256(text.encode()).hexdigest() == sha, ('timer source contract changed', name)
    return expected


def load_timer_image(document, root, evidence, archive, *, grid=False, shared=False, clock=False):
    """Reuse the producer's static image authenticator; never create a CPU."""
    import g1_stream_linked as producer
    assert digest(producer.__file__) == document['observerSourceSha256']['g1_stream_linked.py']
    assert digest(archive) == document['archiveSha256'], 'timer requires the exact report archive'
    board = document['rows'][0]['board']
    _, image, summary, _, _, provenance = producer.load_inputs(evidence, archive, board)
    assert summary == json.loads((evidence/'summary.json').read_text())
    assert summary['sha'] == document['testedMerge'] and provenance == document['imageAuthentication']
    assert provenance['elfSha256'] == document['elfSha256']
    source_review = review_timer_source(root, grid=grid)
    staged = {}
    with ZipFile(archive) as bundle:
        for name, sha in source_review.items():
            member = board+'/build/sketch/'+name
            raw = bundle.read(member)
            normalized = re.sub(br'^#line .*\n', b'', raw, flags=re.M)
            assert hashlib.sha256(normalized).hexdigest() == sha, ('timer archive source differs', member)
            staged[name] = dict(member=member, bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(), normalizedSourceSha256=sha)
    layout = energy_witness.timer_commit_layout(image)
    if clock:
        from g1_eight_step import clock_layout
        layout['millis'] = clock_layout(image)
    assert set(layout['accesses']) <= image._helperAuthenticatedCode
    assert {c['callPc'] for c in layout['returnCalls'].values()} <= image._helperAuthenticatedCode
    if grid:
        # Source-pinned suffix owner, instruction bytes authenticated with
        # the same ELF/HEX/disassembly as the Timer1 accesses. The recorded
        # address is checked independently by the transaction consumer.
        name, = [n for n in image.symbols if n.startswith('MoveQueue::extendLookahead(') and image.sizes[n]]
        start, size = image.symbols[name], image.sizes[name]
        sites = {pc: bytes(image.flash[pc:pc+width]).hex()
                 for pc,(width,op,_,_) in image.code.items()
                 if start <= pc < start+size and op in ('st','std','sts')}
        assert sites and set(sites) <= image._helperAuthenticatedCode
        layout['gridPublication'] = dict(function=name, start=start, size=size, storePcs=sites)
    if shared:
        assert grid
        # All store sites are derived from authenticated instructions, not
        # addresses claimed in the capture. Repeat can be inlined by LTO.
        pair, = [n for n in image.symbols if n.startswith('MotionPlanner::updateLookahead(') and image.sizes[n]]
        layout['pairPublication'] = queue_witness.lookahead_guard_layout(image,pair)
        names=[n for n in image.symbols if n.startswith('MoveQueue::storeRepeat(') and image.sizes[n]]
        if not names:
            names=[n for n in image.symbols if n.startswith('PrintLine::prepareQueueMove(') and image.sizes[n]]
        repeat,=names
        start,size=image.symbols[repeat],image.sizes[repeat]
        count=image.addr('PrintLine::queue')+pl.QUEUE_COUNT
        gates=[pc for pc,(width,op,args,_) in image.code.items()
               if start+2<=pc<start+size-8 and width==4 and op=='lds'
               and int(args[1],0)==count and image.code.get(pc-2,(0,''))[1]=='cli'
               and image.code.get(pc+4,(0,''))[1]=='cpi'
               and image.code[pc+4][2][0]==args[0] and int(image.code[pc+4][2][1],0)==3]
        gate,=gates
        assert image.code[gate+6][1] in ('brcs','brcc')
        pcs={pc:bytes(image.flash[pc:pc+width]).hex()
             for pc,(width,op,_,_) in image.code.items()
             if start<=pc<start+size and op in ('st','std','sts')}
        assert set(pcs)|{gate-2,gate,gate+4,gate+6} <= image._helperAuthenticatedCode
        layout['repeatPublication']=dict(function=repeat,start=start,size=size,guardPc=gate,
                                         guardBytes=bytes(image.flash[gate-2:gate+8]).hex(),storePcs=pcs)
    if shared and clock and document['rows'][0]['case'] in producer.XE:
        name='Printer::finishPrintStop()'
        start=image.symbols[name]
        pc,=[p for p,(_,op,args,_) in image.code.items()
             if start<=p<start+image.sizes[name] and op=='sts'
             and int(args[0],0)==image.addr('Printer::printJob')]
        assert pc in image._helperAuthenticatedCode
        layout['printStopDrainPc']=pc
        if document['rows'][0]['case'] in producer.FLOW:
            ranges = {}
            for tag,token in (('reset','ExtrusionOutput::resetClock()'),
                              ('discard','PrintLine::discardQueuedMoves()'),
                              ('digit','updateDigitCompensation(int)')):
                symbol, = [k for k in image.symbols if k.startswith(token) and image.sizes[k]]
                start=image.symbols[symbol]
                ranges[tag]=[start,start+image.sizes[symbol]]
            layout['flowBounds']=dict(ranges=ranges,
                queue=image.addr('PrintLine::queue')+image.sizes['PrintLine::queue']-5,
                wait=image.addr('stepperWait'))

    binding = dict(testedMerge=document['testedMerge'], archiveSha256=document['archiveSha256'],
        elfSha256=document['elfSha256'], imageAuthentication=provenance,
        sourceSha256=source_review, archiveSourceBindings=staged,
        layoutSha256=hashlib.sha256(json.dumps(layout, sort_keys=True, separators=(',', ':')).encode()).hexdigest())
    return dict(layout=layout, binding=binding)


def verify(document, oracle, root, geometry_root_witness=None, timer_image=None, require_timer=False):
    lookahead_schema = authenticated_lookahead_schema(document, root)
    current_lookahead = lookahead_schema == queue_witness.LOOKAHEAD_SCHEMA
    source_review = review_pacing_source(root, lookahead_schema)
    assert len(document['rows']) == 1
    row = document['rows'][0]
    assert row['case'] == 'xe-quarter-96' and row['board'] in BOARDS
    assert row['inputs'] == CASE
    assert row['newGenerationExactPeriodProof'] is False
    assert document['imageAuthentication']['elfSha256'] == document['elfSha256']
    assert document['imageAuthentication']['elfTextMatchesHex'] is True
    # A changed observer needs explicit review, not a silent report reuse.
    for name,sha in document['observerSourceSha256'].items():
        assert digest(root/'tools/task0032'/name) == sha, ('observer changed', name)
    legacy_queue_observer = document['observerSourceSha256']['g1_queue_witness.py'] == LEGACY_QUEUE_OBSERVER
    if legacy_queue_observer:
        assert all('lookaheadCountRead' not in call for call in row['actualPlanner']['completedCalls']), (
            'legacy producer cannot supply new Lookahead observations')
        assert all('lookaheadCountRead' not in call.get('planner', {})
                   for calls in row['actualForeground']['completedCalls'].values() for call in calls), (
            'legacy producer cannot supply new foreground Lookahead observations')
    initial = row['initialPlanner']
    for key,value in oracle['initial'].items():
        assert initial[key] == value, ('declared initialization', key)
    assert initial['mmPerStep'] == oracle['mm']
    assert initial['printAccelerationSteps'] == [AX,AX,128000,oracle['eAcceleration']]
    assert initial['travelAccelerationSteps'] == [AX,AX,128000,oracle['eAcceleration']]
    assert initial['maxFeedrate'][:3] == [150.,150.,9.]
    assert initial['maxFeedrate'][3] > 10
    assert initial['effectiveJerks'][0] == 13.
    assert row['actualCommands']['modalState'] == {
        'Printer::gcodeModes':'0000','Printer::feedrate':'00002041',
        'Printer::feedrateMultiply':'6400'}
    manifest = oracle['manifest']
    expected = {r['line']:r for r in oracle['expected']}
    assert row['inputFrameSha256'] == hashlib.sha256(b''.join(manifest.frames)).hexdigest()
    assert row['actualCommands']['manifest'] == [dict(line=e.line,fields=dict(e.fields),frameHex=e.frame.hex()) for e in manifest.entries]
    planner = row['actualPlanner']
    generations = {g['generation']:g for g in planner['generations']}
    order = [g for g in generations if g>0]
    assert order == [g for g,s in expected.items() if s['primarySteps']]
    assert len(order) == 36
    admissions = verify_lookahead_admissions(row, order, required=current_lookahead, schema=lookahead_schema)
    for g in order:
        assert generations[g]['expected'] == expected[g]
    periods = row['armedPrimaryPeriods']
    assert [p['generation'] for p in periods] == [g['generation'] for g in planner['generations'] for _ in range(g['expected']['primarySteps'])]
    events = planner['countEvents']
    assert all(a['cycle'] < b['cycle'] for a,b in zip(events,events[1:]))
    stamps = [e['cycle'] for e in events]
    irqs = [i for i in row['irqSpans'] if i['vector']==17 and not i['nested']]
    def irq(cycle):
        return one(irqs,lambda i:i['start']<=cycle<i['end'])
    def prepare_count(g):
        call = one(planner['completedCalls'],lambda c:c['line']==g and c['kind']=='PrintLine::prepareQueueMove(')
        checked = one(planner['completedCalls'],lambda c:c['line']==g and c['kind']=='MotionPlanner::prepareCheckedMove(')
        geometry = one(planner['completedCalls'],lambda c:c['line']==g and c['kind']=='PrintLine::setSegmentGeometry(')
        assert call['start'] < geometry['start'] < geometry['end'] < checked['start'] < checked['end'] < generations[g]['publicationCycle'] < call['end']
        before = events[bisect_right(stamps,call['start'])-1]['count']
        assert before == call['countAtEntry']
        counts = [before]+[e['count'] for e in events if call['start']<=e['cycle']<=call['end']]
        assert min(counts)>=10, ('pacing premise',g,counts)
        return min(counts)
    def profile(g,axis,start,end,period):
        state = generations[g]
        spec = expected[g]
        delta = [0,0,0,0];delta[axis]=1
        assert spec['deltaSigned']==delta and spec['primarySteps']==1
        assert spec['primaryAxis']==axis and spec['requestedESteps']>0
        assert state['consumed']==1 and state['nominal']==delta and state['physicalXYZ']==delta[:3]
        maximum,acceleration,gain = (MX,AX,163) if axis==0 else (oracle['eMaximum'],oracle['eAcceleration'],0)
        publication = one(planner['publications'],lambda p:p['generation']==g)
        activation = one(planner['activations'],lambda p:p['generation']==g)
        assert publication['cycle']==state['publicationCycle'] < activation['cycle']==state['activationCycle'] < state['retirementCycle']
        assert all(publication[k]==v for k,v in state['publication'].items())
        latest = deepcopy(state['publication'])
        transactions = [t for t in planner['oldTailTransactions'] if t['generation']==g]
        for transaction in transactions:
            assert state['publicationCycle'] < transaction['start'] < transaction['end'] < state['activationCycle']
            assert transaction['before']==latest
            after = transaction['after']
            assert after['startRate']==latest['startRate']
            assert all(after[k]==v for k,v in latest.items() if k not in ('endRate','joinFlags'))
            latest = after
        assert latest == state['latest']
        assert all(activation[k]==v for k,v in latest.items())
        assert state['publication']['endRate']==0
        for snapshot in (state['publication'],latest,activation):
            assert snapshot['maximumRate']==maximum and snapshot['acceleration']==acceleration
            assert snapshot['startRate']==start, ('independent start rate',g,snapshot['startRate'],start)
            assert snapshot['leadGain']==gain
            assert snapshot['deltaSigned']==delta and snapshot['primaryAxis']==axis
            assert snapshot['remaining']==1 and snapshot['task']==0 and snapshot['flags']==0
            assert snapshot['joinFlags']&8 and not snapshot['joinFlags']&16
        assert latest['endRate']==end, ('independent end rate',g,latest['endRate'],end)
        actual = one(periods,lambda p:p['generation']==g)['period']
        assert actual == period, ('consumed-slot period',g,actual,period)
        return prepare_count(g),transactions
    results=[]
    for previous,a,b,following in BLOCKS:
        i=order.index(a)
        assert order[i-1:i+3] == [previous,a,b,following]
        # Both surrounding E-only inputs are stationary compatibility barriers.
        for barrier in (previous,following):
            assert expected[barrier]['deltaSigned']==[0,0,0,1]
            assert generations[barrier]['latest']['startRate']==generations[barrier]['latest']['endRate']==0
        ca,ta=profile(a,0,0,JOIN,oracle['periods'][0])
        cb,tb=profile(b,0,JOIN,0,oracle['periods'][1])
        ce,te=profile(following,3,0,0,oracle['ePeriod'])
        assert len(ta)==1 and ta[0]['line']==b and ta[0]['after']['endRate']==JOIN
        if current_lookahead:
            assert admissions[b]['admitted'] and not admissions[following]['admitted']
            assert not tb, 'an incompatible barrier performs no endpoint publication'
        else:
            assert len(tb)==1 and tb[0]['line']==following and tb[0]['after']['endRate']==0
        assert generations[b]['publicationCycle'] < generations[a]['activationCycle']
        assert generations[following]['publicationCycle'] < generations[a]['activationCycle']
        assert irq(generations[previous]['retirementCycle']) != irq(generations[a]['activationCycle'])
        handoff=irq(generations[a]['retirementCycle'])
        assert handoff==irq(generations[b]['activationCycle'])
        selection=one(planner['pointerSelections'],lambda s:s['generation']==b)
        assert generations[a]['retirementCycle'] < selection['cycle'] < generations[b]['activationCycle']
        assert handoff==irq(selection['cycle'])
        assert irq(generations[b]['retirementCycle']) != irq(generations[following]['activationCycle'])
        rises=[]
        for g in (a,b):
            edges=[e for e in planner['physicalXYZEdges'] if e['generation']==g]
            assert [e['axis'] for e in edges]==['X','X'] and [e['value'] for e in edges]==[1,0]
            assert all(e['sign']==1 for e in edges)
            assert irq(edges[0]['cycle'])==irq(generations[g]['retirementCycle'])
            rises.append(edges[0]['cycle'])
        cadence=oracle['edgeTiming'](oracle['periods'],rises,MX)
        results.append(dict(generations=[a,b,following],minimumPrepareCounts=[ca,cb,ce],
            periodTicks=oracle['periods']+[oracle['ePeriod']],
            oldTailEndRateTransition=[0,JOIN],tailUpdateEnds=ta[0]['end'],
            firstActivation=generations[a]['activationCycle'],
            handoffIrq=handoff,xRiseCycles=rises,
            physicalGap=rises[1]-rises[0],physicalExcess=rises[1]-rises[0]-oracle['periods'][1],
            cadence=cadence))
    pacing = verify_pacing_and_e_rest(row, oracle, lookahead_schema)
    period_generations = sorted({g for block in BLOCKS for g in block[1:]} |
                                {r['generation'] for r in pacing['eOnlyRestPeriods']})
    assert len(period_generations) == 20
    result=dict(board=row['board'],testedMerge=document['testedMerge'],
        elfSha256=document['elfSha256'],archiveSha256=document['archiveSha256'],
        inputFrameSha256=row['inputFrameSha256'],observerSourceSha256=document['observerSourceSha256'],
        consumedSlotPeriodComparison='PASS',checkedNewGenerations=20,totalNewGenerations=36,
        fixedJunctionSubsetGenerations=12, checkedNominalPeriodGenerations=period_generations,
        preparationScope=pacing, pacingSourceReview=source_review,
        actualPublicationToActivationEndpointChain='PASS',actualSameTimer1Handoff='PASS',
        sameTimer1HandoffCheckedJoins=4,
        armToTimerDeadlineBoundaryObserved=False,fullCaseExactPeriodProof=False,blocks=results)
    if geometry_root_witness is not None:
        assert set(document['observerSourceSha256']) == {
            'g1_stream_linked.py','g1_manifest.py','g1_queue_witness.py','g1_helper_profile.py',
            'g1_activity_witness.py','foreground_fixture.py','g1_energy_witness.py'}
        result['geometryRootWitness'] = review_geometry_root_witness(document, oracle, root, geometry_root_witness)
        result['xJunctionScope'] = verify_x_junctions(row, oracle, pacing,
            require_admission=current_lookahead, lookahead_schema=lookahead_schema)
        result['checkedNominalPeriodGenerations'] = sorted(set(period_generations) | set(X_GENERATIONS))
        assert len(result['checkedNominalPeriodGenerations']) == 36
        result['checkedNewGenerations'] = 36
        result['sameTimer1HandoffCheckedJoins'] = result['xJunctionScope']['sameTimer1HandoffCheckedJoins']
    result['energyBoundaryObserved']=False
    result['energyBoundaryCheckedGenerations']=0
    if 'newGenerationEnergyBoundaries' in row:
        result['energyBoundary']=verify_energy_scope(row,oracle,result)
        result['energyBoundaryObserved']=True
        result['energyBoundaryCheckedGenerations']=len(result['energyBoundary']['selectedGenerations'])
    result['timerCommitObserved'] = False
    result['timerCommitCheckedGenerations'] = 0
    records = row.get('newGenerationEnergyBoundaries', {}).get('records', [])
    has_timer = any('timerCommit' in record for record in records)
    if has_timer or require_timer or timer_image is not None:
        assert records and all('timerCommit' in record for record in records), 'complete Timer1 commit records required'
        assert timer_image is not None, 'Timer1 commit records require an authenticated image'
        assert result['checkedNewGenerations'] == result['energyBoundaryCheckedGenerations'] == 36, (
            'Timer1 commit proof requires independent Nominal36 and Energy36')
        assert all(timer_image['binding'][k] == document[k]
                   for k in ('testedMerge','archiveSha256','elfSha256','imageAuthentication'))
        expected, blocks = full_energy_expectations(oracle, result)
        checked = energy_witness.verify_timer_commits(row, expected, blocks, timer_image['layout'])
        assert checked['selectedGenerations'] == order and checked['nominalTargetsExact'] is True
        result['timerCommitScope'] = dict(checked, imageBinding=timer_image['binding'])
        result['timerCommitObserved'] = True
        result['timerCommitCheckedGenerations'] = len(checked['selectedGenerations'])
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument('reports',nargs='+',type=Path)
    p.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--require-energy-boundaries',action='store_true',
                   help='reject an old report without the additive Timer1 energy observation')
    p.add_argument('--geometry-root-witness',type=Path,
                   help='explicit same-image libc sqrt evidence required for all36 nominal consumed periods')
    p.add_argument('--timer-evidence',type=Path,
                   help='existing authenticated extraction for static Timer1 image binding; no firmware execution')
    p.add_argument('--timer-archive',type=Path,
                   help='exact existing archive named by the G1 report, required with --timer-evidence')
    p.add_argument('--require-timer-commits',action='store_true',
                   help='require the complete finite nominal Arm-to-Timer1-commit proof')
    args=p.parse_args()
    assert (args.timer_evidence is None) == (args.timer_archive is None), 'both Timer1 image inputs required'
    require_timer = args.require_timer_commits or args.timer_archive is not None
    if require_timer:
        assert args.timer_archive is not None and args.geometry_root_witness is not None, (
            'Timer1 proof requires an authenticated archive and explicit geometry root witness')
    root_witness = json.loads(args.geometry_root_witness.read_text()) if args.geometry_root_witness is not None else None
    if args.geometry_root_witness is not None:
        assert isinstance(root_witness, dict), 'explicit geometry root witness must be an object'
    oracles={board:declared_oracle(args.root,board) for board in BOARDS}
    results=[]
    timer_images = {}
    for path in args.reports:
        document=json.loads(path.read_text())
        if args.require_energy_boundaries:
            assert all('newGenerationEnergyBoundaries' in row for row in document['rows']), 'energy boundary observation required'
        board = document['rows'][0]['board']
        timer_image = (load_timer_image(document, args.root, args.timer_evidence, args.timer_archive)
                       if require_timer else None)
        timer_images[board] = timer_image
        result=verify(document,oracles[board],args.root,root_witness,timer_image,require_timer)
        result.update(reportPath=str(path.resolve()),reportSha256=digest(path))
        results.append(result)
    coverage = board_coverage(results)
    # Targeted report controls, never CPU mutations. These preserve original
    # reports and demonstrate that comparison premises are not cosmetic.
    baseline=json.loads(args.reports[0].read_text())
    oracle=oracles[baseline['rows'][0]['board']]
    controls=[]
    def reject(name,mutate):
        changed=deepcopy(baseline);mutate(changed['rows'][0])
        try: verify(changed,oracle,args.root,root_witness,
                    timer_images[baseline['rows'][0]['board']],require_timer)
        except AssertionError as error: controls.append(dict(name=name,rejected=True,reason=str(error)))
        else: raise AssertionError(('negative control accepted',name))
    reject('wrong_consumed_period',lambda r:one(r['armedPrimaryPeriods'],lambda x:x['generation']==38).__setitem__('period',47339))
    def coherent_wrong_junction(r):
        planner=r['actualPlanner']
        for g,field in ((38,'endRate'),(42,'startRate')):
            state=one(planner['generations'],lambda x:x['generation']==g)
            state['latest'][field]=675
            one(planner['activations'],lambda x:x['generation']==g)[field]=675
            if field=='startRate':
                state['publication'][field]=675
                one(planner['publications'],lambda x:x['generation']==g)[field]=675
            for t in planner['oldTailTransactions']:
                if t['generation']==g:
                    t['after'][field]=675
                    if field=='startRate':t['before'][field]=675
    reject('coherent_wrong_junction',coherent_wrong_junction)
    reject('late_tail_mutation',lambda r:one(r['actualPlanner']['oldTailTransactions'],lambda x:x['generation']==38).__setitem__('end',10000000))
    def low_count(r):
        c=one(r['actualPlanner']['completedCalls'],lambda x:x['line']==38 and x['kind']=='PrintLine::prepareQueueMove(')
        r['actualPlanner']['countEvents'].append(dict(cycle=c['start']+1,count=9,kind='control'))
        r['actualPlanner']['countEvents'].sort(key=lambda x:x['cycle'])
    reject('pacing_premise_crossed',low_count)
    def change_guard_presence(r, add):
        key = 'lookahead' if r['actualPlanner'].get('lookaheadSchema') == queue_witness.LOOKAHEAD_SCHEMA else 'lookaheadCountRead'
        for call in r['actualPlanner']['completedCalls']:
            if call['kind'] == 'MotionPlanner::updateLookahead(':
                if add:
                    call[key] = {}
                else:
                    call.pop(key, None)
        for name,calls in r['actualForeground']['completedCalls'].items():
            if name.startswith('MotionPlanner::updateLookahead('):
                for call in calls:
                    if add:
                        call['planner'][key] = {}
                    else:
                        call['planner'].pop(key, None)
    if baseline['observerSourceSha256']['g1_queue_witness.py'] == LEGACY_QUEUE_OBSERVER:
        reject('legacy_producer_cannot_gain_read_records', lambda r:change_guard_presence(r, True))
    elif root_witness is not None or baseline['rows'][0]['actualPlanner'].get('lookaheadSchema') == queue_witness.LOOKAHEAD_SCHEMA:
        reject('new_producer_cannot_omit_read_records', lambda r:change_guard_presence(r, False))
    if baseline['rows'][0]['actualPlanner'].get('lookaheadSchema') == queue_witness.LOOKAHEAD_SCHEMA:
        reject('current_schema_cannot_be_removed', lambda r:r['actualPlanner'].pop('lookaheadSchema'))
        reject('current_schema_cannot_be_downgraded', lambda r:r['actualPlanner'].__setitem__(
            'lookaheadSchema', LEGACY_SINGLE_READ_SCHEMA))
    if require_timer:
        reject('partial_timer_records_cannot_fall_back', lambda r:
            r['newGenerationEnergyBoundaries']['records'][0].pop('timerCommit'))
        reject('required_timer_records_cannot_be_omitted', lambda r:
            [record.pop('timerCommit') for record in r['newGenerationEnergyBoundaries']['records']])
    sources=['tools/task0032/advance_arrival.py','tools/task0032/advance_chain_linked.py',
        'tools/task0032/junction-reference.h','tests/task0032-queue-junction.py',
        'Repetier/Motion.cpp','Repetier/MotionPlanner.cpp','Repetier/MotionNumericDomain.h',
        'Repetier/FastRoot98.h','Repetier/StepExecutor.cpp','Repetier/HAL.cpp','Repetier/CompareDeadline.h',
        'Repetier/RF1000.h','Repetier/RF2000.h','Repetier/RFx000Defaults.h','Repetier/Configuration.h',
        'Repetier/StepExecutor.h','tools/task0032/current-direct-energy-linked.py',
        'Repetier/MoveQueue.h','Repetier/PreparedQueuedProfile.h',
        'tools/task0032/g1_period_scope.py','tools/task0032/joint-chain-window.py']
    output=dict(scope='Offline 36 independent pacing maxima and '+('36' if root_witness is not None else '20')+'-of-36 nominal consumed periods; post-Timer1 energy is validated as legacy12 or complete36. Optional raw Timer1 commits require complete36 and an authenticated image. No firmware execution, physical E-gap, general deadline or release proof.',
        **coverage,
        prerequisiteVerifierOriginSha256='ed2594d4d3a2783cab3af316332a10fe039541a105d70718e687a4833628436a',
        energyExpectationSource='Legacy12: energy_expectations; full36: full_energy_expectations; shared terminal cap: one_slot_energy_expectation. All in the source bound by verifierSha256.',
        energyBoundaryVerifierSha256=digest(energy_witness.__file__),
        lookaheadAdmissionVerifierSha256=digest(queue_witness.__file__),
        timerCommitVerifierSha256=digest(energy_witness.__file__), requireTimerCommits=require_timer,
        requireEnergyBoundaries=args.require_energy_boundaries,
        geometryRootWitness=(dict(path=str(args.geometry_root_witness.resolve()),sha256=digest(args.geometry_root_witness))
                             if args.geometry_root_witness is not None else None),
        derivation={b:o['derivation'] for b,o in oracles.items()},sourceSha256={s:digest(args.root/s) for s in sources},
        verifierSha256=digest(__file__),results=results,reportNegativeControls=controls)
    args.output.write_text(json.dumps(output,indent=2)+'\n')
    for r in results:
        print(r['board'],r['consumedSlotPeriodComparison'], 'maxima',len(r['preparationScope']['checkedMaxima']),
              'nominal periods',r['checkedNewGenerations'],[(b['generations'],b['minimumPrepareCounts'],b['physicalExcess']) for b in r['blocks']])
    print('report controls:',len(controls),'rejected; energy boundaries:',
          [r['energyBoundaryObserved'] for r in results],'; finite Timer1 generations:',
          [r['timerCommitCheckedGenerations'] for r in results],'; general deadline and full-case proof remain false')


if __name__=='__main__':
    main()
