#!/usr/bin/env python3
"""H3 supplement to h3_control/h3_rare. Run with canonical.zip native.zip.

Use the reviewed Task0034 opcode replay for entry through WDRF recovery
or the normal serial wait. Check the latter's exact no-RX continuation by
reviewed blocks, not sampled timing. Assumes ATmega2560 reset masks,
BOOTRST to this loader, IVSEL=0, intact memory and no programming session.
Software restarts *inherit* EECR. No installed loader or fuse claim.
"""
from hashlib import sha256
import json
from os import environ
from pathlib import Path
from runpy import run_path
from struct import unpack_from
import subprocess
import sys
from zipfile import ZipFile

BOOT = '081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b'
CAN = '7ed778c405b22d910d14942b8dd51c26f961fa066162a5cfdee9d37c0e33de52'
NATIVE = '19c03747d13b6b9ffa6d336568f5407768f9627ab3f600b0bcb4127c1cced739'
MERGE = '67dfd05ec956c7ec7939debe17346897646fde0e'
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')


def eecr_sites(raw):
    # All aligned boot words including data and instruction extensions.
    # This is deliberately a superset for *direct* stores. The five
    # candidates belong to serial operations, not the reset paths below.
    sites = {}
    for pc in range(0x3e000, len(raw), 2):
        word, = unpack_from('<H', raw, pc)
        if (word & 0xfe0f == 0x9200 and unpack_from('<H', raw, pc+2)[0] == 0x3f or
            word & 0xfe0f == 0xba0f or word & 0xfdf8 == 0x98f8):
            sites[pc] = word  # STS, OUT, CBI/SBI
    # SBI EERE twice, OUT EECR,r1, SBI EEMPE, SBI EEPE.
    assert sites == {0x3faea: 0x9af8, 0x3fcf6: 0x9af8, 0x3fd04: 0xba1f,
                     0x3fd10: 0x9afa, 0x3fd12: 0x9af9}


def loader(raw):
    def block(start, end, words):
        assert raw[start:end] == bytes.fromhex(words), hex(start)

    # All starts. CRT: EIND=1, X starts and ends at 0x200 (empty copy),
    # then zero 0x200..0x20d. CALL pushes 3 bytes, prologue 18 more.
    block(0x3e000, 0x3e004, '0d94 89f1')
    block(0x3e312, 0x3e350, '''1124 1fbe cfef d1e2 debf cdbf 01e0 0cbf 12e0 a0e0 b2e0 eee1 fdef
        03e0 0bbf 02c0 0790 0d92 a030 b107 d9f7 12e0 a0e0 b2e0 01c0 1d92 ae30 b107 e1f7 0f94 60f3''')
    # Y=SP-317; SP restored to 0x21ff. MCUSR cleared, WDTCSR
    # unlocked then zero before SEI. WDRF selects EICALL 0x20000.
    block(0x3e6c0, 0x3e724, '''2f92 3f92 4f92 5f92 6f92 7f92 8f92 9f92 af92 bf92 cf92 df92 ef92
        ff92 0f93 1f93 df93 cf93 cdb7 deb7 cd53 d140 0fb6 f894 debf 0fbe cdbf 01e2 0ebf 0fef 0dbf
        94b7 f894 a895 14be 8091 6000 8861 8093 6000 1092 6000 7894 93ff 05c0 e091 0002 f091 0102 1995''')
    # Non-WDRF. No interrupt enables in DDRB/PORTB or UART (UCSR0B=0x18).
    # Counter and flag zero. Jump to the RXC0 test.
    block(0x3e724, 0x3e752, '''279a 2f9a 8091 c000 8260 8093 c000 80e1 8093 c400 88e1 8093 c100
        0000 ee24 ff24 8701 44e0 a42e b12c cc24 dd24 24c0''')
    # SEC / ADC *4 adds one; unsigned CP/CPC sets flag at >= 0x4e21.
    # A zero remainder toggles PORTB. Division is register-only except
    # CALL/RET in SRAM, restoring r1 via the 33-count DEC/BRNE loop.
    block(0x3e752, 0x3e79a, '''c501 0197 f1f7 0894 e11c f11c 011d 111d 21e2 e216 2ee4 f206 20e0
        0207 20e0 1207 18f0 31e0 c32e d12c c801 b701 27ec 3be1 40e0 50e0 0f94 41fe 6115 7105 8105
        9105 19f4 85b1 8058 85b9''')
    block(0x3fc82, 0x3fcc6, '''a1e2 1a2e aa1b bb1b fd01 0dc0 aa1f bb1f ee1f ff1f a217 b307 e407
        f507 20f0 a21b b30b e40b f50b 661f 771f 881f 991f 1a94 69f7 6095 7095 8095 9095 9b01 ac01
        bd01 cf01 0895''')
    # While RXC0=0, BREQ repeats until flag=1. Store/load flag+1
    # via Y+0x11e (+1 for high), subtract 1 -> NE, JMP 0x3fc20.
    block(0x3e79a, 0x3e7ce, '''8091 c000 87fd 03c0 c114 d104 a9f2 a601 4f5f 5f4f c25e de4f 5983
        4883 ce51 d140 c25e de4f 8881 9981 ce51 d140 0197 11f0 0d94 10fe''')
    # 100 * 2000 delay counts. UCSR0A clears U2X. SPMCSR=0x11
    # (RWW enable, SPMIE clear). IJMP via Z=0 ignores EIND=1; I=1.
    block(0x3fc20, 0x3fc54, '''2798 2f98 80e0 90e0 20ed 37e0 f901 3197 f1f7 0196 8436 9105 c9f7
        0000 8091 c000 8d7f 8093 c000 81e1 8093 5700 e895 ee27 ff27 0994''')

    def immediate(pc):
        return raw[pc] & 15 | (raw[pc+1] & 15) << 4
    sp = immediate(0x3e6fa) | immediate(0x3e6f6) << 8
    y = sp - 3 - 18 - (immediate(0x3e6e8) | immediate(0x3e6ea) << 8)
    dst = (y - (immediate(0x3e7ae) | immediate(0x3e7b0) << 8)) & 0xffff
    rounds = sum(immediate(0x3e762 + 4*i) << (8*i) for i in range(4))
    assert 0x200 <= y <= dst < dst+1 < sp-3 <= 0x21ff and rounds == 20001
    return rounds, dst


