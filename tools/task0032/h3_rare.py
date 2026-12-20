"""ATmega2560 rare interrupt masks, after h3_control's full edge closure.

Conditional on reset-state masks and vector selection, valid memory, AVR ABI
(r1 zero), no indirect MMIO aliases, and the A73 call/return I classification.
The installed bootloader, fuses and electrical reset remain outside this check.
"""
from struct import unpack_from

# Data addresses. No direct writes allowed except for EECR, WDTCSR and
# the zero stores for TIMSK2/4. MCUCR includes interrupt vector selection.
ABSENT = {0x3d: 'EIMSK', 0x4c: 'SPCR', 0x50: 'ACSR', 0x55: 'MCUCR',
          0x57: 'SPMCSR', 0x68: 'PCICR'}
EECR, WDTCSR = 0x3f, 0x60


def scan(code, img):
    # Decode the linked words independently of the textual site inventory.
    result = {k: [] for k in (EECR, WDTCSR, 0x70, 0x72)}
    for pc in sorted(code):
        w, = unpack_from('<H', img, pc)
        assert w not in (0x95e8, 0x95f8), ('unexpected SPM', hex(pc))
        if w & 0xfe0f == 0x9200:
            addr, = unpack_from('<H', img, pc+2)
            op, value = 'sts', (w >> 4) & 31
        elif w & 0xf800 == 0xb800:
            addr = 32 + ((w >> 5) & 48) + (w & 15)
            op, value = 'out', (w >> 4) & 31
        elif w & 0xff00 in (0x9800, 0x9a00):
            addr = 32 + ((w >> 3) & 31)
            op, value = ('sbi' if w & 0x200 else 'cbi'), w & 7
        else:
            continue
        assert addr not in ABSENT, (hex(pc), ABSENT.get(addr))
        if addr in result:
            result[addr].append((pc, op, value))
    return result


def verify(board, code, pred, img, reject, labels, mask):
    addr = {name: pc for pc, name in labels.items()}
    active = {17, 21, 22, 23, 25, 26, 32, 33}
    if board in ('RF2000', 'RF2000v2'):
        active.add(34)

    def vectors(raw):
        # All other vector slots jump to __bad_interrupt, a JMP 0. This
        # would restart the CRT, not clear the peripheral mask by itself.
        assert addr['__bad_interrupt'] == 0x2001e
        assert raw[0x2001e:0x20022] == bytes.fromhex('0c94 0000')
        unused = {v for v in range(1, 57) if raw[4*v:4*v+4] == bytes.fromhex('0d94 0f00')}
        assert unused == set(range(1, 57)) - active
        assert raw[0x20000:0x20002] == bytes.fromhex('f894')
        assert raw[0x2001a:0x2001e] == bytes.fromhex('0c94 0000')
        for i, imm in enumerate(('82e5', '8ce6', '8ae9', '83ed')):
            a = 0x20002 + 6*i
            assert raw[a:a+4] == bytes.fromhex(imm + '8093')
            dst, = unpack_from('<H', raw, a+4)
            assert 0x200 <= dst-i <= 0x21fc
            if i == 0:
                cookie = dst
            assert dst == cookie+i

    def sites(raw):
        registers = scan(code, raw)
        for k in (0x70, 0x72):
            assert [r[1:] for r in registers[k]] == [('sts', 1)]
        ee = registers[EECR]
        # SBI EERE, EERE, OUT zero, SBI EEMPE, EEPE. No SBI touches
        # bit 3. EERIE=0 is inductive. The first read retains a dirty bit.
        assert [r[1:] for r in ee] == [('sbi', 0), ('sbi', 0), ('out', 1), ('sbi', 2), ('sbi', 1)]
        wd = registers[WDTCSR]
        assert [r[1:] for r in wd] == [('sts', r) for r in (24, 1, 24, 25)]
        return [r[0] for r in wd], [r[0] for r in ee]

    vectors(img)
    (early, second, arm, final), (read, _, zero, unlock, write) = sites(img)

    ping, = (pc for pc, name in labels.items() if name.startswith('(anonymous namespace)::pingWatchdog()'))
    ping_key = labels[ping]+'+0x0', 0

    def protected(raw, incoming, rows):
        def straight(*positions):
            for src, dst in zip(positions, positions[1:]):
                assert incoming[dst] == {src}, ('alternate entry', hex(dst))

        # In .init3 the CRT has already zeroed r1. CLI, save MCUSR,
        # clear WDRF, then WDR / unlock 0x18 / zero, two cycles apart.
        a = addr['heaterWatchdogEarlyInit']
        assert early == a+16 and second == a+20
        assert raw[a:a+6] == bytes.fromhex('f894 84b7 8093')
        assert raw[a+8:second+4] == bytes.fromhex('877f 84bf a895 88e1 8093 6000 1092 6000')
        straight(a, a+2, a+4, a+8, a+10, a+12, a+14, early, second)

        # SREG restore between STS samples the masked return from the
        # preceding CALL. An arbitrary saved SREG would not suffice here.
        call = arm-14
        assert call in incoming[ping]
        link = dict(site='main+' + hex(call-addr['main']), function=ping_key[0], entryI=0)
        assert link in rows['main+0x0', 0]['maskedCalls']
        assert rows[ping_key]['returnI'] == [0]
        assert final == arm+6
        # LDI r24,0x18; LDI r25,0x0e; IN r0,SREG; CLI; WDR; STS;
        # OUT SREG,r0; STS. Reset-only, WDIE=0 in both writes, gap 3.
        assert raw[call+4:final+4] == bytes.fromhex('88e1 9ee0 0fb6 f894 a895 8093 6000 0fbe 9093 6000')
        straight(call, call+4, call+6, call+8, call+10, call+12, arm, arm+4, final)
        assert unlock == zero+8 and write == unlock+2
        assert raw[zero:write+4] == bytes.fromhex('1fba 20bd 0fb6 f894 fa9a f99a 0fbe')
        straight(zero, zero+2, zero+4, zero+6, unlock, write, write+2)

    rows = {(r['function'], r['entryI']):r for r in mask['rows']}
    protected(img, pred, rows)

    def change(site, word):
        return img[:site] + bytes.fromhex(word) + img[site+2:]
    reject(sites, change(read, 'fb9a'))          # SBI EECR,EERIE
    reject(sites, change(zero, '8fbb'))          # OUT EECR,r24
    reject(sites, change(read, '8dbb'))          # OUT EIMSK,r24
    reject(protected, change(arm-8, '9ee4'), pred, rows)  # load 0x4e, WDIE set
    reject(protected, change(arm+4, 'ffbe'), pred, rows)  # restore from r15
    wrong = {**rows, ping_key: dict(rows[ping_key], returnI=[1])}
    reject(protected, img, pred, wrong)
    reject(vectors, change(0x20000, '7894'))     # SEI at recovery entry
    reject(protected, img, {**pred, final: {arm+4, 0}}, rows)
    reject(protected, img, {**pred, write: {unlock, 0}}, rows)
    reject(vectors, change(4*30, '0c94'))        # reroute EE_READY
    print(board, 'EECR SBI0/SBI0/OUT0/SBI2/SBI1, WDTCSR 0x18/0x00 and 0x18/0x0e, gaps 2/3 cycles,',
          56-len(active), 'unused vectors, 10 controls rejected, releaseProof=false')
