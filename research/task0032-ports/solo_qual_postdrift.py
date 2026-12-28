"""X44 #2997 and #1433, both drift initialization loops and their common object."""
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from solo_qual_pointer import frame, irq, word, straight


def verify(code, graph):
    _, edges, rev, calls = graph
    assert 0x1b9ee in calls.values() and calls[0x1b9f6] == 0x8b54
    straight(code, rev, 0x1b9ee, '0f931f93cf93df930e94aa45ab01bc018091310a81114dc0')
    assert rev[0x1ba06] == {0x1ba02}
    straight(code, rev, 0x1ba06, '1092710910922c0a10922f0a10922e0a8091050a9091060a'
             '9093250a8093240a1092330a1092300ae2e7f9e0309761f0')
    assert rev[0x1ba36] == {0x1ba34}
    straight(code, rev, 0x1ba36, 'a6ebb9e08ce1ed01')
    assert rev[0x1ba44] == {0x1ba42}
    straight(code, rev, 0x1ba44, '80e4df01')
    # Z = 0x972. SBIW Z,0 leaves it unchanged. The Y loop advances Y,
    # leaving Z intact for MOVW X,Z in the second loop.
    def address(p):
        return frame.immediate(word(code,p)) + 256*frame.immediate(word(code,p+2))

    def loop(p, raw, start):
        assert rev[p] == {p-2, p+4}
        straight(code, rev, p, raw)
        assert set(edges[p+4]) == {p, p+6}
        count = frame.immediate(word(code, p-4))
        assert count != 0
        # ST ptr+,r1 / DEC r24 / BRNE -3. No skipped first iteration.
        return set(range(start, start+count))

    y = loop(0x1ba3e, '19928a95e9f7', address(0x1ba36))
    x = loop(0x1ba48, '1d928a95e9f7', address(0x1ba2e))
    assert rev[0x1ba4e] == {0x1ba34,0x1ba4c}
    straight(code, rev, 0x1ba4e, '4093b2095093b3096093b4097093b509')
    stamp = {word(code, p+2) for p in range(0x1ba4e,0x1ba5e,4)}
    assert (len(x),len(stamp),len(y)) == (64,4,28)
    assert x | stamp | y == set(range(0x972,0x9d2)) < set(range(0x950,0xa34))
    return {0x1ba3e}


def controls(code, graph):
    cases = ((0x1ba30,0xe0f8), (0x1ba36,0xeba7), (0x1ba3a,0xe180),
             (0x1ba3c,0x01ef), (0x1ba3e,0x921a), (0x1ba40,0x959a),
             (0x1ba44,0xe481), (0x1ba46,0x01de), (0x1ba48,0x921e),
             (0x1ba54,0x09b4))
    for p, new in cases:
        assert word(code,p) != new
        data = bytearray(code)
        data[p:p+2] = new.to_bytes(2,'little')
        try:
            verify(data, graph)
        except AssertionError:
            continue
        raise AssertionError(('accepted mutation',hex(p)))
    for p in (0x1ba3e,0x1ba44,0x1ba48):
        tables, edges, rev, calls = graph
        try:
            verify(code,(tables,edges,rev | {p:rev[p] | {0x1ba04}},calls))
        except AssertionError:
            continue
        raise AssertionError(('accepted extra edge',hex(p)))
    return len(cases)+3


def run(arduino, native):
    for path, pins in zip((arduino,native),irq.PINS,strict=True):
        code = irq.image(path,pins)
        with ZipFile(path) as z:
            assert '00800950 000000e4 B Calibration::scanPressure' in (
                z.read(irq.BOARD+'/symbols.txt').decode().splitlines())
        graph = frame.fg.graph(code)
        frame.audit(code,graph)
        assert verify(code,graph) == {0x1ba3e}
        print('DRIFT',path.name,'Y+',28,'X+',64,'stamp',4,'controls',controls(code,graph))
    print('DRIFT_BOTH releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
