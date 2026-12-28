"""X44 #2997 and #1433, foreground Com::print RAM strings. Pass both ZIPs in order."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_offset as prior
import solo_qual_ui as ui
from solo_qual_offset import caller_window, frame, irq, region, straight, transitive, word


def block(code, graph, a, b, digest):
    # The manual branch arguments apply only to these exact linked bodies.
    assert sha256(code[a:b]).hexdigest() == digest, hex(a)
    _, edges, rev, _ = graph
    ps = set(range(a, b, 2))
    assert all(rev[p] <= ps for p in (ps & edges.keys()) - {a})


def unchanged(code, graph, a, b, pair):
    ps = region(graph, a, b)
    for p in ps | transitive(graph, ps):
        x = word(code, p)
        for r in (pair, pair+1):
            # Also include the high-register immediate instructions.
            assert not ui.low_write(x, r)
            assert not (x >> 12 in (4, 5, 6, 7, 14) and 16 + (x >> 4 & 15) == r)


def output(code, graph):
    _, _, rev, calls = graph
    assert rev[0x6da8] == {0x546e, 0x6ece, 0x34cce}
    assert all(calls[p] == 0x6da8 for p in rev[0x6da8])
    assert code[0x6da8:0x6dc0] == bytes.fromhex('cf93df93ec018991882319f00f942d50facfdf91cf910895')
    assert rev[0x6dae] == {0x6dac, 0x6db8} and calls[0x6db4] == 0x2a05a
    assert all(rev[p] <= set(range(0x6da8, 0x6dc0, 2)) for p in range(0x6daa, 0x6dc0, 2)
               if p != 0x6db6)
    assert not {0xf3c4, 0xf772, 0x6da8} & transitive(graph, {0x6db4})
    assert calls[0x6db4] not in frame.LOOSE_Y


def decimal(code, graph):
    _, _, rev, _ = graph
    straight(code, rev, 0x6ea2, 'cf93df9300d000d000d01f921f92cdb7deb79b01ac01be01655f7f4f'
             'ce0101960e94ee36fc011082ce0101960e94d436')
    assert caller_window(code, graph, 0x6ec0, 1, 11) == (1, 11, 11)
    block(code, graph, 0x6ddc, 0x6e6a, '6443b01f6f713e7dea885c12069cdf60de0fd0183349c23d3a16e28d4fcabaad')
    # Unsigned subtraction stops at a strict remainder. One ST X at
    # most per position. The exclusive digit limit Y+11 is never used.
    for top, upper in ((4, 65535), (9, 2**32-1)):
        for i in range(top, -1, -1):
            a = 0x637 + 4*i
            power = int.from_bytes(code[a:a+4], 'little')
            assert power == 10**i and upper // power < 10
            assert 1 + top - i < 11
            upper = power - 1
        assert top + 2 <= 11  # space for ST Z,r1 at 0x6ec8


def receiver(code, graph):
    _, edges, rev, _ = graph
    assert rev[0x33c1e] == {0xd6b8, 0xf772} and rev[0x5110] == {0xf960}
    straight(code, rev, 0xd6b4, 'ce0101960f940f9e')  # other local instance
    for p, raw in (
        (0xf542, '80912807882321f08091ec168111d7cf10922807'),
        (0xf5da, '80912407803608f097cf'),
        (0x1034c, '80912407803609f09ec9'),
        (0x10370, '80912407803608f48cc9cbc8'),
        (0xf86c, '4091260741112dc0'), (0xf95a, '411125c0c9010e948828')):
        assert code[p:p+len(raw)//2] == bytes.fromhex(raw)
    straight(code, rev, 0xf76e, '84e297e00f940f9ea82e882309f4e7c5')
    region(graph, 0xf542, 0xf772)
    block(code, graph, 0x33c1e, 0x33cc6, 'df23b3cfae9b1571ec93f2cd2f3f693758234063aa91c2037dfd27fd2fcc2712')
    assert word(code, 0x33cac) == 0x8215  # ASCII NUL at frame+5+old length
    assert 0x724 + 5 + 95 == 0x724 + 101 - 1
    assert edges[0xf77a] == {0xf77c, 0xf77e}
    unchanged(code, graph, 0xf86c, 0xf95a, 20)
    for a, b in ((0xf77e, 0xf960), (0xf77e, 0xfa56), (0x5110, 0x546a)):
        ps = region(graph, a, b)
        assert not {0xf772, 0xf75e, 0xf91e, 0x10216} & (ps | transitive(graph, ps))
    block(code, graph, 0x5110, 0x54f4, 'fbd1eaae7be4572f3095b6025e189aa83079c53c3d3d4b2955ea3f9d7c0e21cc')
    straight(code, rev, 0x546a, '89e297e00e94d436')
    region(graph, 0x52d6, 0x5318)
    # The sole ASCII text case also sets M before setting bit 15.
    assert code[0x52d0:0x52e0] == bytes.fromhex('689481f8998288826537710509f0a4cf')
    assert code[0x530c:0x531e] == bytes.fromhex('f8011082e092280788819981906899838883')


def binary(code, graph):
    block(code, graph, 0x33b94, 0x33c1e, '8ffa387b42a52af922994c7ce8da1a6a1347222442802078fd5c86f72c817a62')
    block(code, graph, 0xfa56, 0xfd62, 'c5d7bcfeb83baa49c42a796a0d32e6da5ae458b8044854289bddaa369c83ef25')
    assert code[0x33c6c:0x33c7e] == bytes.fromhex('ce0105960f94ca9d898381e09981911380e0')
    assert code[0xfaac:0xfab8] == bytes.fromhex('20ff18c0fc0141915191cf01')
    assert code[0xfb30:0xfb3a] == bytes.fromhex('f7012081318121ff0ec0')
    tests = (0xfb56, 0xfb5a, 0xfb82, 0xfbaa, 0xfc16, 0xfc3e)
    for i, (p, dest) in enumerate(zip(tests, (0xfd2c, 0xfb70, 0xfb98, 0xfbc0, 0xfc2c, 0xfc54))):
        assert word(code, p) == (0xfd23, 0xff24, 0xff25, 0xff26, 0xff32, 0xff33)[i]
        assert code[dest:dest+10] == bytes.fromhex('4d915d916d917d91cd01')
    assert code[0xfd06:0xfd12] == bytes.fromhex('93a782a7880d911ddc011c92')
    assert code[0xfd54:0xfd60] == bytes.fromhex('93a782a7880d911dfc011082')
    # No M,G,F,T in this branch. Extension loops clear one set bit
    # at a time, hence only popcount matters. V2 rejects bits 11..15.
    assert 6 + 4*6 + 2 + 4*16 + 1 + 79 < 256
    maximum = 0
    for bits in range(128):
        fields = 2*(bits & 1) + 4*(bits >> 1).bit_count()
        for v2 in (False, True):
            for count in range(12 if v2 else 1):
                for n in (range(80) if v2 else (16,)):
                    length = 4 + fields + (3 + 4*count if v2 else 0) + n
                    if length > 96:
                        continue
                    first = (0x72e if v2 else 0x72b) + fields + 4*count
                    assert 0x729 <= first <= first+n == 0x729 + length - 2
                    maximum = max(maximum, first+n)
    assert maximum == 0x729+94


def queue(code, graph):
    _, edges, rev, calls = graph
    assert code[0x50be:0x50ce] == bytes.fromhex('27e1a8eab4e001c01d92a53db207e1f7')
    assert {p for p in edges if word(code, p) & 0xfe0f == 0x9200 and
            word(code, p+2) == 0x16ea} == {0xf3d6, 0xf3e6}
    assert code[0xf3c4:0xf40c] == bytes.fromhex(
        '8091ec16882361f08091ea168f5f823041f08093ea168091ec1681508093ec1608951092ea16f7cf'
        '8091ec16882349f08091ea162de2829fc00111248057994e089590e080e00895')
    straight(code, rev, 0x36452, '0e94f6798c01892b09f459c0')
    unchanged(code, graph, 0x36456, 0x364c0, 16)
    straight(code, rev, 0x364c0, 'c8010f94f4a0')
    assert rev[0x341e8] == {0x364c2}
    straight(code, rev, 0x341e8, '4f925f926f927f928f929f92af92bf92cf92df92ef92ff920f931f93cf93df93'
             'cdb7deb7e8970fb6f894debf0fbecdbf6c01')
    ps = region(graph, 0x34218, 0x34cc0)
    assert not any(ui.low_write(word(code, p), r) for p in ps for r in (12, 13))
    assert ui.restore(code, graph, {calls[p] for p in ps & calls.keys()}, (12, 13)) == 85
    assert not {0xf3c4, 0xf772} & transitive(graph, ps)
    unchanged(code, graph, 0x34294, 0x34aaa, 18)
    assert code[0x34290:0x34298] == bytes.fromhex('f601208131818111')
    assert code[0x342e0:0x342e4] == bytes.fromhex('22ffd6c3')
    assert code[0x34a90:0x34aac] == bytes.fromhex('21ff04c0c6010e94bc57e1cb31ff04c081e00e94bda5dbcb30ff2ac0')
    assert {0x342e2, 0x34a92, 0x34a9e, 0x34aaa} <= ps
    assert not {0x342e4, 0x34a94, 0x34aa0, 0x34aac} & ps
    assert code[0x34cc0:0x34cd2] == bytes.fromhex('f6018081918197ff04c082a593a50e94d436')
    region(graph, 0x34cc0, 0x34cce)


def verify(code, graph):
    for check in (output, decimal, receiver, binary, queue):
        check(code, graph)
    return {0x6dae}


def controls(code, graph):
    cases = ((output, 0x6dae), (output, 0x6db0), (decimal, 0x637), (decimal, 0x6ec8),
             (decimal, 0x6e48), (receiver, 0xf5de), (receiver, 0x33cac), (receiver, 0x546a),
             (receiver, 0x52d2), (binary, 0x33c16), (binary, 0xfd10), (binary, 0xfd5e),
             (queue, 0xf3d2), (queue, 0x34cca))
    for check, p in cases:
        mutated = bytearray(code)
        mutated[p] ^= 1
        try:
            check(mutated, graph)
        except AssertionError:
            continue
        raise AssertionError(('accepted', hex(p)))
    return len(cases)


def run(arduino, native):
    for path, pins in zip((arduino, native), irq.PINS, strict=True):
        prior.objects(path)
        prior.prior.objects(path)
        code = irq.image(path, pins)
        graph, interrupts = prior.prior.check(code)
        assert not any(word(code, p) & 0xfe0f == 0x9200 and
                       word(code, p+2) in (0x16ea, 0x16ec, 0x728) for p in interrupts)
        assert verify(code, graph) == {0x6dae}
        print('POSTTEXT', path.name, 'read', 1, 'callers', 3, 'controls', controls(code, graph), flush=True)
    print('POSTTEXT_BOTH', 1, 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
