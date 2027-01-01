"""X44 c48c392c. Two ordinary M400 pumps suffice to reach one E comparison."""
from collections import Counter
import json
import sys
from .drain import AGAIN, M400, PUMP, compare, poll, prepare, resume
from .drain_mesh import bounds as mesh_bounds, shortest
from .images import load


def windows(img):
    # Reuse the check of the short retained comparison through 0x9e20
    # and the cost of each healthy transport call. No interpolation required.
    prices = {0x70ea: mesh_bounds(img)['0x70ea']}
    # A healthy terminal byte is zero. SUBI 1 gives 255, hence BRCC.
    assert [img.code[p][1:3] for p in (0x90a8, 0x90ac, 0x90ae, 0x90b0)] == [
        ('lds', ('r24', '0x0AA2')), ('subi', ('r24', '0x01')),
        ('cpi', ('r24', '0x06')), ('brcc', ('.+2',))]
    display = img.find('UIDisplay::serviceDisplay(')
    scan = img.find('handleScanWorkTasks(')
    for lo, hi in ((0x8b54, 0x8b6c), (0x70d2, 0x70ea), (0xf182, 0xf258),
                   (0xf40c, 0xf4ac), (0xde1a, 0xde26), (0xde26, 0xde32),
                   (display, display+0x2b6), (scan, scan+0x6a), (0x2a640, 0x2a7b0),
                   (0x9034, 0x9df2)):
        via = (0x90b4,) if lo == 0x9034 else ()
        prices[lo] = shortest(img, lo, hi, prices, via)
    # The unpaused wait calls the Processing pump with a nonzero state.
    assert img.code[0xa034][1:3] == ('ldi', ('r24', '0x01'))
    assert img.code[0xa036][1:3] == ('ldi', ('r25', '0x00'))
    assert img.code[0x9e02][1:3] == ('movw', ('r28', 'r24'))
    assert img.code[0x9e4a][1:3] == ('sbiw', ('r28', '0x00'))
    assert img.code[0x9e4c][1:3] == ('breq', ('.+6',))
    assert img.code[0x9e50][1:3] == ('call', ('0xf40c',))
    for start in (0x9e20, 0x9df2):
        prices[start] = shortest(img, start, 0x9f90, prices, (0x9e50,))
    assert prices[0x9e20]+prices[0x9df2] > 42*64
    # Already armed, no wait word. The old compare either has its flag
    # or still needs d ticks to match plus one for OCF0A.
    assert max(d for d in range(256) if (d+1)*64 < prices[0x9df2]) == 21
    return {hex(k): v for k, v in prices.items()}


def late_service(img, n, cancel):
    """Use actual pumps. Insert vectors at the admission cuts, not at physical times."""
    c = prepare(img, -n, 1, 40, 40, True, 1)
    events = Counter()
    grants = 0

    def grant(z=0):
        nonlocal grants
        poll(c, z, M400 if grants == 0 else AGAIN)
        grants += int(not z and c.state()[0] != 0)

    def pump():
        assert c.pc == PUMP
        resume(c, PUMP, AGAIN)
        assert 0x9e50 in {pc for pc, _, _ in c.trace}

    grant()
    resume(c, PUMP, 0x9e08)
    compare(c, 'wait', events)
    resume(c, 0x9e08, AGAIN)
    grant(int(cancel))
    pump()
    if cancel and n == 1:
        compare(c, 'off', events)
        grant()
        pump()
    compare(c, 'dir', events)
    for _ in range(n):
        for _ in range(2):
            grant()
            pump()
        compare(c, 'step', events)
    grant()
    assert c.state()[0] == 0
    assert grants == 2*n+2-int(cancel and n > 1)
    assert events['dir'] == 1 and events['step'] == n
    return grants


def check(img):
    results = {n: [late_service(img, n, cancel) for cancel in (False, True)]
               for n in (1, 2, 7, 39)}
    return dict(cycles=windows(img), openGrants=results)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Use -m parallel.b.drain_rounds 3000.zip 1436.zip with assertions')
    a, b = [check(load(path, n)) for n, path in zip((3000, 1436), sys.argv[1:])]
    assert a == b
    print(json.dumps(dict(perImage=a, conditional=True, releaseProof=False), sort_keys=True))
