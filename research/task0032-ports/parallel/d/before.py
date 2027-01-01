"""X44 #3000 / #1436. Last E service with a shifted first completion.
Run as parallel.d.before SOURCE 3000.zip 1436.zip, with assertions enabled.
"""
from contextlib import redirect_stdout
from functools import partial
from hashlib import sha256
from itertools import pairwise
import json
from pathlib import Path
import runpy
import struct
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

from parallel.d import first_e
import solo_tx_last as last

FRAME, PULSE = 640, 231
ENDS = dict(pause=471, aligned=471, ack=468, gap=469)
LOCK, RESUME, RETIRE, STORED, SITE = 0x312c8, 0x3131c, 0x28454, 0x28484, 0xec26


def timing(lock, opened, to_zero, to_return, fresh, ends):
    """Minimum clocks before the critical TX. Ignore the cost of the new RX."""
    deadline = max(ends.values()) - PULSE
    first = 1 - (lock + opened + to_zero)
    # First changed dispatch cannot precede RESUME. If it is in the old
    # handler, all of retireFront and the masked suffix are still ahead.
    changed = first + to_zero + to_return + fresh
    unchanged = to_return + fresh
    limit = min(changed, unchanged)
    if deadline >= limit or deadline-first >= 2470:
        raise ValueError('Inherited A not separated')
    return dict(firstCompletion=first, firstStart=first-FRAME, lastOriginalFlag=deadline,
                earliestSite=limit, fixedQueueStart=1-to_zero-FRAME,
                fromResume=opened+to_zero+to_return+fresh)


def linked(g, start, ins, irq):
    """Stationary productive exit. Keep both queue-index and sticky-flag choices."""
    from pwm_sample_state import edge_cycles
    h = last.stationary(g, start, ins, irq)
    node = partial(last.retire.node, h)
    lock, resume, cli, done = map(node, (LOCK, RESUME, RETIRE, last.RETI))
    assert lock[1] == resume[1] == (0xe8d0, 0x2d0a6)
    assert cli[1] == (0xe8d0, 0x2d0ae, 0x2ca52)
    blocked = irq['admission_blocked_states'](g, ins)
    cost = partial(edge_cycles, ins, irq['cost'], irq['target'])

    def paths(src, dst, gates):
        sub = nx.subgraph_view(h, filter_edge=lambda u,v: gates.get(u[0],v[0]) == v[0])
        sub = sub.subgraph((nx.descendants(sub,src) & nx.ancestors(sub,dst)) | {src,dst})
        for path in nx.all_simple_paths(sub, src, dst):
            times = [0]
            for u, v in pairwise(path):
                width, op, arg = ins[u[0]]
                # The upper cost of coincident branch outcomes is not a lower bound.
                if op.startswith('br'):
                    assert irq['target'](arg) != u[0]+width
                times.append(times[-1] + cost(u,v))
            yield path, times

    # Healthy enabled advance, zero completed rate. Even widening the
    # product branch to both outcomes cannot shorten the 71-clock path.
    guards = {0x312ce:0x312d2, 0x312d6:0x312da, 0x312de:0x312e2}
    assert [ins[p][1] for p in guards] == ['cpse']*3
    heads = []
    for path,t in paths(lock,resume,guards):
        assert set(path)-blocked == {lock,resume}
        assert [x[0] for x in path[-3:]] == [0x31318,0x3131a,RESUME]
        heads.append(t[-1])
    (path,t), = paths(resume,cli,{})
    assert not set(path) & blocked and len(path) == 17 and t[-1] == 36
    opened = t[-1]

    # Count zero, neither scan active. The observation records the end of STS.
    gates = {0x2ca28:0x2ca2c, 0x24576:0x2457a, 0x24580:0x24584, 0x2ca30:0x2ca34}
    assert [ins[p][1] for p in gates] == ['cpse']*4
    tails = []
    for path,t in paths(cli,done,gates):
        assert not any(u[-1] for u in path[1:])
        pcs = [u[0] for u in path]
        i = pcs.index(STORED)
        assert pcs[i-1] == 0x28480 and ins[pcs[i-1]][1] == 'sts'
        assert ins[pcs[i-1]][2].lower().startswith('0x168f, r24')
        tails.append((t[i],t[-1]+5-t[i]))
    assert len(tails) == 16 and set(tails) == {(a,b) for a in (25,28) for b in (235,237,247,249)}
    assert min(heads) == 71 and ins[done[0]][1] == 'reti'

    # Full Timer1 graph, no idle-path filters. Charge branches and skips
    # at their shortest cost. Exclude even the entry and vector jump.
    site, = (u for u in g if u[0] == SITE)
    assert site not in blocked and ins[SITE][1] == 'cli'
    assert all(v[0] != SITE for v in nx.descendants(h,lock))
    def lower(u, v, data):
        op = ins[u[0]][1]
        return 1 if op.startswith('br') or op in irq['SKIP'] else irq['cost'](op)
    fresh = nx.shortest_path_length(g,start,site,weight=lower)
    assert fresh == 207
    return dict(lock=min(heads),opened=opened,to_zero=min(a for a,b in tails),
                to_return=min(b for a,b in tails),fresh=fresh)


def check(source, arduino, native):
    if not __debug__:
        raise ValueError('Enable assertions')
    first_e.bind((arduino,native))
    tools = source/'tools/task0034'
    sys.path.insert(0,str(tools))
    irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
    results = []
    with ZipFile(arduino) as a, ZipFile(native) as n:
        images = [z.read(first_e.BOARD+'/build/Repetier.ino.elf') for z in (a,n)]
        for img in images:
            assert struct.unpack_from('<8I',img,52) == (1,148,0,0,247316,247316,5,2)
        def inspect(g,start,ins):
            pcs = {u[0] for u in g} | {4*17}
            assert len(g) == 38254 and len(pcs) == 7517
            for p in pcs:
                end = p+ins[p][0]
                assert end <= 247316 and images[0][148+p:148+end] == images[1][148+p:148+end]
            results.append(linked(g,start,ins,irq))
            return irq['timer1_exclusion'](g,start,ins)
        with patch.dict(irq['inventory'].__globals__,timer1_exclusion=inspect), redirect_stdout(sys.stderr):
            report = irq['inventory'](a,first_e.BOARD)
        assert report[17]['selfMask'] and not any(report[k]['interruptOpenSites'] for k in (21,22,23,25,26))
    data, = results
    # Use only the four reported COMPA end times from the checked histories.
    idle = Path(__file__).resolve().parents[2]/'joint/solo_restart_idle.md'
    assert sha256(idle.read_bytes()).hexdigest() == 'ae9e84571ae64b25474e698b6dd322d611d396aab3f4453ed7c40d921f55cbdc'
    assert all(f'| {name} | {end} |' in idle.read_text() for name,end in ENDS.items())
    bounds = timing(**data,ends=ENDS)
    return dict(images=[3000,1436],own=data,bounds=bounds,conditional=True,
                replayed=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True))
