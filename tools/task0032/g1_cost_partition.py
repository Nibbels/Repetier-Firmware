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
GROUPS = {'jointPlannerCases': 2, 'jointPlannerExtrusionCases': 4,
          'jointSustainedRxCases': 2}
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
    line = execute['decoded']['line']
    assert line == 1 and not execute['decoded']['internal']
    frame, = [v for v in c['frameCalls'] if v['decoded']['line'] == line]
    ack, = [v for v in c['spanCalls'] if v['line'] == line]
    assert frame['decoded'] == execute['decoded']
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


def partition_board(board, *, detailed=False):
    out = {}
    for name, count in GROUPS.items():
        assert len(board[name]) == count
        out[name] = [dict(case=r['commandCase'], **partition_case(r, detailed=detailed)) for r in board[name]]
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
