"""Linked X44 #2997 and #1433, current and previous PrintLine slots."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_xzstatic as st
from solo_qual_xzaxis import origins
from solo_qual_xzspill import stable, caller_window, straight, region, irq, word


def intact(code, graph, start, end, pair):
    tables, _, _, calls = graph
    for p in region(graph, start, end)-{end}:
        x = word(code, p)
        assert p not in calls and p not in tables
        assert st.overwrites(x) != pair or (pair == 26 and (x & 0xd3f8 == 0x81b0 or x == 0xe0b4)), (hex(p), pair)
        if pair == 26:
            assert x & 0xfc00 != 0x9000 or x & 15 not in (13, 14)


def labels(code, graph):
    _, _, rev, calls = graph
    z, x = (30, ('line', 0)), (26, ('line', 0))
    extra = {}
    for pc in (0x229b4, 0x22ab6, 0x22bb8, 0x22e8a, 0x22f0c, 0x23086, 0x230a0, 0x23376):
        assert [origins(code, graph, pc, i) for i in (2, 3)] == [{0x2269a}, {0x2269c}]
        straight(code, rev, pc-14, '21e4229df001239df00d1124ed59f34f' if pc == 0x22f0c
                 else '81e4829df001839df00d1124ed59f34f')
        extra[pc] = z
    straight(code, rev, 0xb912, 'e0918e16b1e4eb9ff0011124ed59f34f')
    extra[0xb920] = z
    straight(code, rev, 0x22ea8, 'f1e4ef2e')
    assert origins(code, graph, 0x22eba, 14) == {0x22eaa}
    straight(code, rev, 0x22eb6, 'e0918e16ee9ef0011124ed59f34f')
    extra[0x22ec2] = z

    # n -> (n+39)%40 for n in 0..39. At each call the
    # address passed to r24:r25 names the local copy of n.
    straight(code, rev, 0x20db2, 'fc019081992319f09150')
    straight(code, rev, 0x20dbc, '90830895')
    straight(code, rev, 0x20dc0, '97e2fccf')
    assert rev[0x20dbc] == {0x20dba, 0x20dc2} and rev[0x20dc0] == {0x20db8}
    assert caller_window(code, graph, 0x2312e, 73, 1) == (73, 111, 1)
    straight(code, rev, 0x2312e, '80918e162a968faf2a97ce01875b9f4f0f94d9062a96afac2a974a2d50e081e4'
             '849fd001859fb00d1124ad59b34f11969c9111979111')
    extra[0x2315a] = x
    assert rev[0x23166] == {0x23162}
    straight(code, rev, 0x23166, '00918e16202f30e0829ff001839ff00d1124ed59f34f')
    extra[0x2317a] = z
    intact(code, graph, 0x2314a, 0x231c4, 20)
    intact(code, graph, 0x2316c, 0x231c4, 18)
    straight(code, rev, 0x231c4, '81e4849fb001859f700d1124db01ad59b34f7d01829fa001839f500d1124fa01ed59f34f')
    extra[0x231d4], extra[0x231e6] = x, z

    assert caller_window(code, graph, 0x380dc, 1, 2) == (1, 56, 2)
    straight(code, rev, 0x380dc, '80918e168a83ce0102960f94d9068a818983ce0101960f94d9061981212f30e081e4'
             '829fd001839fb00d1124ad59b34ffd01e05cff4f90819111')
    extra[0x3810a] = x
    assert rev[0x38118] == {0x38114}
    straight(code, rev, 0x38118, 'aa802a2c312c829df001839df00d1124bf016d59734f')
    extra[0x3812c] = 22, ('line', 0)
    for pc in (0x38194, 0x381cc):
        intact(code, graph, 0x380fa, pc, 18)
        straight(code, rev, pc, '81e4829ff001839ff00d1124ed59f34f')
        extra[pc+14] = z
    for pc in (0x381cc, 0x3853e, 0x38654):
        assert [origins(code, graph, pc, i) for i in (2, 3)] == [{0x3811a}, {0x3811c}]
    assert rev[0x381dc] == {0x381da}
    straight(code, rev, 0x381dc, 'e381829dd001839db00d1124ad59b34f')
    extra[0x381ea] = x
    straight(code, rev, 0x3853e, '21e4229dc001239d900d1124dc01ad59b34f')
    extra[0x3854e] = x
    straight(code, rev, 0x38654, '21e4229df001239df00d1124ed59f34f44a955a934e0a32ee1e4be2e')
    extra[0x38662] = z

    # The only non-arithmetic call on paths to another iteration
    # updates Y+1 through the same bounded decrement.
    span = stable(code, graph, 0x380f2, 0x38670, 1, 2)
    assert {k for k in span if calls.get(k, 0x40000) < 0x3b900} == {0x387b0}
    assert caller_window(code, graph, 0x387ac, 1, 1) == (1, 56, 1)
    straight(code, rev, 0x387ac, 'ce0101960f94d906a394a801c701b60159cf')
    assert rev[0x38670] == {0x387bc, 0x3866e}
    straight(code, rev, 0x38670, 'a9812a2f30e0b4e0ab16d1f0')
    for pc in (0x3867c, 0x386b0, 0x386f4, 0x38758):
        assert origins(code, graph, pc, 11) == {0x3866e}
        intact(code, graph, 0x38674, pc, 18)
        straight(code, rev, pc, 'b29ef001b39ef00d1124ed59f34f')
        extra[pc+12] = z
    for pc in (0x38696, 0x38708, 0x38730):
        assert origins(code, graph, pc, 11) == {0x3866e}
        intact(code, graph, 0x38670, pc, 26)
        straight(code, rev, pc, 'ab9dd0011124a558b34f' if pc == 0x38730 else 'ab9df0011124e558f34f')
        extra[pc+8] = 26 if pc == 0x38730 else 30, ('line', 24)
    return extra


def verify(code, graph, objects):
    known = st.verify(code, graph, objects)
    rows, _ = st.analyze(code, graph, objects, labels(code, graph))
    assert known <= rows.keys()
    delta = {p: proof for p, proof in rows.items() if p not in known}
    assert len(delta) == 112 and sum(bool(word(code, p) & 512) for p in delta) == 23
    assert {a for proof in delta.values() for a, _ in proof} == {0xc63}
    data = repr(sorted((p, sorted(proof)) for p, proof in delta.items())).encode()
    assert sha256(data).hexdigest() == '0cc58804a64d65f7e6f26ba06e356b1cc67395338fa6943617aba40c6cd127f1'
    return set(delta)


def controls(code, graph, objects, sites):
    changes = ((0x22ea8, 0xe4f2), (0x20dc0, 0xe298), (0x2313a, 0x5b86),
               (0x380e4, 0x9603), (0x387ae, 0x9602), (0x38736, 0x58a4))
    for p, x in changes:
        data = bytearray(code)
        assert word(data, p) != x
        data[p:p+2] = x.to_bytes(2, 'little')
        try:
            labels(data, graph)
        except AssertionError:
            continue
        raise AssertionError(hex(p))
    data = bytearray(code)
    assert word(code, 0x22ec6) == 0x5ca0
    data[0x22ec6:0x22ec8] = bytes.fromhex('af5b')
    _, left = st.analyze(data, graph, objects, labels(data, graph))
    assert 0x22eca in sites & left
    return len(changes)+1


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        st.prior.objects(path)
        objects = st.allocation(path)
        graph, _ = st.local.check(code)
        sites = verify(code, graph, objects)
        results.append(sites)
        print('XZ_QUEUE', path.name, len(sites), 'controls',
              controls(code, graph, objects, sites), flush=True)
    assert results[0] == results[1]
    print('XZ_QUEUE_BOTH writes=23 reads=89 releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
