"""Linked X44 #2997 and #1433, TWI transfer descriptors through X/Z."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_xzstatic as st
from solo_qual_posttext import block, transitive
from solo_qual_startup import startup
from solo_qual_storage import local, sources
from solo_qual_xzspill import stable, straight, region, irq, word, frame

CANCEL, POLL, WAIT, START = 0x2a612, 0x2a640, 0x2a7b0, 0x2a7e4
SYNC, SUBMIT = 0xad32, 0xadf4
BODY = (
    (CANCEL, POLL, '0c0ac36e1d8d1d0baf4b482945fe2ffc758277b0cc2d6315ce8d365fbc28f24a'),
    (POLL, WAIT, '40073d88cdb822128b3bb93657a40271bdb1605f9d92c6a95d2874c45ebb0b1d'),
    (WAIT, START, '27a11a530c77019996f487d2cb54fdfbcaae8fd7ed328ef23018d9383d951749'),
    (START, 0x2a83c, '9e09f7b40a97a60554a674aa6ed5dccf878883abcefe33fedce9fa27d65df1ad'),
    (SYNC, SUBMIT, 'dc268fcf8ccdb0bd873125521521b119e59be7872ef953d9f8f5c9e65cc99121'),
    (SUBMIT, 0xaf78, 'f1f167f291af0426a671f35cad575cd80893172df97fee66f27cfca33de9c372'),
)


def descriptors(code, graph, objects):
    _, edges, rev, calls = graph
    for a, b, digest in BODY:
        block(code, graph, a, b, digest)
    users = {
        CANCEL: {0x9022, 0xada0, 0x18e96},
        POLL: {0x9204, 0xad78, 0x192f8, 0x2a7d8},
        WAIT: {0xae34, 0xaf44},
        START: {0x96e2, 0x970e, 0x9762, 0xa27c, 0xae80, 0xaf18, 0x169b8, 0x192ce, 0x193be},
        SYNC: {0xa28e, 0xae96}, SUBMIT: {0x727e, 0x7290, 0xa260, 0x35b04}}
    for root, pcs in users.items():
        assert rev[root] == pcs and all(calls[k] == root for k in pcs)

    # Global descriptors start at strainGauge and media+2.
    for a, base, n, pcs, raw in (
            (0x399, 0x399, 143, (0x9022, 0x9204, 0x96e2, 0x970e, 0x9762), '89e993e0'),
            (0x16ef, 0x16ed, 29, (0x18e96, 0x192f8, 0x169b8, 0x192ce, 0x193be), '8fee96e1')):
        assert all(objects[k][:2] == (base, n) for k in range(a, a+11))
        for pc in pcs:
            straight(code, rev, pc-4, raw)
            assert rev[pc] == {pc-2}

    # All local arguments come from live 11-byte frames. The submitter
    # stores the descriptor in Y+10/11, not the contents of the descriptor.
    for pc in users[SUBMIT] | {0xa27c, 0xa28e}:
        (p, r, entry), = sources(code, graph, pc, 24)
        assert not entry and p == (0x7262 if pc < 0x8000 else 0xa244 if pc < 0xb000 else 0x35aee)
        assert local(code, graph, p, r, 11) == (67 if p == 0x7262 else 1)
    assert sources(code, graph, 0xae26, 24) == {(SUBMIT, 24, True)}
    for pc in (0xae7c, 0xae92, 0xae9e, 0xaf14):
        stable(code, graph, 0xae28, pc, 10, 2)
    assert sources(code, graph, 0xad50, 24) == {(SYNC, 24, True)}
    for pc in (0xad76, 0xad9e):
        for k in region(graph, 0xad50, pc):
            assert calls.get(k) not in frame.LOOSE_Y and not frame.written(word(code, k)) & 6

    # Only START publishes a nonzero descriptor. Neither close nor
    # publication is interrupted by another direct writer of active_.
    touched = set().union(*(irq.audit(code, v)[1] for v in irq.VECTORS))
    stores = {k for k in set(edges) | touched if word(code, k) & 0xfe0f == 0x9200
              and word(code, k+2) in (0x789, 0x78a)}
    assert stores == {0x2a636, 0x2a63a, 0x2a672, 0x2a676, 0x2a80c, 0x2a810}
    assert not stores & touched and objects[0x789][:2] == (0x789, 2)
    assert 0x4a8 <= 0x789 < 0x17d4
    # START returns one on publication, both local continuations then
    # call SYNC before returning. SYNC returns after mismatch or cancel.
    straight(code, rev, 0xa27a, 'c6010f94f253882309f4')
    assert rev[0xa286] == {0xa282}
    straight(code, rev, 0xa286, '21e0b201a101c6010e949956')
    assert rev[0xae88] == {0xae86, 0xaf20} and rev[0xae8c] == {0xae88}
    assert rev[0xad9e] == {0xad9c, 0xadca}
    assert rev[0xadcc] == {0xad68, 0xad88}
    assert rev[0xadd4] == {0xadd2, 0xada6}
    # During SYNC the background service can start only global strain
    # gauge transfers. It cannot reach WAIT or publish a local descriptor.
    nested = transitive(graph, {0xadc2, 0xad6a, 0x2a7ce})
    assert nested & users[START] == {0x96e2, 0x970e, 0x9762}
    assert not nested & {WAIT, SYNC, SUBMIT}
    assert not transitive(graph, {0x2a7ce}) & stores and calls[0x2a7ce] not in frame.LOOSE_Y
    assert rev[0x2a7c0] == {0x2a7be, 0x2a7dc} and rev[0x2a7ce] == {0x2a7cc}


def offsets(code, graph):
    _, edges, _, calls = graph
    rows = {0xaea4: 10}
    for root, start in ((CANCEL, 0x2a62a), (POLL, 0x2a640), (START, 0x2a7ec)):
        assert word(code, start) == 0x01fc
        todo, seen = [(root, False)], set()
        while todo:
            p, valid = todo.pop()
            if (p, valid) in seen:
                continue
            seen.add((p, valid))
            assert p not in calls
            x = word(code, p)
            if x & 0xd008 == 0x8000 and p != 0x2a724:
                assert valid and st.displacement(x) < 11
                rows[p] = st.displacement(x)
            if st.overwrites(x) == 30:
                valid = p == start
            assert x & 0xfe0f not in (0x9001, 0x9002, 0x9005, 0x9007, 0x9201, 0x9202)
            todo.extend((k, valid) for k in edges[p])
    assert not rows.keys() & {0x2a6c6, 0x2a724, 0x2a754}
    return rows


def verify(code, graph, objects):
    st.local.verify(code, graph)
    startup(code, graph)
    descriptors(code, graph, objects)
    rows = offsets(code, graph)
    assert len(rows) == 38 and sum(bool(word(code, p) & 512) for p in rows) == 22
    assert sha256(repr(sorted(rows.items())).encode()).hexdigest() == (
        '6b5b4670e7194d43aca199ed2dac307ed98ad002f7b7c15d5d5719e73a03b2fa')
    return set(rows)


def controls(code, graph, objects, sites):
    changes = ((0x96de, 0xe98a), (0x192f4, 0xe08e), (0x35aee, 0x9602),
               (0xa282, 0xf009), (0xae7e, 0x859a), (0xadca, 0xc004))
    for p, x in changes:
        data = bytearray(code)
        assert word(data, p) != x
        data[p:p+2] = x.to_bytes(2, 'little')
        try:
            descriptors(data, graph, objects)
        except AssertionError:
            continue
        raise AssertionError(hex(p))
    data = bytearray(code)
    assert 0x2a824 in sites and word(code, 0x2a824) == 0x8782
    data[0x2a824] += 1
    try:
        offsets(data, graph)
    except AssertionError:
        return len(changes)+1
    raise AssertionError('descriptor[11]')


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        st.prior.objects(path)
        objects = st.allocation(path)
        graph, _ = st.local.check(code)
        sites = verify(code, graph, objects)
        results.append(sites)
        print('XZ_TWI', path.name, len(sites), 'controls',
              controls(code, graph, objects, sites), flush=True)
    assert results[0] == results[1]
    print('XZ_TWI_BOTH writes=22 reads=16 releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