def application(raw):
    # Application reset vector JMP -> clear r1, clear SREG, reset SP
    # and EIND, CLI. EE_READY -> __bad_interrupt -> JMP 0, no mask reset.
    assert raw[:2] == bytes.fromhex('0c94')
    start = unpack_from('<H', raw, 2)[0] * 2
    assert raw[start:start+18] == bytes.fromhex('1124 1fbe cfef d1e2 debf cdbf 00e0 0cbf f894')
    assert raw[120:124] == bytes.fromhex('0d94 0f00')
    assert raw[0x2001e:0x20022] == bytes.fromhex('0c94 0000')
    assert raw[0x20000:0x20002] == bytes.fromhex('f894')
    assert raw[0x2001a:0x2001e] == bytes.fromhex('0c94 0000')
    # See terminal_reset_proof for preceding shutdown and CLI. WDT started
    # -> spin to HW reset. Otherwise EICALL 0 with EIND=0, masks inherited.
    assert raw.count(bytes.fromhex('8111 ffcf f0e0 e0e0 1995 ffcf')) == 1
    return start


def controls(raw, start):
    for check, site, replacement in (
        (eecr_sites, 0x3fd10, 'fb9a'),   # SBI EECR,EERIE
        (eecr_sites, 0x3fd04, '8fbb'),   # OUT EECR,r24
        (eecr_sites, 0x3e73c, '3f00'),   # STS EECR,r24
        (loader, 0x3e704, 'fb9a'),       # SBI EECR,EERIE before SEI
        (loader, 0x3e73c, '3f00'),       # UART store aliases EECR
        (loader, 0x3e7b2, '0882'),       # STD via Z
        (loader, 0x3fca8, 'fb9a'),       # hidden in division
        (loader, 0x3fc46, '81e9'),       # SPMIE
        (loader, 0x3fc52, '1994'),       # EIJMP
        (application, 0x20000, '7894'),  # SEI in recovery
        (application, 0x20020, '0100'),  # wrong bad vector destination
        (application, start+2, '0000')): # missing SREG clear
        try:
            check(raw[:site] + bytes.fromhex(replacement) + raw[site+2:])
        except AssertionError:
            continue
        raise AssertionError(('accepted mutation', hex(site)))


