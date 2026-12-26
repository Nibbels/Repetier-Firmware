"""RF2000 single, both connector settings. Usage: python3 startup_phase.py firmware.zip
or point to the local full/ build. This is a conditional phase calculation,
not reset emulation. See main/tools/task0032/avr_peripherals.py, NormalTimer.
No assertion of physical reachability, IRQ latency or UART correctness.
"""
from hashlib import sha256
from pathlib import Path
import sys
import zipfile


def image(root):
    name = 'RF2000-X44/'
    if root.is_dir():
        read = lambda n: (root / name / n).read_bytes()
    else:
        z = zipfile.ZipFile(root)
        read = lambda n: z.read(name + n)
    hexfile = read('build/Repetier.ino.hex')
    text = read('recovery-text.bin')
    if not root.is_dir():
        z.close()
    assert sha256(hexfile).hexdigest() == 'da1ef8d75b2d1b3fb86fcf92a5d836dfefcccf460691ba13aa9a35b8554177e1'
    assert sha256(text).hexdigest() == '5f0c86e8da3ca8749ed03cb7104f19b907a8b4bab707878ee1a540d9ab3328d0'

    def expect(pc, encoded):
        code = bytes.fromhex(encoded)
        assert text[pc:pc+len(code)] == code, hex(pc)

    # cli, TIMSK0/clock/mode/TCNT0 zero, OCR0B=64, W1C. r1 = ABI zero.
    expect(0x61fa, 'f894 10926e00 15bc 14bc 16bc 80e4 88bd 37e0 35bb')
    expect(0x622a, '81e0 80938000 93e0')  # r24=1, r25=3
    expect(0x6252, '10927100 10929100 10929000 10929200 10929500 10929400 28bb 80939000 90939100')
    expect(0x62c2, '95bd 80936e00')  # TCCR0B=/64, TOIE0 only
    # beginHeaterLease: mask, stop, normal mode, clear counter/OCRs, W1C, /256.
    expect(0x6906, '8fb7 f894 10927100 10929100 10929000 10929200 10929500 10929400 '
                   '10929d00 10929c00 10929b00 10929a00 10929900 10929800 9fe0 98bb 94e0 90939100')
    # Straight line only. Here each two-byte word costs one cycle,
    # including two-word LDS/STS costing two. Any IRQ time is additional.
    steps = ['21e0 20938f08 8fbf', '14bc 83e0 85bd', '80916e00 8d7f 80936e00 14bc 2fb7 f894',
             '95bb', '80916e00 8460 80936e00', '2fbf']
    expect(0x6944, ' '.join(steps))
    elapsed = [len(bytes.fromhex(' '.join(steps[:i]))) // 2 for i in range(1, 7)]
    assert elapsed == [4, 7, 15, 16, 21, 22]
    expect(0x289ea, '88b5 805c 88bd')                    # OCR0B += 64
    expect(0x28a84, '8091fb04 8e5f 8093fb04')           # BSS 0x04fb += 2
    expect(0x28c44, '8091fb04 82ff 78c0')               # test updated bit 2
    expect(0x1a37, '0d 0f 0c')                          # ADC channels
    return elapsed[3]


B, LAP, WRAP = 4096, 16384, 1 << 24


def sweep(clear):
    # t=0 immediately after 0x6940. Unknown shared divider age p and
    # TCNT0 c. The cartesian product overapproximates actual boot paths.
    # Equality flags on the NEXT timer edge. TOV3 on wrap itself.
    times, offsets, hits = set(), set(), set()
    probes = {64: set(), -192: set(), -448: set()}
    for p in range(256):
        wrap = WRAP - p
        for c in range(256):
            flag = ((64 - c) % 256 + 1) * 64 - p % 64
            first = flag + LAP * (flag < clear)
            # If W1C coincides with OCF0B, include both sensitivity cases.
            for t in ((first, first + LAP) if first == clear else (first,)):
                assert clear <= t <= clear + LAP
                assert (c + (t + p % 64) // 64) % 256 == 65
                times.add(t)
                offsets.add(t + p)
                # Subsequent services assumed 1:1 with regular compare
                # flags. Nearest flag suffices because 2*1304 < B.
                n = 1 + (wrap - t + B // 2) // B
                delta = t + (n - 1) * B - wrap
                if abs(delta) <= 1304:
                    hits.add(n)
                    if n % 4 == 0 and delta in probes:
                        probes[delta].add((p, c))
    assert times == set(range(16, 16401))
    assert offsets == set(range(64, 16641, 64))
    assert hits == set(range(4093, 4098))
    for delta, cases in probes.items():
        assert cases == {(p, p // 64 + 1 - delta // 64) for p in range(256)}
    print('No extra IRQ time. OCF0B times', min(times), max(times),
          'TCNT3 at flag', min(offsets) // 256, max(offsets) // 256)
    print('B ordinal, OCR0B target, old phase within +/-1304 of fresh TOV3',
          [(n, 64*n % 256, 2*(n-1) % 256) for n in sorted(hits)])


def irq_gap(root):
    # Pinned instructions, 3-byte PC, awake core, no other enabled IRQ,
    # no reset or flash self-programming, ordinary ABI and valid RAM stores.
    # Preserve the AVR RETI rule: at least one foreground instruction
    # before the next interrupt. 5 clocks for admission and 3 for JMP.
    from functools import lru_cache
    from startup_serial import candidate_image
    img = candidate_image(root)
    slots = [pc for pc in sorted(img.code) if 0x694C <= pc <= 0x6960]
    assert [img.code[pc][1] for pc in slots] == [
        'out','ldi','out','lds','andi','sts','out','in','cli'
    ]
    limits = {}
    for vector, start, size in ((23,0x251cc,0x6e),(25,0x33fcc,0x6e),(26,0x33f58,0x74)):
        stub = img.code[4*vector]
        assert stub[0:2] == (4,'jmp') and int(stub[2][0],0) == start
        seen = set()

        @lru_cache(None)
        def walk(pc):
            assert start <= pc < start + size and pc not in seen
            seen.add(pc)
            width, op, args, comment = img.code[pc]
            nxt = pc + width
            if op == 'reti':
                return 5
            if op in ('brcc', 'breq', 'brne', 'rjmp'):
                dest = nxt + int(args[0][1:])
                assert int(comment.split()[0],16) == dest
                if op == 'rjmp':
                    return 2 + walk(dest)
                return max(1 + walk(nxt), 2 + walk(dest))
            if op in ('cpse', 'sbrs'):
                skipped = img.code[nxt][0]
                return max(1 + walk(nxt), 1 + skipped // 2 + walk(nxt + skipped))
            if op in ('push','pop','lds','sts','ld','st','adiw'):
                return 2 + walk(nxt)
            # Restore saved SREG with I clear. No nesting.
            if op == 'out':
                assert int(args[0],0) in (0x3f,0x3b) and args[1] == 'r0'
            assert op in ('adc','add','and','andi','cpi','eor','in','ldi','mov',
                          'movw','or','ori','out','sbci','subi'), (hex(pc),op)
            return 1 + walk(nxt)

        limits[vector] = walk(start)
        assert seen == {pc for pc in img.code if start <= pc < start + size}
    assert limits == {23: 77, 25: 74, 26: 76}
    delay = len(slots) * (5 + 3 + max(limits.values()))
    print('Early IRQ body cycles including RETI', limits, 'extra at most', delay)
    assert delay == 765 and delay <= 2544
    return delay


def checks(clear):
    # Counters count serviced calls, even if timing slipped. This alone
    # says nothing about the time of a flag pending before the routine.
    pairs = {(64*n % 256, 2*(n-1) % 256) for n in range(1, 129)}
    assert (64, 204) not in pairs and (192, 204) in pairs
    assert (0, 74) not in pairs
    assert all(not ((old + 2) & 4) for ocr, old in pairs if ocr == 0)

    # Allow D extra cycles before W1C. q = t+p divisible by 64.
    # B_n - fresh_wrap_h = q - k*4096; k=4096*h+1-n-4*L
    # if delay after first flag consists ONLY of L extra whole timer laps.
    # For 0<=D<=2544 the latest possible q gives k<=4 in +/-1304.
    qmax = (clear + 2544 + LAP + 255) // 64 * 64
    assert qmax == 19136 and qmax + 1304 < 5*B
    assert 64 - 1304 > -B
    assert [k for k in range(5) if (1-k) % 4 == 0] == [1]
    # At D=2545, p=255, c=24 and tie lost, k=5 is no longer excluded.
    assert (64-24+1)*64 - 63 == clear + 2545
    assert clear + 2545 + LAP + 255 - 5*B == -1280
    assert [l for l in range(32) if (254 - 8*l) % 256 == 126] == [16]
    print('For D<=2544, OCR0B=0 near fresh wrap h requires n=4096*h-4*L, old=(254-8*L)%256.')

    # First Timer3 revolution only, ideal c=p=0. Project earlier regular
    # calls onto the warm fixture offsets; no claim about the full state.
    for port, t3, n in [('X19', 27648, 10560), ('X44', 33792, 6080)]:
        m = t3 * 256 // B
        assert m * B == t3 * 256 and (m+n) % 4096 == 0
        assert m % 96 == 0 and 2*m % 256 == 128
        assert 2*(m+n-1) % 256 == 254
        assert 62 <= m % 125 < 125
        print(port, 'prior calls', m, 'old at fixture start=128, compensation long, remaining',
              125 - m % 125, 'ADC batches if every call ready', m // 32)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit('Run without -O and supply full/ or firmware.zip')
    delay = image(Path(sys.argv[1]))
    irq_gap(Path(sys.argv[1]))
    sweep(delay)
    checks(delay)
