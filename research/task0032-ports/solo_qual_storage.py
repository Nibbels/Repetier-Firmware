"""X44 #2997 and #1433, EEPROM buffer bounds. Python 3.11+, both original ZIPs."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_offset as prior
from solo_qual_pointer import frame, irq, word, straight
from solo_qual_temperature import sources, changed


# Frame-relative additions in low register pairs. The ADC uses r1 = 0.
LOW = {0x1c4f4: (10, 30, '5e019ee1a90eb11c'), 0x7262: (12, 67, '6e01f3e4cf0ed11c'),
       0x12310: (8, 91, '4e01bbe58b0e911c'), 0x143d4: (8, 58, '4e01bae38b0e911c'),
       0x1c5a4: (8, 59, '4e01fbe38f0e911c'), 0x1dece: (6, 68, '3e01b4e46b0e711c')}


def local(code, graph, k, r, size):
    _, _, rev, _ = graph
    if k == 0x12f3e:
        assert rev[k-2] == {0x12f2a} and r == 22
        straight(code, rev, 0x12f26, "be01112341f0")
        straight(code, rev, k-2, "685b7f4f")
        offset = 72
    elif k in LOW:
        pair, offset, raw = LOW[k]
        assert pair == r
        straight(code, rev, k-6, raw)
    else:
        x = word(code, k)
        assert r in (16, 20, 22, 24)
        if r == 24 and x & 0xff30 == 0x9600:
            offset = (x & 15) | ((x >> 2) & 48)
            start = k-2
        else:
            lo = word(code, k-2)
            assert x & 0xf0f0 == 0x4000 | (r-15) << 4
            assert lo & 0xf0f0 == 0x5000 | (r-16) << 4
            offset = 65536-frame.immediate(lo)-256*frame.immediate(x)
            start = k-4
        assert word(code, start) == 0x010e | r << 3, (hex(k), r, hex(start))
        assert all(rev[p] == {p-2} for p in range(start+2, k+2, 2))
    if k in (0x13650, 0x13660, 0x13716):
        # Two extra PUSH reserve argument bytes below the established frame.
        assert offset == 1 and size == 9
        for p in prior.region(graph, 0x1359c, k):
            assert not frame.written(word(code, p)) & 6 and word(code, p) != 0xbfcd
            assert graph[3].get(p) not in frame.LOOSE_Y
    else:
        prior.caller_window(code, graph, k, offset, size)
    return offset


def encoder(code, graph):
    _, edges, rev, calls = graph
    # Fixed instruction regions cover bytes(), length(), the constructor,
    # blockOf() and address(). Cross-check the data and arithmetic below.
    for a, b, digest in (
        (0x59b0, 0x5a8c, '74d6d1008d71aea42ff45c2a0945de15bf6a4df6d3ab9c73d7af42426c8c5acf'),
        (0x568e, 0x56a2, '11dee37558f90df376cae7b8ba3b68ce78ae60e8d2778fc8246bdf6c25486134'),
        (0x56d6, 0x570e, '722f427189b75cf3baf002911004b2ee15d5d0f37c01ead82ff9cabf1144ff55'),
        (0x570e, 0x5744, '254b694e483d303ccaccbf25b27b57b4f89856fb7cec6a71e04f39648e8e6257')):
        assert sha256(code[a:b]).hexdigest() == digest
        for p in range(a+2, b, 2):
            if p in edges and p not in (0x5732, 0x5a0a):
                assert rev[p] and all(a <= k < b for k in rev[p])
    assert rev[0x59b0] == {0x5ac4, 0x5aee, 0x5b10, 0x679e, 0x12c48}
    widths = set()
    for p, back in ((0x5ac4, 8), (0x5aee, 8), (0x5b10, 8), (0x679e, 14), (0x12c48, 10)):
        x = word(code, p-back)
        assert x & 0xf0f0 == 0xe020
        widths.add(frame.immediate(x))
        assert all(rev[k] == {k-2} for k in range(p-back+2, p+2, 2))
        for k in range(p-back+2, p, 2):
            y = word(code, k)
            assert y >> 8 == 1 and (y >> 4 & 15) != 9 or y >> 8 != 1 and not changed(y, 18)
    assert widths == {1, 2, 3, 4, 5}
    assert all(sources(code, graph, p, 16) == {(0x59b0, 24, True)} for p in (0x5a06, 0x5a74))
    # Constructor and use must have the same object and frame. No external
    # argument to bytes() except through the three wrappers and 0x66da.
    ctors = {0x12b38: 1, 0x1359c: 1, 0x1c502: 30, 0x1dd3a: 44}
    assert rev[0x56d6] == ctors.keys()
    for p, offset in ctors.items():
        (k, r, entry), = sources(code, graph, p, 24)
        assert not entry and local(code, graph, k, r, 9) == offset
    for root in (0x59b0, 0x5aa8, 0x5ad6, 0x5afc, 0x66da):
        for p in rev[root]:
            assert calls[p] == root
            (k, r, entry), = sources(code, graph, p, 24)
            if entry:
                assert k in (0x5aa8, 0x5ad6, 0x5afc, 0x66da) and r == 24
                assert root == 0x59b0 or k == 0x66da and root in (0x5aa8, 0x5afc)
                continue
            ctor = 0x12b38 if p < 0x13000 else 0x1359c if p < 0x14000 else 0x1c502 if p < 0x1d000 else 0x1dd3a
            prior.region(graph, ctor, p)
            assert local(code, graph, k, r, 9) == ctors[ctor]
    lengths = code[0x21f3:0x21f3+22]
    assert lengths[0] == 0 and min(lengths[1:]) > 0 and max(lengths) == 26
    for p in ctors:
        (k, r, entry), = sources(code, graph, p, 20)
        if entry:
            assert k in (0x12ad4, 0x13568) and r == 20
            ends = [next(iter(sources(code, graph, q, 20))) for q in rev[k]]
            assert all(len(sources(code, graph, q, 20)) == 1 for q in rev[k])
        else:
            ends = [(k, r, False)]
        for t, reg, external in ends:
            assert not external
            local(code, graph, t, reg, 26)
    # Valid constructor implies block 1..21 and matching length. blockOf
    # excludes every field outside 0x800..0xbff. Thus field+width cannot wrap.
    for b in range(1, 22):
        base = 0x800+32*(23 if b == 19 else b)
        first = base+3
        for n in widths:
            for field in range(first, first+lengths[b]-n+1):
                delta = (field-3-base) & 255
                assert delta == field-first and delta+n <= lengths[b]
                for i in range(n):
                    assert 0 <= delta+i < 26
    return {0x5a08, 0x5a76, 0x5a78, 0x5a82}


def readers(code, graph):
    _, _, rev, calls = graph
    # The holder passed in r16 to 0x16c24 contains the r22 storage pointer.
    holders = {
        0x11d00: (0x11cf0, 1, 22, '7a836983fc82eb82dd828e010f5f1f4f'),
        0x127ac: (0x12782, 78, 8, '60969fae8eae60976296ffaeeeae6297a7963fada79763963faf63978e01025b1f4fac019b01b401c501'),
        0x143ec: (0x143d6, 44, 8, '9da68ca61fa70ea7e8aa025f1f4fac019b01b401c501'),
        0x1df10: (0x1def8, 59, 6, '7cae6bae1eaf0daf82e08faf035e1f4fa2019101b301c501'),
        0x1c5be: (0x1c5a6, 50, 8, '9baa8aaabdaaacaa1eab8e010e5c1f4fac019b01b401c101')}
    assert rev[0x16c24] == holders.keys()
    for p, (start, offset, reg, raw) in holders.items():
        straight(code, rev, start, raw)
        assert start+len(bytes.fromhex(raw)) == p and rev[p] == {p-2}
        assert sources(code, graph, start, reg) == sources(code, graph, p, 22)
        prior.caller_window(code, graph, start, offset, 2)
    for k in (0x143e0, 0x1df04):
        (q, r, entry), = sources(code, graph, k, 16)
        assert not entry and local(code, graph, q, r, 2) == 30
    straight(code, rev, 0x16c5a, '21961faf0eaf2197')
    assert sources(code, graph, 0x16c5a, 16) == {(0x16c24, 16, True)}
    for p in rev[0x110b8]:
        (k, r, entry), = sources(code, graph, p, 24)
        assert not entry and local(code, graph, k, r, 2) == 63
        prior.region(graph, 0x16c60, p)
    straight(code, rev, 0x110b8, '9f92af92bf92cf92df92ef92ff920f931f93cf93df93d62f7a01a22efc01c080d180f60180819181')
    assert rev[0x110e0] == {0x110de}
    # Split register pair and two explicit stack spills.
    straight(code, rev, 0x1c5ce, 'e82c892c')
    straight(code, rev, 0x1c69c, '6e2d782dc101')
    assert sources(code, graph, 0x1c5ce, 8) == {(0x1c5a4, 8, False)}
    assert sources(code, graph, 0x1c69c, 14) == {(0x1c5ce, 14, False)}
    for k in prior.region(graph, 0x1c5d0, 0x1c69c):
        x = word(code, k)
        assert not (x >> 8 == 1 and x >> 4 & 15 == 4)
        assert not changed(x, 8) or x >> 4 & 31 == 9
    straight(code, rev, 0x1df20, '67966fae679768967fae6897')
    straight(code, rev, 0x1e02c, '67966fad679768967fad6897c301')
    prior.region(graph, 0x1df2a, 0x1e02c)
    assert sources(code, graph, 0x1df20, 6) == {(0x1dece, 6, False)}
    straight(code, rev, 0xae26, '9b878a87')
    straight(code, rev, 0xae92, '8a859b85')
    prior.region(graph, 0xae28, 0xae92)
    assert sources(code, graph, 0xae26, 24) == {(0xadf4, 24, True)}
    redirects = {0x110e0: (0x16c24, 22, True), 0x1c6a2: (0x1c5a4, 8, False),
                 0x1e03a: (0x1dece, 6, False), 0xae96: (0xadf4, 24, True)}

    def trace(root, reg, size, path):
        assert root not in path and root in calls.values() and rev[root]
        for p in rev[root]:
            (k, r, entry), = sources(code, graph, p, reg)
            if p in redirects:
                assert k == {0x110e0: 0x110de, 0x1c6a2: 0x1c69e, 0x1e03a: 0x1e034, 0xae96: 0xae94}[p]
                k, r, entry = redirects[p]
            if entry:
                trace(k, r, size, path | {root})
            else:
                local(code, graph, k, r, size)

    sites = set()
    for root, size, row in ((0x10974, 2, (0x109bc, 0x109be, 0x109f8, 0x109fa)),
                             (0x10ee2, 2, (0x10f2c, 0x10f2e, 0x10f62, 0x10f64)),
                             (0xad32, 11, (0xadce,))):
        trace(root, 24, size, set())
        for p in row:
            assert sources(code, graph, p, 28) == {(root, 24, True)}
            x = word(code, p)
            assert x & 0xd208 == 0x8008
            assert ((x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)) < size
            sites.add(p)
    return sites


def verify(code, graph):
    return encoder(code, graph) | readers(code, graph)


def controls(code, graph):
    cases = ((0x5a08, 0x8619, encoder), (0x5a80, 0x01ea, encoder),
             (0x12c3e, 0xe026, encoder), (0x1384a, 0x5c48, encoder),
             (0x13650, 0x9602, encoder), (0x1c4f0, 0xe19f, encoder),
             (0x109be, 0x819a, readers), (0x10f10, 0x01eb, readers),
             (0x1df22, 0xae7f, readers), (0x16c5c, 0xaf0f, readers),
             (0x725e, 0xe4f4, readers), (0xadce, 0x859b, readers))
    for p, x, check in cases:
        assert word(code, p) != x
        mutated = bytearray(code)
        mutated[p:p+2] = x.to_bytes(2, 'little')
        try:
            check(mutated, graph)
        except AssertionError:
            continue
        raise AssertionError(('accepted', hex(p)))
    return len(cases)


def run(arduino, native):
    results = []
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        code = irq.image(path, pins)
        graph, _ = prior.prior.check(code)
        sites = verify(code, graph)
        assert len(sites) == 13 and sum(bool(word(code, p) & 512) for p in sites) == 2
        results.append(sites)
        print('STORAGE', path.name, 'write', 2, 'read', 11,
              'controls', controls(code, graph), flush=True)
    assert results[0] == results[1]
    print('STORAGE_BOTH', len(results[0]), 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
