"""X44 #2995, the blocked bit in all forty queued PrintLine objects.

Independent additional check for the 'ordinary' row of faults.py.
Retain the established lifetime, index, Y ownership and register premises.
"""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_build as builds
import solo_auto_inventory as inventory
import solo_auto_xzaudit as audit
import solo_irq_objects as objects
import solo_qual_offset as offsets

mem,st = inventory.mem,inventory.st
FLAGS = {a+1 for a in objects.SLOTS}
WRITES = {0xb926,0x171c0,0x226ce,0x22ecc,0x234d6,0x2d002}


def values(code):
    # Compare-and-branch from the two mode tests, including the multiply.
    assert code[0x226b2:0x226d0]==bytes.fromhex(
        '613019f080e0633009f480e191e4929df001939df00d1124ed59f34f8183')
    assert code[0x22eac:0x22eb0]==bytes.fromhex('ff24f394')
    assert st.word(code,0x22ecc)==0x82f1
    assert code[0x234d2:0x234d8]==bytes.fromhex('90e211969c93')
    assert code[0xb922:0xb928]==bytes.fromhex('818188608183')
    assert code[0x171bc:0x171c2]==bytes.fromhex('81818f778183')
    assert code[0x2cffe:0x2d004]==bytes.fromhex('898180648983')
    assert code[0x313f4:0x31424]==bytes.fromhex(
        'c0918d1681e4c89fe0011124cd59d34fd0938c16c0938b16fe01e05cff4f8081843081f08530a1f0811116c0898187ff')


def planar(code,edges):
    # Four value tests give sufficient choices in solo_tx_slots. Equality
    # at ec4c means the two little-endian 32-bit operands are equal.
    assert code[0xec26:0xec88]==bytes.fromhex(
        'f8948091a20a8111decf809186048111dacf8091730682fd04c080918704882391f220918804'
        '80916a0490916b04a0916c04b0916d0440916e0450916f046091700470917104'
        '7c018d01e41af50a060b170bb801a701411551056105710509f4b2cf')
    assert code[0x2d246:0x2d24c]==bytes.fromhex('2b8126ff21c5')
    assert code[0x31454:0x3145a]==bytes.fromhex('898180ff0cc0')
    def paths(pc,forced,stop=None):
        todo = [u for u in edges if u[0]==pc]
        seen = set()
        while todo:
            u = todo.pop()
            if u in seen:
                continue
            seen.add(u)
            if u[0]==stop:
                continue
            if u[0] in forced:
                assert forced[u[0]] in {v[0] for v in edges[u]}
            if stop is not None:
                assert edges[u]
            todo.extend(v for v in edges[u] if forced.get(u[0],v[0])==v[0])
        return {u[0] for u in seen}
    queued = paths(0xec26,{0xec84:0xec86},0xebec)
    assert {0xec84,0xebec}<=queued and queued<=set(range(0xec26,0xec88,2))|{0xebec}
    retry = paths(0x2d216,{0x2d248:0x2d24a})
    assert {0x2d248,0x2dcd4}<=retry and not retry & {0x2d27c,0x2dc8c}
    assert {0x2d27c,0x2dc8c}<=paths(0x2d216,{})
    after = paths(0x31454,{0x31456:0x31458})
    assert 0x31458 in after and 0x3145a not in after


