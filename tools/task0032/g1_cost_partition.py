"""Non-overlapping foreground cost of the existing finite real G1 witness.

Counts only observed foreground slices. Residual means work not attributed
 to a separately observed child, not exclusive machine instructions of a
 particular C++ function. This is not a sustained throughput certificate.
"""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
# Each logical case must cover every observed status-bit alternative and
# both TX orders within any alternative with a real completion/store tie.
MODES = ('ascii', 'binary-v2')
E_ORDERS = ('cancel-old-match', 'retain-old-match')
TX_ORDERS = {'complete-before-store', 'store-before-complete'}
GROUPS = {
    'jointPlannerCases': {mode+'-checked-g1-queue-refill-physical-steps': (mode, None)
                          for mode in MODES},
    'jointPlannerExtrusionCases': {
        mode+'-checked-g1-e-admission-refill-physical-steps-'+order: (mode, order)
        for mode in MODES for order in E_ORDERS},
    'jointSustainedRxCases': {
        'binary-v2-checked-g1-e-admission-refill-physical-steps-'+order+'-sustained-rx-20k':
            ('binary-v2', order) for order in E_ORDERS},
}
COST_CALLS = ('stageModalCoordinate(', 'Printer::prepareDestinationSteps(',
              'ExtrusionPlanner::prepareSteps(', 'PrintLine::setSegmentGeometry(')


def partition_case(row, *, detailed=False):
    p, f, c = (row[k] for k in ('actualPlanner', 'actualForeground', 'actualCommands'))
    slices = f['foregroundSlices']
    assert all(a <= b for a, b in slices)
    assert all(a[1] <= b[0] for a, b in zip(slices, slices[1:]))
    assert sum(b-a for a,b in slices) == f['ownCycles']
    def own(a, b):
        return sum(max(0, min(y,b)-max(x,a)) for x,y in slices)
    execute, = [v for v in c['executions'] if v['decoded']['g'] == 1]
    decoded = execute['decoded']
    line = decoded['line']
    assert line == 1
    frame, = [v for v in c['frameCalls'] if v['decoded']['line'] == line]
    ack, = [v for v in c['spanCalls'] if v['line'] == line]
    assert frame['decoded'] == decoded
    if 'internal' in decoded:
        # Original linked archives retain the actual decoded byte witness.
        assert decoded['internal'] is False
        assert 'origin' not in decoded and 'fifoSlot' not in decoded
    else:
        # New linked witness: exact address/slot and admission derived from
        # the live FIFO stores, not an invented false internal flag.
        assert decoded['origin'] == 'host-fifo'
        assert type(decoded['fifoSlot']) is int and decoded['fifoSlot'] in (0, 1)
        admitted, = [v for v in c['admissions'] if v['line'] == line]
        assert set(admitted) == set(decoded) | {'cycle','count'}
        assert all(admitted[k] == v for k,v in decoded.items())
        assert admitted['count'] in (1, 2)
        assert frame['start'] <= admitted['cycle'] <= frame['end']
    assert frame['end'] <= ack['start'] < ack['end'] <= execute['start'] < execute['end']
    assert len(p['publications']) == len(p['activations']) == len(p['retirements']) == 1
    publication = p['publications'][0]
    assert execute['start'] <= publication['cycle'] <= execute['end']
    assert len(p['physicalXSteps']) == publication['delta'][0] == 8
    nodes = [dict(kind='Commands::executeGCode(', start=execute['start'], end=execute['end'])]
    for v in p['completedCalls']:
        assert v['callerRestored'] and execute['start'] <= v['start'] < v['end'] <= execute['end']
        assert own(v['start'], v['end']) == v['ownBodyCycles']
        nodes.append({k:v[k] for k in ('kind', 'start', 'end')})
    counts = {k:sum(v['kind']==k for v in nodes) for k in set(v['kind'] for v in nodes)}
    assert counts['PrintLine::prepareQueueMove('] == counts['MotionPlanner::prepareCheckedMove('] == 1
    if detailed:
        expected = (1+int('e' in execute['decoded']), 3, 1, 1)
        assert tuple(counts.get(k,0) for k in COST_CALLS) == expected, counts
    # Build a tree from intervals, not a sum of overlapping inclusive costs.
    nodes.sort(key=lambda v:(v['start'], -v['end']))
    assert len({(v['start'], v['end']) for v in nodes}) == len(nodes)
    assert nodes[0]['kind'] == 'Commands::executeGCode('
    active = []
    exclusive = {}
    for i, v in enumerate(nodes):
        while active and nodes[active[-1]]['end'] <= v['start']:
            active.pop()
        v['ownCycles'] = v['exclusiveObservedCycles'] = own(v['start'], v['end'])
        assert v['ownCycles'] > 0
        if i:
            assert active and v['end'] <= nodes[active[-1]]['end'], ('crossing intervals', v)
            parent = nodes[active[-1]]
            v['parent'] = parent['kind']
            parent['exclusiveObservedCycles'] -= v['ownCycles']
        active.append(i)
    for v in nodes:
        assert v['exclusiveObservedCycles'] >= 0
        exclusive[v['kind']] = exclusive.get(v['kind'], 0)+v['exclusiveObservedCycles']
    execution = own(execute['start'], execute['end'])
    assert sum(exclusive.values()) == execution
    frame_cost, ack_cost = (own(v['start'], v['end']) for v in (frame, ack))
    assert frame_cost > 0 and ack_cost > 0
    measured = execution+frame_cost+ack_cost
    size = len(bytes.fromhex(frame['rawFrameHex']))
    assert size > 0
    budget = size*800  # 16 MHz / 20000 RX bytes/s
    return dict(mode=c['mode'], line=line, frameBytes=size, delta=publication['delta'],
        queueCountBefore=publication['countBefore'], maximumRate=publication['maximumRate'],
        executionOwnCycles=execution, completeFrameOwnCycles=frame_cost,
        ackPublicationOwnCycles=ack_cost, observedDisjointOwnCycles=measured,
        exclusiveObservedCycles=exclusive, callTree=nodes, detailed=detailed,
        targetBudgetCycles=budget, observedChargeToBudget=measured/budget,
        hypotheticalRateIfRepeatedSameCharge=16000000*size/measured,
        releaseProof=False,
        scope='Finite admitted one-G1 witness; excludes earlier receive visits, IRQs, motion and other service work. Hypothetical rate assumes repeated identical charge, not a workload bound.')


