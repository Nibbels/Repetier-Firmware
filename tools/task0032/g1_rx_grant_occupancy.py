#!/usr/bin/env python3
"""Verify the two #14 queue-depth observations against the untouched grant AVR captures.

Use a fresh meter from g1_rx_joint.py --trial grant. Pass the meter, extracted
firmware evidence, original ratio capture directory, board and output directory.
Run RF1000 and RF2000v2 in separate processes. Each script adds one passive
observer to the existing memory reader. It must reproduce the entire capture.
"""
from argparse import ArgumentParser
from hashlib import sha256
import gc
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, TemporaryFile
from types import SimpleNamespace

SHA = '62115e89f74edacb18c2c168c252a8ee9bed7c9c'
DIGEST = '8bcda73196f3eb0cb155a06a962a6f66f074bda0468a05bc5d0924e5d166686a'
CASES = {
    # mode, instruction, SRAM, extrusion end, T1 start, retirement, RETI, LDS, geometry entry, capture
    'RF1000': ('off', 0x257de, 0x168c, 14573968, 14574066, 14575249, 14578447, 14578572, 14578622,
               '07d5dea1b6641cbb222db1ca817afd34599564b9335c1a1ed381141b583a977f'),
    'RF2000v2': ('on', 0x14254, 0x1724, 14581708, 14582113, 14583305, 14586529, 14586698, 14586748,
                 '3da520ef38c07735540f7089f0545f80bafce2188ccd73d8cb2dcbc0ecbc109c'),
}


def digest(path):
    h = sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def replay(a):
    sys.path.insert(0, str((a.meter/'tools/task0032').resolve()))
    import g1_stream_linked as stream
    import g1_combined_matrix as g
    from g1_queue_witness import ManifestPlannerForeground as Planner
    assert (g.SHA, g.DIGEST) == (SHA, DIGEST)
    mode, pc, address, end, start, retire, reti, read, geometry, expected = CASES[a.board]
    case = 'xe-eight-128-bursts-'+mode
    reference = a.captures/(a.board+'-bursts-'+mode+'.json')
    assert digest(reference) == expected
    observed = []
    original = Planner.observe_lookahead_count_read

    def observe(self, location):
        value = original(self, location)
        if self.clock.instruction_pc == pc:
            assert self.clock.vector is None and location == address == self.queue+4
            assert value == self.count == self.c.get(address)
            image = self.c.img
            # LDS r16, count followed by the low-water test CPI r16, 10.
            assert bytes(image.flash[pc:pc+4]) == b'\x00\x91' + address.to_bytes(2,'little')
            assert bytes(image.flash[pc+22:pc+24]) == b'\x0a\x30'
            owner, = [name for name in image.symbols if name.startswith('PrintLine::prepareQueueMove(')
                      and image.symbols[name] <= pc < image.symbols[name]+image.sizes[name]]
            observed.append([self.current_line(), self.clock.now(), value])
            if self.current_line() == 79:
                print(a.board, hex(pc), hex(address), observed[-1], flush=True)
        return value

    # Identical indentation and encoder. Avoid json.dumps' multi-million
    # fragment list in the final serialization of a complete 64 MB report.
    def bounded_dumps(value, indent):
        with TemporaryFile(mode='w+t', encoding='ascii') as buf:
            json.dump(value, buf, indent=indent)
            buf.seek(0)
            return buf.read()

    with TemporaryDirectory() as work:
        raw = Path(work)/'capture.json'
        args = sys.argv
        sys.argv = [stream.__file__, '--board', a.board, '--case', case,
                    '--archive-sha256', DIGEST, '--tested-sha', SHA,
                    '--archive', str(a.meter.parent/'build-paired.zip'), '--evidence', str(a.evidence),
                    '--out', str(raw)]
        original_json = stream.json
        stream.json = SimpleNamespace(loads=json.loads, dumps=bounded_dumps)
        Planner.observe_lookahead_count_read = observe
        try:
            stream.main()
        finally:
            stream.json = original_json
            Planner.observe_lookahead_count_read = original
            sys.argv = args
        gc.collect()
        assert digest(raw) == expected, (digest(raw), expected)
        print('matched', a.board, expected, flush=True)
        checkpoint = a.out.with_name(a.out.name+'-'+a.board+'-checkpoint.json')
        checkpoint.write_text(json.dumps(dict(reads=observed, digest=expected)))
        doc = json.loads(raw.read_text())
        assert (doc['testedMerge'], doc['archiveSha256'], doc['releaseProof']) == (SHA, DIGEST, False)
        row, = doc['rows']
        assert (row['board'], row['case']) == (a.board, case)
        assert [v[0] for v in observed] == list(range(1,129))
        planner = row['actualPlanner']
        def calls(name):
            rows = [r for r in planner['completedCalls'] if r['kind']==name]
            assert len(rows) == 128
            return {r['line']:r for r in rows}
        prep = calls('ExtrusionPlanner::prepareSteps(')
        geom = calls('PrintLine::setSegmentGeometry(')
        events = planner['countEvents']
        for line, cycle, value in observed:
            assert prep[line]['end'] < cycle < geom[line]['start']
            assert [v for v in events if v['cycle'] <= cycle][-1]['count']==value
        assert observed[78] == [79, read, 6]
        assert prep[79]['end'] == end < start < retire < reti < read == geometry-50
        assert geom[79]['start']==geometry and geom[79]['countAtEntry']==6
        assert [v for v in events if end<v['cycle']<=geometry] == [dict(cycle=retire, count=6, kind='retire')]
        assert [v for v in events if v['cycle']<=end][-1]['count']==7
        assert sum((s['vector'],s['start'],s['end'],s['nested']) == (17,start,reti,False)
                   for s in row['irqSpans']) == 1
        assert not any(s['start']<geometry and s['end']>reti for s in row['irqSpans'])
        result = dict(testedMerge=SHA, archiveSha256=DIGEST, elf=doc['elfSha256'], board=a.board,
                      case=case, capture=expected, pc=pc, address=address, reads=observed,
                      observer=digest(Path(__file__)), releaseProof=False)
        a.out.mkdir(exist_ok=True, parents=True)
        (a.out/(a.board+'.json')).write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    arg.add_argument('meter', type=Path)
    arg.add_argument('evidence', type=Path)
    arg.add_argument('captures', type=Path)
    arg.add_argument('board', choices=CASES)
    arg.add_argument('out', type=Path)
    replay(arg.parse_args())