def invariant(code,graph,origins):
    values(code)
    changed = bytearray(code)
    for p in (0xb924,0x171be,0x226bc,0x22eae,0x234d2,0x2d000,0x31422):
        changed[p] ^= 1
        try:
            values(changed)
        except AssertionError:
            changed[p] ^= 1
            continue
        raise AssertionError(('accepted bad transition',hex(p)))
    _,_,rev,_ = graph
    def linear(start,end):
        for pc in range(start+2,end+2,2):
            assert rev[pc]=={pc-2}
    linear(0xb922,0xb926)
    linear(0x171bc,0x171c0)
    linear(0x234d2,0x234d6)
    linear(0x226b6,0x226ba)
    assert rev[0x226bc]=={0x226ba,0x226b4} and rev[0x226be]=={0x226ba,0x226bc}
    linear(0x226be,0x226ce)
    # Including the back edge via publish(). r15 is callee-saved.
    assert rev[0x22eae]=={0x22eac}
    assert mem.axis.origins(code,graph,0x22ecc,15)=={0x22eae}
    assert origins[0x2d000]=={0x2cffe} and origins[0x2d002]=={0x2d000}
    # The slot pointer in Y is computed from the checked read index.
    pc = 0x313f4
    while pc<0x31422:
        q = pc+objects.irq.width(st.word(code,pc))
        if q==0x31420: # CPSE skips RJMP on a zero QueueTask
            assert origins[q]=={0x3141c}
        else:
            assert origins[q]=={pc}
        pc=q
    assert {((n*65-0xf39d)&0xffff)+1 for n in range(40)}==FLAGS
    # Covers arbitrary interleavings. Even an earlier, stale flag read
    # remains in this same set. The direct mechanical-retreat slot is
    # outside FLAGS and can have bit 7 set.
    assert len(FLAGS)==40 and 0x817 not in FLAGS
    for b in range(128):
        next_values = {0xb926:{b|8},0x171c0:{b&127},0x226ce:{0,16},
                       0x22ecc:{1},0x234d6:{32},0x2d002:{b|64}}
        assert set(next_values)==WRITES and max(set.union(*next_values.values()))<128


def hits(code,rows):
    result = set()
    for p,row in rows.items():
        targets = {a for _,a in row}
        if st.word(code,p)&512 and targets & FLAGS:
            assert targets==FLAGS
            result.add(p)
    return result


def stores(code,graph,path):
    mem.startup(code,graph) # CRT zeroes all the flag bytes.
    assert all(0x4a8<=a<0x17d5 for a in FLAGS)
    owners = mem.axis.allocation(path)
    assert all(owners[a][:2]==(0xc63,2605) for a in FLAGS)
    objects.allocation(path)
    irq = objects.irq
    pcs = set(graph[1])
    origins = defaultdict(set)
    for v in irq.VECTORS:
        edges = {}
        pcs.update(irq.audit(code,v,edges=edges)[1])
        writes = objects.walk(code,v)
        assert all(t<=objects.expected()[p] for p,t in writes.items())
        assert {k for k,t in writes.items() if t&FLAGS}==({0x2d002} if v==17 else set())
        if v==17:
            planar(code,edges)
            for u,children in edges.items():
                for w in children:
                    origins[w[0]].add(u[0])
    invariant(code,graph,origins)
    assert not {p for p in pcs if st.word(code,p)&0xfe0f==0x9200 and st.word(code,p+2) in FLAGS}
    # The Y geometry argument can denote either direct or queued lines.
    # The remaining active-line Y sites in solo_qual_motion are reads.
    offsets.geometry(code,graph)
    y = offsets.offsets(code,graph,set())
    assert not {p for p,(_,t) in y.items() if st.word(code,p)&512 and set(t)&FLAGS}
    rows,_ = st.analyze(code,graph,owners,mem.queue.labels(code,graph))
    assert hits(code,rows)=={0xb926,0x226ce,0x22ecc,0x234d6}
    assert hits(code,mem.spill.analyze(code,graph,owners))=={0x171c0}
    assert not hits(code,mem.axis.analyze(code,graph,owners))


def residual(code,path):
    # Replay the remaining X/Z assignments. Verify the complete reviewed
    # target sets, not just the count of instructions.
    job = path,inventory.BASES[inventory.DURABLE],(inventory.DURABLE[0],*inventory.irq.PINS[0][1:])
    groups,remaining,*_ = inventory.inspect(job)
    assert not remaining
    rows = sorted((p,sorted(t)) for group,_ in groups for p,t in group.items())
    assert len(rows)==len(dict(rows))==1641
    assert sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()==audit.TARGETS
    assert not hits(code,dict(rows))


def check(path):
    if not __debug__:
        raise RuntimeError('Assertions required')
    build = builds.inspect(path)
    assert build.info['archiveSha256']==inventory.DURABLE[0]
    code = build.flash[:build.text_size]
    graph = st.local.frame.fg.graph(code)
    stores(code,graph,path)
    residual(code,path)
    return dict(conditional=True,releaseProof=False,slots=len(FLAGS),
                writers=list(map(hex,sorted(WRITES))),blocked=False)


if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1]).resolve()),sort_keys=True))
