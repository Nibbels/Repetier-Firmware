#!/usr/bin/env python3
"""Focused offline scope controls; synthetic records are not firmware evidence."""
from copy import deepcopy
from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools/task0032'))
from g1_period_scope import (AX, BOARDS, board_coverage, declared_oracle,
    review_pacing_source, verify_pacing_and_e_rest, authenticated_lookahead_schema,
    digest, pacing_expectations, LEGACY_SINGLE_READ_SCHEMA, SINGLE_GUARD_QUEUE_OBSERVER)
from g1_queue_witness import LOOKAHEAD_SCHEMA
from printline_layout import QUEUE_CAPACITY


def fixture(board, oracle, occupancy=6):
    # A declared count6 fixture, with scalar goldens fixed independently of the
    # verifier's computed table. E maximum144 is cap-limited: ceil(2*F_CPU/144).
    assert occupancy == 6 or occupancy >= 10
    x_max, e_max, e_rest = (141, 144, 222223) if occupancy == 6 else (
        1523, 2560 if board == 'RF2000v2' else 2800, oracle['ePeriod'])
    expected = [s for s in oracle['expected'] if s['primarySteps']]
    planner = dict(generations=[], publications=[], activations=[], oldTailTransactions=[],
                   completedCalls=[], countEvents=[dict(cycle=0, count=occupancy, kind='declared')])
    row = dict(board=board, initialPlanner=dict(maxFeedrate=[150., 150., 9., 50.]),
               actualPlanner=planner, armedPrimaryPeriods=[])
    for i, spec in enumerate(expected):
        g, t, axis = spec['line'], 100+i*100, spec['primaryAxis']
        snapshot = dict(maximumRate=x_max if axis == 0 else e_max,
                        acceleration=AX if axis == 0 else oracle['eAcceleration'],
                        startRate=0, endRate=0, leadGain=163 if axis == 0 else 0,
                        remaining=1, deltaSigned=deepcopy(spec['deltaSigned']), joinFlags=9)
        state = dict(generation=g, expected=deepcopy(spec), publication=deepcopy(snapshot),
                     latest=deepcopy(snapshot), publicationCycle=t+90, activationCycle=5000+t,
                     consumed=1, nominal=deepcopy(spec['deltaSigned']))
        planner['generations'].append(state)
        planner['publications'].append(dict(generation=g, cycle=t+90, **snapshot))
        planner['activations'].append(dict(generation=g, cycle=5000+t, **snapshot))
        row['armedPrimaryPeriods'].append(dict(generation=g, period=e_rest if axis == 3 else 1))
        def call(kind, start, end):
            planner['completedCalls'].append(dict(line=g, kind=kind, start=t+start, end=t+end,
                                                  callerRestored=True, countAtEntry=occupancy))
        call('PrintLine::prepareQueueMove(', 0, 99)
        for start in (10, 21, 32):
            call('Printer::prepareDestinationSteps(', start, start+8)
        call('ExtrusionPlanner::prepareSteps(', 41, 50)
        call('PrintLine::setSegmentGeometry(', 60, 64)
        call('MotionPlanner::prepareCheckedMove(', 70, 80)
    return row