def status_axis(row):
    twi = row.get('actualPeripherals', {}).get('actualTwi')
    if not twi:
        return None, None
    ready = twi['sensor']['initialState']['readyCycle']
    found = []
    for t in twi['transactions']:
        for b in t['received']:
            start = b['byteStart']
            if b['index'] != 2 or not start < ready <= start+160:
                assert 'statusBitOrder' not in b
                continue
            assert t['addressByte'] == 0x93 and b['byteComplete'] == start+1440
            assert ready == b.get('conversionReadyCycle') == 2080000
            order = b.get('statusBitOrder')
            assert order in ('busy', 'ready')
            expected = (0x9c, 0, 1) if order == 'busy' else (0x1c, 1, None)
            assert (b['value'], b['resultId'], b['busyConversionId']) == expected
            found.append((order, (t['id'], start, ready)))
    assert len(found) <= 1
    return found[0] if found else (None, None)


def verify_case_coverage(name, rows):
    """Require every frozen case and both TX orders when an actual tie exists.

    Do not infer the case count from whatever rows happen to be returned.
    Exact case names and semantic axes remain independent expected inputs.
    """
    expected = GROUPS[name]
    cases = {case: {} for case in expected}
    timing = {}
    for row in rows:
        case = row['commandCase']
        assert case in expected, (name, case)
        mode, e_order = expected[case]
        assert row['actualCommands']['mode'] == mode, (name, case)
        sensitivity = row.get('oldOcrEqualitySensitivity')
        if e_order is None:
            assert sensitivity is None, (name, case, sensitivity)
        else:
            assert sensitivity and sensitivity['mode'] == e_order, (name, case, sensitivity)
        tx = row['actualTx']
        tie = tx.get('emptyCompletionStore')
        order, edge = status_axis(row)
        assert order is None or name in ('jointSustainedRxCases','jointPlannerExtrusionCases')
        assert timing.setdefault(case, edge) == edge
        cases[case].setdefault(order, []).append(tie)
    for case, branches in cases.items():
        assert set(branches) in ({None}, {'busy','ready'}), (name, case, branches)
        for ties in branches.values():
            check_tx_orders(name, case, ties)
    return True


def check_tx_orders(name, case, ties):
    assert len(ties) in (1, 2), (name, case, ties)
    if len(ties) == 1:
        assert ties[0] is None, (name, case, 'missing second TX order', ties)
    else:
        assert all(t is not None for t in ties), (name, case, ties)
        assert {t['order'] for t in ties} == TX_ORDERS, (name, case, ties)
        assert {k:v for k,v in ties[0].items() if k != 'order'} == {
            k:v for k,v in ties[1].items() if k != 'order'}, (name, case, ties)


def partition_board(board, *, detailed=False):
    out = {}
    for name in GROUPS:
        rows = board[name]
        assert verify_case_coverage(name, rows)
        out[name] = [
            dict(case=r['commandCase'],
                 adsStatusOrder=status_axis(r)[0],
                 txStoreOrder=(r['actualTx'].get('emptyCompletionStore') or {}).get('order'),
                 **partition_case(r, detailed=detailed)) for r in rows]
    return out


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive',type=Path)
    ap.add_argument('sha256')
    ap.add_argument('tested_merge')
    ap.add_argument('--detailed',action='store_true')
    args=ap.parse_args()
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest()==args.sha256
    with ZipFile(args.archive) as z:
        assert z.testzip() is None
        meta=json.loads(z.read('summary.json'))
        data=json.loads(z.read('task0032/linked-advance-debt.json'))
        assert meta['sha']==data['candidate_sha']==args.tested_merge and not meta['failures']
        assert set(data['boards'])==set(meta['targets'])==set(BOARDS)
        for board in BOARDS:
            elf=z.read(board+'/build/Repetier.ino.elf')
            assert hashlib.sha256(elf).hexdigest()==meta['targets'][board]['elf_sha256']==data['metadata'][board]['elf_sha256']
    print(json.dumps(dict(testedMerge=args.tested_merge, archiveSha256=args.sha256, releaseProof=False,
        boards={b:partition_board(data['boards'][b],detailed=args.detailed) for b in BOARDS}),indent=2))


if __name__=='__main__':
    main()
