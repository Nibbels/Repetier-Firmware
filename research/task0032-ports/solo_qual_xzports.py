"""Linked X44 #2997 and #1433, fixed I/O and serial rings through X/Z."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_xzstatic as st
from solo_qual_posttext import block
from solo_qual_startup import startup
from solo_qual_offset import straight, irq, word

# Exact I/O addresses in the AVR data space, no SRAM object assumed.
IO = {
    0xa0: (0x24620, 0x24670, 0x36eb0, 0x36eb4),
    0xa1: (0x24626, 0x24674),
    0xc1: (0x2a0d2, 0x2a10a),
    0x102: (0x36ea6, 0x36eaa),
    0x104: (0x2a49a, 0x2a49e),
    0x105: (0x6d16, 0x6d1a, 0x6d66, 0x6d6a),
    0x107: (0x2a48e, 0x2a492, 0x2a4a0, 0x2a4a4, 0x2a4a6, 0x2a4aa),
    0x108: (0x2a4b4, 0x2a4b8, 0x2a4c0, 0x2a4c4, 0x2a4cc, 0x2a4d0, 0x36e96, 0x36e9a),
}


def fixed(code, graph):
    uses, _ = st.collect(code, graph)
    pcs = set()
    for address, sites in IO.items():
        assert 0x60 <= address < 0x200
        for p in sites:
            if uses[p] and all((value, q) == ((address, 0), 0) for root, value, q in uses[p]):
                pcs.add(p)
    return pcs


def rings(code, graph, objects):
    _, edges, rev, _ = graph
    assert objects[0x526][:2] == (0x526, 258)
    assert objects[0x62a][:2] == (0x62a, 66)
    # RX has 256 data bytes plus two indices. All three readers
    # zero the high byte immediately before adding the base.
    for p in (0xf204, 0xf228, 0xf65a):
        straight(code, rev, p-6, 'f0e0ea5dfa4f6081' if p == 0xf65a else 'ff27ea5dfa4f2081')
    # TX has 64 data bytes plus two indices. Only direct writers of
    # the head are the reset and the two masked publications.
    interrupts = set().union(*(irq.audit(code, v)[1] for v in irq.VECTORS))
    stores = {p for p in set(edges) | interrupts if word(code, p) & 0xfe0f == 0x9200
              and word(code, p+2) == 0x66a}
    assert stores == {0x2a02a, 0x2a09e, 0x2a0f4} and not stores & interrupts
    straight(code, rev, 0x2a0ce, 'e1ecf0e010821092c0001092c50083e08093c40086e08093c200'
             '109227061092260610926b0610926a06')
    block(code, graph, 0x29fd2, 0x2a04a, 'c3e432443d25c55cbbdc3f686a0cb00c4b4bfc12935e86d0d2da35843fbd21a6')
    block(code, graph, 0x2a05a, 0x2a0ce, '188a4b265e9cf776030116e9aad5c1215b1a67da867d98913d5924ca131afa4d')
    assert rev[0x29ff6] == {0x29ff4, 0x2a008} and rev[0x2a092] == {0x2a070, 0x2a07c}
    assert word(code, 0x2a004) == word(code, 0x2a068) == 0x739f
    for start in range(64):
        n = start
        for i in range(1, 64):
            assert 0x62a <= 0x62a+n < 0x66a
            n = (n+1) & 63
            assert n == (start+i) % 64
    return {0xf204, 0xf228, 0xf65a, 0x2a000, 0x2a09c}


def verify(code, graph, objects):
    st.local.verify(code, graph)
    startup(code, graph)
    io = fixed(code, graph)
    assert len(io) == 30 and sum(bool(word(code, p) & 512) for p in io) == 18
    sites = io | rings(code, graph, objects)
    assert len(sites) == 35 and sum(bool(word(code, p) & 512) for p in sites) == 20
    return sites


def controls(code, graph, objects, sites):
    # Move one pointer to SRAM and three others to neighbouring ports.
    changes = ((0x2a498, 0xe0b2, 0x2a49e), (0x6d10, 0xe006, 0x6d6a),
               (0x2461c, 0xeaa1, 0x24670), (0x36ea2, 0xe0e3, 0x36eaa))
    data = bytearray(code)
    for p, x, site in changes:
        assert site in sites and word(code, p) != x
        data[p:p+2] = x.to_bytes(2, 'little')
    after = fixed(data, graph)
    assert all(site not in after for p, x, site in changes)
    other = ((0xf1fe, 0xe0f1), (0xf656, 0x5de9), (0x2a004, 0x779f), (0x2a068, 0x779f))
    for p, x in other:
        data = bytearray(code)
        assert word(data, p) != x
        data[p:p+2] = x.to_bytes(2, 'little')
        try:
            rings(data, graph, objects)
        except AssertionError:
            continue
        raise AssertionError(hex(p))
    return len(changes)+len(other)


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        st.prior.objects(path)
        objects = st.allocation(path)
        graph, _ = st.local.check(code)
        sites = verify(code, graph, objects)
        results.append(sites)
        print('XZ_PORTS', path.name, len(sites), 'controls',
              controls(code, graph, objects, sites), flush=True)
    assert results[0] == results[1]
    print('XZ_PORTS_BOTH writes=20 reads=15 releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