def main():
    source = review_pacing_source(ROOT)
    assert source['actualImageCallerReviewRequired'] is True
    assert source['preparedQueue']['reviewed'] is True
    oracles, rows = {}, {}
    for board in BOARDS:
        oracle = declared_oracle(ROOT, board)
        # With two entries the new numerator is constant. The previous
        # operation order could miss the 250000-cycle threshold by one tick.
        prior = pacing_expectations(oracle, legacy=True)
        for axis in ('x', 'e'):
            assert oracle['pacing'][axis][2]['interval'] == [250000, 250000]
            assert all(prior[axis][q]['maximum'] == oracle['pacing'][axis][q]['maximum']
                       for q in range(QUEUE_CAPACITY+1))
        assert prior['x'][2]['interval'] == [249999, 250000]
        assert prior['e'][2]['interval'] == [250000 if board=='RF2000v2' else 249999]*2
        # Fixed binary32 policy goldens, including the q9/q10 discontinuity.
        assert [oracle['pacing']['x'][q]['maximum'] for q in range(11)] == [
            21, 43, 64, 84, 103, 122, 141, 159, 177, 194, 1523]
        egolden = ([21, 43, 64, 84, 104, 124, 144, 163, 182, 201, 2560]
                   if board == 'RF2000v2' else
                   [21, 42, 64, 84, 105, 125, 144, 164, 183, 202, 2800])
        assert [oracle['pacing']['e'][q]['maximum'] for q in range(11)] == egolden
        for axis in ('x', 'e'):
            table = oracle['pacing'][axis]
            assert all(table[q] == table[10] for q in range(10, QUEUE_CAPACITY+1))
        high = verify_pacing_and_e_rest(fixture(board, oracle, QUEUE_CAPACITY-1), oracle)
        assert {m['occupancy'] for m in high['checkedMaxima']} == {QUEUE_CAPACITY-1}
        row = fixture(board, oracle)
        result = verify_pacing_and_e_rest(row, oracle)
        assert len(result['checkedMaxima']) == 36 and len(result['eOnlyRestPeriods']) == 12
        assert {e['nominalConsumedPeriod'] for e in result['eOnlyRestPeriods']} == {222223}
        assert result['energyBoundaryCoverageUnchanged'] and not result['fullCaseExactPeriodProof']
        oracles[board], rows[board] = oracle, row
    assert board_coverage([dict(board=b) for b in BOARDS])['allFourBoardsVerified']
    assert board_coverage([dict(board='RF1000')]) == dict(
        observedBoards=['RF1000'], allFourBoardsVerified=False)

    rejected = []
    def rejection(name, operation):
        try:
            operation()
        except AssertionError as error:
            rejected.append((name, str(error)))
        else:
            raise AssertionError(('scope mutant accepted', name))
    baseline, oracle = rows['RF1000'], oracles['RF1000']
    rejection('full_before_publication', lambda: verify_pacing_and_e_rest(
        fixture('RF1000', oracle, QUEUE_CAPACITY), oracle))
    rejection('old_producer_large_count', lambda: verify_pacing_and_e_rest(
        fixture('RF1000', oracle, QUEUE_CAPACITY-1), oracle, LEGACY_SINGLE_READ_SCHEMA))
    def changed(name, mutate):
        row = deepcopy(baseline)
        mutate(row)
        rejection(name, lambda: verify_pacing_and_e_rest(row, oracle))
    def retirement_in_window(row):
        events = row['actualPlanner']['countEvents']
        # The first E call returns150, geometry starts160. Neither the earlier
        # prepare count nor the later restored count may select one of6/5.
        events.extend([dict(cycle=155, count=5, kind='retire'),
                       dict(cycle=165, count=6, kind='control restore')])
    changed('retirement_inside_narrow_window', retirement_in_window)
    def duplicate_generation(row):
        states = row['actualPlanner']['generations']
        states[-1] = deepcopy(states[0])  # Length is still36; one ID is absent.
    changed('same_length_duplicate_and_missing_generation', duplicate_generation)
    def wrong_maximum(row):
        planner = row['actualPlanner']; state = planner['generations'][0]
        g = state['generation']
        state['publication']['maximumRate'] = state['latest']['maximumRate'] = 142
        for key in ('publications', 'activations'):
            next(s for s in planner[key] if s['generation'] == g)['maximumRate'] = 142
    changed('coherent_wrong_maximum', wrong_maximum)
    e_generation = next(s['line'] for s in oracle['expected'] if s['primaryAxis'] == 3 and s['primarySteps'])
    changed('wrong_E_consumed_period', lambda row: next(
        s for s in row['armedPrimaryPeriods'] if s['generation'] == e_generation).__setitem__('period', 222224))
    rejection('duplicate_board', lambda: board_coverage([dict(board='RF1000'), dict(board='RF1000')]))
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        shutil.copytree(ROOT/'Repetier', root/'Repetier')
        path = root/'Repetier/Motion.cpp'
        text = path.read_text()
        before = 'prepareCheckedMove(*p, axisDistanceMM, feedrate, occupancy, ordinaryHost'
        assert text.count(before) == 1
        path.write_text(text.replace(before,
            'prepareCheckedMove(*p, axisDistanceMM, feedrate, queue.count(), ordinaryHost'))
        rejection('reread_count_instead_of_shared_occupancy', lambda: review_pacing_source(root))
    assert len(rejected) == 8
    document = dict(observerSourceSha256={'g1_queue_witness.py': digest(ROOT/'tools/task0032/g1_queue_witness.py')},
                    rows=[dict(actualPlanner=dict(lookaheadSchema=LOOKAHEAD_SCHEMA))])
    assert authenticated_lookahead_schema(document,ROOT) == LOOKAHEAD_SCHEMA
    downgraded = deepcopy(document)
    downgraded['rows'][0]['actualPlanner']['lookaheadSchema'] = LEGACY_SINGLE_READ_SCHEMA
    rejection('current_marker_cannot_select_historical_source',lambda:authenticated_lookahead_schema(downgraded,ROOT))
    absent = deepcopy(document); absent['rows'][0]['actualPlanner'].pop('lookaheadSchema')
    rejection('current_marker_cannot_be_omitted',lambda:authenticated_lookahead_schema(absent,ROOT))
    false_producer = deepcopy(downgraded)
    false_producer['observerSourceSha256']['g1_queue_witness.py'] = SINGLE_GUARD_QUEUE_OBSERVER
    rejection('current_observer_cannot_claim_old_identity',lambda:authenticated_lookahead_schema(false_producer,ROOT))
    rejection('current_source_cannot_pass_historical_pin',lambda:review_pacing_source(ROOT,LEGACY_SINGLE_READ_SCHEMA))
    assert len(rejected) == 12
    print('Pacing scope: four synthetic boards, complete36/12 coverage, independent policy goldens; '
          'twelve focused controls rejected. No firmware/physical/deadline proof.')
    for name, _ in rejected:
        print('rejected:', name)


if __name__ == '__main__':
    main()