def main(can, native, helpers=Path(__file__).resolve().parents[1]/'task0034'):
    helpers = Path(helpers)
    link, js = helpers/'recovery-link.py', helpers/'boot-recovery-replay.cjs'
    def digest(data):
        return sha256(data).hexdigest()
    assert digest(link.read_bytes()) == '8d33f728ab5d198c64405f4d586c7b24be0469a14a22d1fa01ed69014c7798cc'
    assert digest(js.read_bytes()) == '8ac61b27e487ef41c08e0459194a167dbbe0a105c9648b41257cc91c7c8f48fc'
    decode = run_path(str(link))['decode_hex']

    class Hex(bytes):
        def read_text(self):
            return self.decode('ascii')

    merge = environ.get('MERGE', MERGE)
    with ZipFile(can) as z, ZipFile(native) as n:
        c, v = [json.loads(a.read('summary.json')) for a in (z, n)]
        for path, summary, pin in ((can,c,environ.get('DIGEST',CAN)),
                                   (native,v,environ.get('NATIVE_DIGEST',NATIVE))):
            assert digest(Path(path).read_bytes()) == pin and summary['sha'] == merge
            assert summary['failures'] == [] and set(summary['targets']) == set(BOARDS)
        fixture = n.read('replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex')
        assert v['bootloader_fixture_sha256'] == digest(fixture) == BOOT
        boot = decode(Hex(fixture))
        print(merge, 'STK500v2', BOOT)
        for board in BOARDS:
            def data(ext):
                name = 'Repetier.ino' + ext
                blob = z.read(board+'/build/'+name)
                assert digest(blob) == c['targets'][board]['image_sha256'][name]
                return blob
            proof = c['targets'][board]['recovery_verification']
            assert proof == v['targets'][board]['recovery_verification']
            assert proof['bootloader_hex_sha256'] == BOOT
            raw = data('.with_bootloader.bin')
            app = decode(Hex(data('.hex')))
            assert max(app) < min(boot) == 0x3e000 and len(raw) == max(boot)+1
            combined = decode(Hex(data('.with_bootloader.hex')))
            assert combined == app | boot and all(raw[a] == b for a,b in combined.items())
            eecr_sites(raw)
            rounds, dst = loader(raw)
            start = application(raw)
            # Native has its own trampoline order. Compare only the
            # application bytes used by these entry checks.
            other = n.read(board+'/build/Repetier.ino.hex')
            assert digest(other) == v['targets'][board]['image_sha256']['Repetier.ino.hex']
            alt = decode(Hex(other))
            assert all(app[i] == alt[i] for lo,hi in ((0,4),(120,124),(start,start+18),(0x20000,0x20022))
                       for i in range(lo,hi))
            assert application(bytes(alt[i] for i in range(max(alt)+1))) == start
            controls(raw, start)
            entry = raw[0x20000:0x2001e]
            assert entry.hex() == proof['entry_bytes']
            payload = dict(boot=boot, app=dict(enumerate(entry,0x20000)), cookie=int(proof['cookie_sram_address'],16))
            replay = json.loads(subprocess.check_output(['node', js], input=json.dumps(payload).encode()))
            results = replay['results']
            assert replay['cases'] == len(results) == proof['boot_replay']['cases'] == 36
            assert proof['boot_replay']['wdt_entry'] == next(r for r in results if r['cause']==8)
            assert sum(bool(r['cause']&8) for r in results) == 20
            for r in results:
                expect = ('0x20000','0x0') if r['cause']&8 else (None,'0x3e724')
                assert (r['entry'], r['next']) == expect and r['wdr'] == 1
            print(board, '20 WDRF + 16 normal prefixes, no-RX blocks', rounds, 'rounds, STD',
                  hex(dst), hex(dst+1), 'CRT', hex(start), '12 mutations rejected, releaseProof=false')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    main(*sys.argv[1:])
