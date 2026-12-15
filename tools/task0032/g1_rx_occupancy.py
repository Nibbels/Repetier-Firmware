#!/usr/bin/env python3
"""Replay one pinned burst capture and record only the linked occupancy LDS.

Usage: g1_rx_occupancy.py meter evidence board output-directory
Use g1_rx_joint.py's meter and an extraction of the same #2909 ZIP.
The extra observer is layered over the original reader in this process.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

CASES = {
    'RF1000': ('off', 0xea3a, 0x168c, 14578447, 14578622,
               'fbc92f77b10fc0c4391549b435dc03d12cf64e21b0b66572080c8819b9fdd31b'),
    'RF2000v2': ('on', 0x29d22, 0x1724, 14586529, 14586748,
                 'e722f56a973028ca8948442d4e8cb2a639d5ad72376f67fe0c48474e6a0a1482'),
}


def replay(a):
    sys.path.insert(0, str((a.meter/'tools/task0032').resolve()))
    import g1_stream_linked as stream
    import g1_combined_matrix as g
    from g1_queue_witness import ManifestPlannerForeground as Planner
    assert g.SHA == 'b9137506e93b537b9f9953c8eebf504b9a688bee'
    mode, pc, count, reti, geometry, expected = CASES[a.board]
    events = []
    original = Planner.observe_lookahead_count_read
    def observe(self, address):
        value = original(self, address)
        if self.clock.instruction_pc == pc:
            assert self.clock.vector is None and address == count == self.queue+4
            assert value == self.count == self.c.get(address)
            events.append([self.current_line(), self.clock.now(), value])
            if self.current_line() == 79:
                print(a.board, events[-1], flush=True)
        return value
    with tempfile.TemporaryDirectory() as work:
        capture = Path(work)/'replayed.json'
        sys.argv = [stream.__file__, '--board', a.board, '--case', 'xe-eight-128-bursts-'+mode,
                    '--archive-sha256', g.DIGEST, '--tested-sha', g.SHA,
                    '--archive', str(a.meter.parent/'build-paired.zip'), '--evidence', str(a.evidence),
                    '--out', str(capture)]
        Planner.observe_lookahead_count_read = observe
        try:
            stream.main()
        finally:
            Planner.observe_lookahead_count_read = original
        raw = capture.read_bytes()
        print('capture', sha256(raw).hexdigest(), len(events), events[77:80], flush=True)
        assert sha256(raw).hexdigest() == expected
        row, = json.loads(raw)['rows']
        # The three prefix commands already hold the queue open for G1 #1.
        assert [x[0] for x in events] == list(range(1, 129))
        calls = {x['line']:x for x in row['actualPlanner']['completedCalls']
                 if x['kind'] == 'PrintLine::setSegmentGeometry('}
        assert len(calls) == 128 and calls[79]['start'] == geometry
        for line, cycle, value in events:
            assert cycle < calls[line]['start']
            prior = [x for x in row['actualPlanner']['countEvents'] if x['cycle'] <= cycle]
            assert prior[-1]['count'] == value
        line, cycle, value = events[78]
        assert line == 79 and reti < cycle == geometry-50 and value == 6
        assert sum(s['vector'] == 17 and s['end'] == reti for s in row['irqSpans']) == 1
        a.out.mkdir(exist_ok=True, parents=True)
        result = dict(board=a.board, case=row['case'], capture=expected, pc=pc, address=count,
                      reads=events, observer=sha256(Path(__file__).read_bytes()).hexdigest())
        (a.out/(a.board+'.json')).write_text(json.dumps(result, indent=2))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    arg.add_argument('meter', type=Path)
    arg.add_argument('evidence', type=Path)
    arg.add_argument('board', choices=CASES)
    arg.add_argument('out', type=Path)
    replay(arg.parse_args())
