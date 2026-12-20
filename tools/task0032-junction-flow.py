"""Measure short XEF motion, IRQ response and foreground cost on one credited replay.

Pass evidence, canonical ZIP, board and mode as in task0032-wire-work.py.
The caller supplies TARGET_SHA and ZIP_SHA. Keep each complete execution
of a TX tie separate. Do not mix the 128-command CPU and X edge windows.
"""
from pathlib import Path
from unittest.mock import patch
from collections import defaultdict
from hashlib import sha256
import json
import os
import runpy
import sys
import struct
from zipfile import ZipFile

import g1_queue_witness as gw

ROOT = Path(__file__).parent
WORK = runpy.run_path(str(ROOT/'task0032-wire-work.py'))
FLOW = runpy.run_path(str(ROOT/'task0032-print-flow.py'))


def segments(row):
    # Return the real committed geometry and E carry, including approach.
    # Nonfinal slot i arms slot i+1. The first interval is not charged.
    periods = defaultdict(list)
    for s in row['armedPrimaryPeriods']:
        if s['generation'] >= 15:
            periods[s['generation']].append(s['period'])
    lines = []
    for g in row['actualPlanner']['generations']:
        if g['generation'] < 15:
            continue
        i = g['generation']
        x,y,z,e = g['nominal']
        assert i == 15+len(lines) and y == z == 0
        assert abs(x) == len(periods[i]) and abs(x) > 1
        spec = g['expected']
        assert spec['deltaSigned'] == [x,y,z,e]
        carry, = struct.unpack('<f',bytes.fromhex(spec['ePlannerHex'])[8:])
        lines.append([abs(x),e,carry,min(periods[i][1:]),spec['leadGain']])
    assert len(lines)==256
    return lines


def timeline(row):
    return {
        'ack': [(r['line'], r['wireComplete']) for r in row['actualCommands']['ackTimeline']],
        'send': [(r['line'], r['wireStart']) for r in row['hostCredit']['commands']],
        'x': [((r['generation'], r['value'], r['sign']), r['cycle'])
              for r in row['actualPlanner']['physicalXYZEdges'] if r['axis']=='X'],
        'e': [(r['sign'], r['cycle']) for r in row['extrusion']['pulses']],
    }


def compare_orders(a,b):
    # Do not silently aggregate two valid runs with different event sequences.
    for key in a:
        assert [tag for tag,t in a[key]]==[tag for tag,t in b[key]],key
        delta=[(i,tag,y-x) for i,((tag,x),(_,y)) in enumerate(zip(a[key],b[key])) if x!=y]
        print('ORDER_DELTA',key,len(a[key]),len(delta),delta[:8],flush=True)


def run():
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,archive,board,mode = sys.argv[1:]
    digest = os.environ['ZIP_SHA']
    assert sha256(Path(archive).read_bytes()).hexdigest()==digest
    with ZipFile(archive) as z:
        summary = json.loads(z.read('summary.json'))
        assert summary['sha']==os.environ['TARGET_SHA']
        elf = summary['targets'][board]['elf_sha256']
        assert sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()==elf
        assert sha256((Path(source)/board/'build/Repetier.ino.elf').read_bytes()).hexdigest()==elf
    burst = WORK['BURST']
    native = gw.ManifestPlannerForeground.store
    snapshots, results, timelines = [], [], []

    def store(self, *args, **kwargs):
        n = len(self.publications)
        ret = native(self,*args,**kwargs)
        if n != len(self.publications):
            line = self.publications[-1]['generation']
            if line == 15:
                snapshots.clear()
            name = '(anonymous namespace)::supply'
            address = self.c.img.addr(name)
            assert self.c.img.sizes[name] == 10
            snapshots.append((line,self.c.get(address+4,2),self.c.get(address+9)))
        return ret

    verify = burst['verify']
    def capture(row):
        wire = verify(row)
        work = WORK['measure'](row,mode)
        motion = list(FLOW['measure'](row,mode,snapshots))
        if work['txOrder']:
            timelines.append(timeline(row))
        assert len(motion)==3 and not wire['earlyEmpty']
        assert all(not m['earlier_than_armed'] and not m['empty_before_tail'] for m in motion)
        results.append(dict(sha=summary['sha'],elf=elf,zip=digest,wire=wire,work=work,
                            motion=motion,segments=segments(row)))
        return wire

    runner = burst['run']
    with patch.object(gw.ManifestPlannerForeground,'store',store), patch.dict(runner.__globals__,verify=capture):
        runner()
    assert len(results) in (1,2)
    if len(results)==2:
        assert [r['work']['txOrder']['order'] for r in results]==['complete-before-store','store-before-complete']
        compare_orders(*timelines)
    else:
        assert not timelines
    for r in results:
        print('JUNCTION', json.dumps(r,separators=(',',':')),flush=True)


if __name__ == '__main__':
    run()
