"""X44 #2997/#1433 reset through main, from actual flash.

Run with Python 3.11+ and assertions. Arguments: 2997.zip 1433.zip.
Functional trace for the pinned STK500v2 watchdog path. No silicon model.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import solo_irq_preserve as raw

BOOT = 0x3e000
RECOVERY = 0x20000
LOADER = '081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b'
CAUSE, COOKIE = 0x17d5, 0x17d6
MARK = bytes.fromhex('52 6c 9a d3')
MCUSR, RAMPZ, EIND, SPL, SPH, SREG, WDT = 0x54, 0x5b, 0x5c, 0x5d, 0x5e, 0x5f, 0x60
MAIN, READY = 0x359cc, 0x3e724


def ihex(data, entry=False):
    address = 0
    image = {}
    lines = data.splitlines()
    assert lines[-1] == b':00000001FF'
    if entry:
        assert lines.pop(-2) == b':040000033000E000E9'
    for line in lines[:-1]:
        assert line.startswith(b':')
        row = bytes.fromhex(line[1:].decode())
        assert len(row) == row[0]+5 and sum(row) % 256 == 0
        start = int.from_bytes(row[1:3], 'big')
        if row[3] in (2, 4):
            assert not start and row[0] == 2
            address = int.from_bytes(row[4:6], 'big') << (4 if row[3] == 2 else 16)
        else:
            assert row[3] == 0
            for i, byte in enumerate(row[4:-1], start+address):
                assert i not in image
                image[i] = byte
    return image


def images(arduino, native):
    prefix = raw.BOARD + '/build/Repetier.ino.'
    with ZipFile(native) as n, ZipFile(arduino) as a:
        boot = n.read('replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex')
        assert sha256(boot).hexdigest() == LOADER
        pages = ihex(boot, True)
        assert sorted(pages) == list(range(BOOT, 0x3fd1e))
        for i, (path, z) in enumerate(((arduino, a), (native, n))):
            code = raw.image(path, raw.PINS[i])
            elf = z.read(prefix + 'elf')
            app = elf[148:248144]
            assert code == app[:247316] and len(app) == 247996
            assert code[0x1ff00:RECOVERY] == bytes(256)
            combined = app + b'\xff'*(BOOT-len(app)) + bytes(pages[k] for k in sorted(pages))
            if i == 0:
                assert a.read(prefix+'with_bootloader.bin') == combined
                assert ihex(a.read(prefix+'with_bootloader.hex')) == dict(enumerate(app)) | pages
            report = json.loads(z.read('summary.json'))['targets'][raw.BOARD]['recovery_verification']
            assert report['bootloader_hex_sha256'] == LOADER
            assert bytes.fromhex(report['entry_bytes']) == code[RECOVERY:RECOVERY+30]
            assert int(report['cookie_sram_address'], 16) == COOKIE
            yield combined, report['boot_replay']['wdt_entry']


class CPU:
    """Only decode instructions encountered here. Unknown values never decide a branch.

    The uninitialized registers pushed by the bootloader stay unknown on
    its abandoned stack. Only C/Z/I are needed from SREG on this trace.
    """
    def __init__(self, flash, cause):
        self.flash = flash
        self.r = [None]*32
        self.mem = [None]*0x2200
        self.mem[MCUSR] = cause
        self.mem[WDT] = cause & 8
        self.mem[SPL:SPH+1] = [255, 33]
        self.c = self.z = self.i = False
        self.pc = BOOT
        self.steps = 0
        self.watchdog = []
        self.stores = []
        self.low = 0x21ff

    @property
    def sp(self):
        return self.mem[SPL] + 256*self.mem[SPH]

    def stack(self, value):
        assert COOKIE+4 <= value <= 0x21ff
        self.mem[SPL:SPH+1] = value.to_bytes(2, 'little')
        self.low = min(self.low, value)

    def push(self, value):
        self.mem[self.sp] = value
        self.stack(self.sp-1)

    def pop(self):
        self.stack(self.sp+1)
        return self.read(self.sp)

    def read(self, address):
        if address == SREG:
            return self.c + 2*self.z + 128*self.i
        value = self.mem[address]
        assert value is not None, (hex(self.pc), hex(address))
        return value

    def write(self, address, value):
        assert value is not None and 0 <= value <= 255
        if address == SREG:
            self.c, self.z, self.i = (bool(value & m) for m in (1, 2, 128))
        elif address == WDT:
            # WDCE+WDE followed immediately by the zero store. WDRF
            # must be cleared before either write. No oscillator model.
            assert not self.i and not self.mem[MCUSR] & 8
            if len(self.watchdog) % 2:
                assert value == 0 and self.watchdog[-1]+1 == self.steps
            else:
                assert value == 24
            self.watchdog.append(self.steps)
        elif address == MCUSR:
            value &= self.mem[address]
        elif address >= 0x200:
            assert address < COOKIE+4
            self.stores.append((address, value))
        else:
            assert address in (SPH, SPL, RAMPZ, EIND), hex(address)
        self.mem[address] = value
        if address == SPL:
            self.stack(self.sp)

    def pair(self, d):
        return self.r[d]+256*self.r[d+1]

    def set_pair(self, d, value):
        self.r[d:d+2] = (value & 65535).to_bytes(2, 'little')

    def step(self):
        pc, r = self.pc, self.r
        x = raw.word(self.flash, pc)
        group, op, regop = x >> 12, x & 0xfe0f, x & 0xfc00
        d, src = (x >> 4) & 31, (x & 15) | ((x >> 5) & 16)
        h, k = d | 16, (x & 15) | ((x >> 4) & 240)
        nxt = pc + raw.width(x)
        self.steps += 1
        assert self.steps < 30000
        if x & 0xfe0e in (0x940c, 0x940e) or x in (0x9419, 0x9519):
            if x in (0x9419, 0x9519):
                dest = 2*(self.pair(30)+(self.read(EIND) << 16))
            else:
                dest = raw.direct(self.flash, pc)
            if x & 0xfe0e == 0x940e or x == 0x9519:
                for v in (nxt//2).to_bytes(3, 'little'):
                    self.push(v)
            nxt = dest
        elif x == 0x9508:
            nxt = 2*int.from_bytes(bytes(self.pop() for _ in range(3)), 'big')
        elif x in (0x94f8, 0x9478):
            self.i = x == 0x9478
        elif x == 0x95a8:
            assert pc in (0x3e702, 0x50b0)
        elif group == 14:
            r[h] = k
        elif group == 12:
            nxt += 2*raw.signed(x & 4095, 12)
        elif x & 0xfc07 in (0xf001, 0xf401):
            if self.z != bool(x & 1024):
                nxt += 2*raw.signed((x >> 3) & 127, 7)
        elif x & 0xfc08 == 0xfc00:
            if bool(r[d] & (1 << (x & 7))) == bool(x & 512):
                nxt += raw.width(raw.word(self.flash, nxt))
        elif regop == 0x2400:
            assert d == src
            r[d], self.z = 0, True
        elif group in (6, 7):
            r[h] = (r[h] | k) if group == 6 else (r[h] & k)
            self.z = r[h] == 0
        elif group in (3, 4, 5) or regop in (0x0400, 0x0800):
            carry = group in (0, 4)
            if group:
                d = h
            else:
                k = r[src]
            value = r[d]-k-(self.c if carry else 0)
            self.c, self.z = value < 0, (self.z or not carry) and value % 256 == 0
            if group != 3 and regop != 0x0400:
                r[d] = value & 255
        elif regop in (0x0c00, 0x1c00):
            value = r[d]+r[src]+(self.c if regop == 0x1c00 else 0)
            r[d] = value & 255
            self.c, self.z = value > 255, r[d] == 0
        elif x & 0xfe00 == 0x9600:
            d = 24+2*((x >> 4) & 3)
            k = (x & 15) | ((x >> 2) & 48)
            value = self.pair(d) + (-k if x & 256 else k)
            self.c, self.z = not 0 <= value <= 65535, value % 65536 == 0
            self.set_pair(d, value)
        elif op == 0x940a:
            r[d] = (r[d]-1) & 255
            self.z = not r[d]
        elif regop == 0x2c00:
            r[d] = r[src]
        elif x >> 8 == 1:
            self.set_pair(2*(d & 15), self.pair(2*(x & 15)))
        elif group == 11 or op in (0x9200, 0x9000):
            io = group == 11
            addr = 32 + ((x >> 5) & 48)+(x & 15) if io else raw.word(self.flash, pc+2)
            if x & (2048 if io else 512):
                self.write(addr, r[d])
            else:
                r[d] = self.read(addr)
        elif op in (0x9006, 0x9007):
            addr = 65536*self.read(RAMPZ)+self.pair(30)
            r[d] = self.flash[addr]
            if x & 1:
                self.set_pair(30, addr+1)
                self.write(RAMPZ, (addr+1) >> 16)
        elif op == 0x920f:
            self.push(r[d])
        elif op == 0x900f:
            r[d] = self.pop()
        elif op in (0x920c, 0x920d, 0x920e, 0x9209):
            p = 28 if op == 0x9209 else 26
            addr = self.pair(p) - int(op == 0x920e)
            self.write(addr, r[d])
            self.set_pair(p, addr+(x & 1))
        elif x & 0xd208 == 0x8200:
            q = (x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)
            self.write(self.pair(30)+q, r[d])
        else:
            raise AssertionError((hex(pc),hex(x)))
        self.pc = nxt


def vectors(flash):
    # The 57 entries include the reset vector. The bootloader and
    # application have different default destinations.
    for i in range(57):
        for base, dest in ((0, raw.VECTORS.get(i, 0x2001e if i else 0x5094)),
                           (BOOT, 0x3e364 if i else 0x3e312)):
            pc = base + 4*i
            assert raw.word(flash, pc) & 0xfe0e == 0x940c
            assert raw.direct(flash, pc) == dest
    assert raw.direct(flash, 0x2001e) == 0


def reset(flash, cause, wdt):
    c = CPU(flash, cause)
    visits = []
    ctor = []
    while c.pc not in (MAIN, READY):
        pc = c.pc
        if pc == RECOVERY:
            visits.append(pc)
            assert c.steps == 128 and c.sp == 0x21fc and c.low == 0x20ad
            assert c.mem[MCUSR] == c.mem[WDT] == 0 and c.mem[EIND] == 1
            assert c.i and c.stores == [(a,0) for a in range(0x200,0x20e)]
            assert c.mem[CAUSE:COOKIE+4] == [None]*5
        elif pc == 0:
            visits.append(pc)
            assert not c.i and c.mem[EIND] == 1
            assert c.steps == wdt['steps'] == 138 and c.sp == wdt['stack'] == 0x21fc
            assert c.stores[14:] == list(enumerate(MARK, COOKIE))
            c.low = 0x21ff
        elif pc == 0x50e8:
            visits.append(pc)
            assert c.stores[18] == (CAUSE,0)
            assert c.stores[19:4928] == [(a,0) for a in range(0x4a8, CAUSE)]
            assert c.stores[4928:] == list(enumerate(flash[247316:247996],0x200))
        elif pc == 0x3b2ec:
            visits.append(pc)
        if 0x3b2ec <= pc < 0x3b5ac:
            ctor.append(pc)
        if pc < BOOT and pc != RECOVERY:
            assert not c.i
        c.step()
    assert c.mem[MCUSR] == c.mem[WDT] == 0
    if not cause & 8:
        assert c.pc == READY and c.i and c.sp == 0x21ff
        assert c.steps == 126 and c.watchdog == [122,123]
        assert c.mem[CAUSE:COOKIE+4] == [None]*5 and not visits
        return None
    assert visits == [RECOVERY,0,0x50e8,0x3b2ec]
    assert c.pc == MAIN and not c.i and c.sp == 0x21fc and c.low == 0x21fa
    assert c.steps == 23475 and c.watchdog == [122,123,155,156]
    assert not c.r[1] and c.mem[EIND] == 0 and len(ctor) == 234
    addresses = [a for a,_ in c.stores[5608:]]
    assert len(set(addresses)) == len(addresses) == 185
    assert all(0x200 <= a < CAUSE for a in addresses)
    assert c.mem[CAUSE:COOKIE+4] == [0,*MARK]
    state = bytes(c.mem[0x200:COOKIE+4])
    assert sha256(state).hexdigest() == 'df069704d6a53101fec31a5debf9f5e5c19dafd74db24d56ecd9c4b3b11b90c3'
    return state


def controls(flash, report):
    for pc in (4, BOOT+4, 0x3e31e, 0x3e712, 0x3e716, RECOVERY,
               RECOVERY+2, 0x5092, 0x50c8, 0x50d4, 0x3b416):
        trial = bytearray(flash)
        trial[pc] ^= 1
        try:
            vectors(trial)
            reset(trial, 8, report)
        except AssertionError:
            continue
        raise AssertionError(('accepted change at',hex(pc)))


def run(arduino, native):
    states = []
    for name,(flash,report) in zip(('Arduino','Native'),images(arduino,native),strict=True):
        vectors(flash)
        cases = [reset(flash,cause,report) for cause in range(32)]
        assert cases.count(None) == 16 and len(set(cases)) == 2
        controls(flash,report)
        states.append(cases)
        print(name,'16 monitor entries, 16 watchdog returns to main, 11 controls')
    assert states[0] == states[1]
    print('X44 23475 instructions to main, 5594 static bytes match, releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
