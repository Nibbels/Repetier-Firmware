"""X44 #2997 and #1433, Y+ reads in event pages and EEPROM blocks.

Python 3.11+ with assertions. Supply both original ZIPs, in order.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_qual_offset as prior
from solo_qual_offset import frame, irq, word, straight
from solo_qual_report import pair
from solo_qual_storage import encoder, local
from solo_qual_temperature import sources
from solo_qual_ui import low_write

HISTORY = 0x170a
PAGE = 0x8744
BLOCK = 0x10fcc


def saved(code, graph, roots):
    """Prove that every returning call restores r7, r10:r11 and r16:r17.

    Like the frame pass, check each callee separately. The block length,
    computed end address and current cursor can then survive nested calls.
    """
    tables, edges, rev, calls = graph
    masks = {7: 1, 10: 2, 11: 4, 16: 8, 17: 16}
    seen, work = set(), [(root, b'', None, 31) for root in roots]
    entries = set(roots)
    while work:
        state = work.pop()
        if state in seen:
            continue
        seen.add(state)
        p, stack, y, live = state
        x = word(code, p)
        assert len(stack) < 2048 and len(seen) < 100000
        assert p != frame.fg.TAIL
        if p in calls:
            target = calls[p]
            if target not in entries:
                entries.add(target)
                work.append((target, b'', None, 31))
            if target in frame.LOOSE_Y:
                y = None
        elif x == 0x9508:
            assert not stack and live == 31, ('restore', hex(p), live)
            continue
        elif x == 0xd000:
            stack += bytes(3)
        elif x & 0xfe0f == 0x920f:
            stack += bytes([live & masks.get(x >> 4 & 31, 0)])
        elif x & 0xfe0f == 0x900f:
            assert stack
            mask = masks.get(x >> 4 & 31, 0)
            live = (live & ~mask) | (stack[-1] & mask)
            stack = stack[:-1]
            if frame.written(x) & 6:
                y = None
        elif x == 0xbfcd:
            assert y is not None and 0 <= y < 2048
            stack = stack[:y].ljust(y, b'\0')
        else:
            if p in tables:
                # The linked dispatch helper changes r0, r24, Z and RAMPZ.
                assert code[0x3c2fa:0x3c30a] == bytes.fromhex('ee0fff1f881f8bbf0790f691e02d1994')
            if pair(x, 16):
                live &= ~(24 if x >> 8 == 1 else masks[16+(x >> 4 & 1)])
            for r in (7, 10, 11):
                if low_write(x, r):
                    live &= ~masks[r]
            if x == 0xb7de and word(code, p-2) == 0xb7cd and rev[p] == {p-2}:
                y = len(stack)
            elif y is not None and frame.written(x) & 6:
                if x & 0xfe30 == 0x9620:
                    n = (x & 15) | ((x >> 2) & 48)
                    y += n if x & 0x100 else -n
                elif x & 0xf0f0 == 0x50c0:
                    hi = word(code, p+2)
                    if rev[p+2] != {p} or (hi != 0x09d1 and hi & 0xf0f0 != 0x40d0):
                        y = None
                elif ((x == 0x09d1 or x & 0xf0f0 == 0x40d0) and rev[p] == {p-2}
                      and word(code, p-2) & 0xf0f0 == 0x50c0):
                    hi = 0 if x == 0x09d1 else frame.immediate(x)
                    y += frame.signed(frame.immediate(word(code, p-2))+256*hi, 16)
                else:
                    y = None
        work.extend((n, stack, y, live) for n in edges[p])
    return len(entries)


def pages(code, graph):
    _, edges, rev, calls = graph
    assert rev[PAGE] == {0x8866, 0x184e0, 0x18f4e, 0x30b7c}
    assert all(calls[p] == PAGE for p in rev[PAGE])
    # Two direct page addresses, the history pointer plus 31, and a
    # forwarded page buffer plus 10, including one tail transfer.
    straight(code, rev, 0x184d8, '27ea37e1482f81500e94a243')
    straight(code, rev, 0x30b78, '27ea37e10e94a243')
    prior.media(code)
    straight(code, rev, 0x18ea2, 'c091ed16d091ee16')
    assert sources(code, graph, 0x18f46, 28) == {(0x18ea6, 28, False)}
    straight(code, rev, 0x18f46, '9e01215e3f4f8c890e94a243')
    assert sources(code, graph, 0x8856, 16) == {(0x87ac, 22, True)}
    assert rev[0x87ac] == {0x17cbc, 0x183de, 0x30a0e}
    for p in rev[0x87ac]:
        end = '0c94d643' if p == 0x30a0e else '0e94d643'
        straight(code, rev, p-8, '63e277e180911e17'+end)
    straight(code, rev, 0x8856, '9801265f3f4f4f2d592d682d7b858b2f0e94a243')
    # r16:r17 starts at the argument and is then advanced by 26.
    straight(code, rev, PAGE, 'cf92df92ef92ff920f931f93cf93df936a017b018901482f6fef7fefcb01'
                              '0e944a4340e00e944a4346ed0e944a4343e00e944a43a70196010e947c43e801065e1f4f')
    straight(code, rev, 0x8786, '49910e944a43c017d107d1f7')
    assert rev[0x8786] == {0x8784, 0x8790} and edges[0x8790] == {0x8786, 0x8792}
    for start in (0x17a7, HISTORY+31, 0x1723+10):
        y, end = start, start + 26
        for n in range(26):
            assert HISTORY <= y < HISTORY+200 and y != end
            y += 1
        assert y == end
    return {0x8786}


def blocks(code, graph):
    _, edges, rev, calls = graph
    budgets = {0x13210: 99, 0x13a30: 80, 0x16ee2: 71, 0x1ac42: 29, 0x38bb2: 82}
    assert rev[BLOCK] == budgets.keys()
    for p, budget in budgets.items():
        assert calls[p] == BLOCK
        (k, r, entry), = sources(code, graph, p, 20)
        assert not entry and local(code, graph, k, r, 26) == 1
        assert prior.caller_window(code, graph, k, 1, 26) == (1, budget, 26)
    # validPayload returns zero on every mismatch, including block 22.
    # A match is necessary, even for the block 11 special case.
    head = 0x106d8
    raw = ('0f931f93cf93df93863111f480e011c0d42f8b01c82f0e94472b8d13f7cf'
           'cb3069f4f8019081992349f0985281e09f3668f7df91cf911f910f91089581e0f9cf')
    assert code[head:0x10718] == bytes.fromhex(raw)
    assert all(rev[p] and all(head <= a < 0x10718 for a in rev[p])
               for p in range(head+2, 0x10718, 2) if p in edges)
    assert calls[0x106ee] == 0x568e
    assert edges[0x106f2] == {0x106f4, 0x106f6} and edges[0x106f4] == {0x106e4}
    assert code[0x568e:0x56a2] == bytes.fromhex('863130f4e82ff0e0ed50fe4d8491089580e00895')
    lengths = code[0x21f3:0x21f3+22]
    assert len(lengths) == 22 and max(lengths) == 26 and lengths[11] == 1
    # Save the pointer in Y. The first loop advances r16:r17 via Z+
    # until equal to r10:r11. Early returns cannot enter the Y+ loop.
    straight(code, rev, BLOCK, '6f927f928f929f92af92bf92cf92df92ef92ff920f931f93cf93df93'
                               '4c01662e8a01722e422fb801862d0e946c838823e1f0862d0e94992b'
                               '7c01e8015801a70cb11c801b910b9c012e5f3f4f6901')
    straight(code, rev, 0x1101a, '0a151b05d9f0f80141918f01b6016e0f7f1fc4010e9452858111f2cf')
    straight(code, rev, 0x11056, '472db7016e5f7f4fc4010e945285882339f3472d662dc4010e945d84')
    straight(code, rev, 0x11072, 'c017d10721f069910e941a2bf9cf')
    assert rev[0x1101a] == {0x11018, 0x11034} and rev[0x11056] == {0x1101e}
    assert rev[0x11072] == {0x1106e, 0x1107e}
    assert edges[0x1101e] == {0x11020, 0x11056} and edges[0x11076] == {0x11078, 0x11080}
    for block in range(256):
        length = lengths[block] if block < 22 else 0
        # The zero-length case skips both pre-tested loops.
        src = y = 1
        stop = src+length
        while src != stop:
            assert 1 <= src <= min(budgets.values())
            src += 1
        while y != src:
            assert 1 <= y <= 26
            y += 1
        assert y == 1+length
    return {0x11078}


def verify(code, graph):
    sites = pages(code, graph) | blocks(code, graph)
    _, _, _, calls = graph
    helpers = {calls[p] for p in calls if PAGE <= p <= 0x8790 or BLOCK <= p <= 0x1107e}
    helpers.update(calls[p] for p in prior.region(graph, 0x87ac, 0x8856) if p in calls)
    assert helpers == {0x6a9a, 0x8694, 0x86f8, 0x106d8, 0x5732, 0x10aa4, 0x108ba, 0x5634}
    assert saved(code, graph, helpers) == 160
    return sites


def controls(code, graph):
    # Same instruction widths and branch targets. The length-table edit
    # changes data only. Test the stack model independently of the hashes.
    cases = (
        (0x184d8, 0xeb29, pages),    # direct pointer
        (0x17cb4, 0xe264, pages),    # forwarded page
        (0x8858, 0x5f25, pages),     # forwarded offset
        (0x18f48, 0x5e20, pages),    # offset from media
        (0x8782, 0x5e05, pages),     # 27 instead of 26
        (0x8786, 0x914a, pages),     # -Y
        (0x13204, 0x594a, blocks),   # payload outside caller locals
        (0x21f6, 0x1b08, blocks),    # block 4 grows to 27
        (0x106f2, 0x138c, blocks),   # compare against wrong length
        (0x1100a, 0x0ca6, blocks),   # wrong end address
        (0x11022, 0x9142, blocks),   # -Z instead of Z+
        (0x11074, 0x07d0, blocks),   # wrong upper-byte comparison
        (0x11078, 0x916a, blocks),   # -Y
        (0x8738, 0x911f, verify),    # restore r17 instead of r16
        (0x5644, 0x2703, verify))    # clobber r16 in the inner helper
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
        graph, interrupts = prior.prior.check(code)
        prior.objects(path)
        prior.absolute(code, graph, interrupts)
        encoder(code, graph)
        sites = verify(code, graph)
        assert sites == {0x8786, 0x11078}
        assert all(word(code, p) & 0xfe0f == 0x9009 for p in sites)
        results.append(sites)
        print('POSTLOG', path.name, 'read', len(sites), 'helpers', 160,
              'controls', controls(code, graph), flush=True)
    assert results[0] == results[1]
    print('POSTLOG_BOTH', sorted(map(hex, results[0])), 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
