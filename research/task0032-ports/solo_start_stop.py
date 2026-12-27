"""Offline cross-link diagnostic for the RF2000-X44 Arduino #2992, #2994 and optional #2995 ZIPs.

    python3 solo_start_stop.py ci-2992.zip ci-2994.zip [ci-2995.zip]

Requires pyelftools. Read-only. Decode the actual transfer words, compare
constructor and data, then evaluate the terminal function on raw AVR words.
Assume r1=0, EIND=0, valid call stack and no interrupts or peripheral
interference. Stop at RET, watchdog wait or transfer to address zero. No
reset completion, caller response, hardware, ownership or release claim.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from elftools.elf.elffile import ELFFile

BOARD = 'RF2000-X44'
PINS = [
    ('12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1',
     '357988099d0d52480b8ea785bb44b8549069eb46', 0xbb08, 0xbb08, 0x28650, 0x769a, 0x21bce),
    ('3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4',
     '92c853c816a87ebafe1fb12def40e025cdf3eb31', 0x39e, 0x3b2c0, 0x890a, 0x36e52, 0x21bce),
    ('c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61',
     '1b16d0320fe91624862b47eaf07987b5c74c0f00', 0x39e, 0x3b2ec, 0xdb4e, 0x36e7e, 0x70a0),
]
UPPER = (24,56,69,95)


def word(code, pc):
    assert not pc % 2 and 0 <= pc < len(code)-1
    return code[pc] | (code[pc+1] << 8)


def transfer(code, pc, call=False):
    # 17-bit word address on the ATmega2560. Reject higher target bits.
    op = word(code, pc)
    assert op & 0xfffe == (0x940e if call else 0x940c)
    return 2 * (((op & 1) << 16) | word(code, pc+2))


def check_hex(hexfile, binary):
    result = bytearray()
    base = 0
    eof = False
    for line in hexfile.splitlines():
        assert not eof and line[:1] == b':'
        r = bytes.fromhex(line[1:].decode())
        assert not sum(r) % 256 and len(r) == r[0]+5
        addr, kind, data = int.from_bytes(r[1:3], 'big'), r[3], r[4:-1]
        if kind == 0:
            assert base + addr == len(result)
            result += data
        elif kind in (2,4):
            assert not addr and len(data) == 2
            base = int.from_bytes(data, 'big') << (4 if kind == 2 else 16)
        else:
            assert kind == 1 and not data and not addr
            eof = True
    assert eof and result == binary


def load(path, i):
    digest, rev, *_ = PINS[i]
    with path.open('rb') as src:
        actual = sha256()
        for chunk in iter(lambda: src.read(1048576), b""):
            actual.update(chunk)
        assert actual.hexdigest() == digest
    with ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        info = json.loads(z.read('summary.json'))
        assert info['sha'] == rev and info['build_profile'] == 'standard-recovery' and not info['failures']
        def get(name):
            return z.read(BOARD+'/'+name)
        binary = get('build/Repetier.ino.elf')
        assert sha256(binary).hexdigest() == info['targets'][BOARD]['elf_sha256']
        elf = ELFFile(BytesIO(binary))
        assert elf['e_machine'] == 'EM_AVR'
        text = elf.get_section_by_name('.text').data()
        data = elf.get_section_by_name('.data').data()
        check_hex(get('build/Repetier.ino.hex'), text+data)
        labels = get('symbols.txt').decode()
        # The six protocol values are already terminal. The test deliberately
        # covers all byte patterns even though only 0..10 are defined.
        job = ' '.join(get('build/sketch/PrintJob.h').decode().split())
        assert ('enum class Terminal : uint8_t { None, MotionPending, MotionDisposed, '
                'Transport, Thermal, DiagnosticStorage, HeatWait, Settings, MechanicalReady, '
                'MechanicalActive, MechanicalDone };') in job
        assert 'bool emergencyLocked() const { return terminalProtocol(terminal_); }' in job
        assert 'return t!=Terminal::None && t<=Terminal::HeatWait;' in job
        commands = ' '.join(get('build/sketch/Commands.cpp').decode().split())
        assert 'InterruptProtectedBlock lock; if(Printer::printJob.emergencyLocked())return; HAL::resetHardwareLocked();' in commands
        report = json.loads(z.read('a73-linked.json'))['boards'][BOARD]
        assert report['hashes']['build/Repetier.ino.elf'] == sha256(binary).hexdigest()
    return text, data, labels, report


def linked(code, data, labels, row, i):
    _, _, entry, ctor, heat, machine, STOP = PINS[i]
    entries = re.findall(r'^([0-9a-f]{8}) (?:([0-9a-f]{8}) )?\w (.+)$', labels, re.M)

    def symbol(part, size=None):
        pc, = [int(a,16) for a,n,s in entries
               if (s == part or s.startswith(part+' ')) and (size is None or n and int(n,16) == size)]
        return pc

    assert transfer(code,0) == symbol('__init') == symbol('__ctors_end') == 0x5094
    assert symbol('__ctors_start') == 0x5092 and 2*word(code,0x5092) == entry
    assert symbol('__trampolines_start') == 0x102 and symbol('__trampolines_end') == 0x3c6
    assert (transfer(code,entry) if 0x102 <= entry < 0x3c6 else entry) == ctor
    assert symbol('global constructors keyed to',0x2c0) == ctor
    assert symbol('__data_load_start') == len(code) and len(data) == 680
    # CRT initialises EIND=0 before reading the constructor word.
    # Pin all unchanged instructions from the reset target to _exit.
    assert code[0x5094:0x50d4] == bytes.fromhex(
        '1124 1fbe cfef d1e2 debf cdbf 00e0 0cbf f894 84b7 8093 d517 877f 84bf a895 88e1 '
        '8093 6000 1092 6000 80e0 27e1 a8ea b4e0 01c0 1d92 a53d b207 e1f7 14e0 a0e0 b2e0')
    assert code[0x50da:0x50e8] == bytes.fromhex('0bbf 02c0 0790 0d92 a83a b107 d9f7')
    assert code[0x50fe:0x5108] == bytes.fromhex('c934 d107 80e0 0807 a9f7')
    # r30, r31, r16 encode the full ELPM source across the relink.
    for j, r in enumerate((30,31,16)):
        n = len(code) >> (8*j) & 255
        assert word(code,0x50d4+2*j) == 0xe000 | (r-16)<<4 | (n&0xf0)<<4 | n&15
    assert code[0x50e8:0x50fa] == bytes.fromhex('18e2 cae4 d8e2 00e0 06c0 2197 0109 802f fe01')
    helper = transfer(code,0x50fa,True)
    assert helper == symbol('__tablejump2__',16)
    assert code[helper:helper+16] == bytes.fromhex('ee0f ff1f 881f 8bbf 0790 f691 e02d 1994')
    assert transfer(code,0x5108,True) == symbol('main')
    assert transfer(code,0x510c) == symbol('_exit')
    body = code[ctor:ctor+0x2c0]
    assert sha256(body).hexdigest() == 'bde6d3f741c23b5f82ef7f0c83ce22db1d8dd548803a58d997e925e9c5f0d27d'
    assert body.startswith(bytes.fromhex('cf93 df93')) and body.endswith(bytes.fromhex('df91 cf91 0895'))
    # On this byte-identical body STS is the only two-word instruction.
    # The single backwards branch runs the three-instruction loop six times.
    at = count = direct = 0
    while at < len(body):
        ins = word(body,at)
        if ins & 0xfe0f == 0x9200:
            assert 0x200 <= word(body,at+2) < 0x17d5
            direct += 1
            at += 2
        elif ins & 0xf000 == 0xf000:
            assert at == 0x2a4 and body[at-8:at+2] == bytes.fromhex('86e0 ed01 1992 8a95 e9f7')
            count += 5*3
        at += 2
        count += 1
    assert (at,count,direct) == (len(body),234,133)
    ranges = row['verifiedSwitchTableRanges']
    assert len(ranges) == row['verifiedSwitchTables'] == 13
    assert all(0 < lo < hi <= len(code) and not (lo|hi)&1 for lo,hi in ranges)
    assert all(a[1] <= b[0] for a,b in zip(ranges,ranges[1:]))
    assert sorted((hi-lo)//2 for lo,hi in ranges) == [7,10,11,11,11,12,12,20,20,21,21,32,81]
    assert row['crt'] == dict(constructorTable=['0x5092','0x5094'],constructorEntry=hex(entry),
                              constructor=hex(ctor),constructorInstructions=234,preMainStackBytes=5,
                              interruptsEnabledBeforeMain=False,mainReturnPcAlreadyCounted=True)

    assert symbol('Commands::emergencyStop()',50) == STOP
    assert transfer(code,STOP+18,True) == symbol('(anonymous namespace)::failHeaterLease()',28) == heat
    assert transfer(code,STOP+26,True) == symbol('(anonymous namespace)::cutMachineOutputsForReset()',66) == machine
    ui = symbol('UIDisplay::executeAction(int)',0x6a2)
    serial = symbol('(anonymous namespace)::resetFromSerial()',24)
    calls = [(ui+0x82,False),(ui+0x3e0,True),(serial+14,True)]
    assert all(transfer(code,pc,call) == STOP for pc,call in calls)
    # Scan raw aligned absolute encodings. No claim about indirect calls.
    assert not STOP % 2 and STOP < 0x40000
    pattern = (rb'[\x0d\x0f]' if STOP >= 0x20000 else rb'[\x0c\x0e]')
    pattern += re.escape(b'\x94' + ((STOP // 2) & 65535).to_bytes(2, 'little'))
    assert sorted(m.start() for m in re.finditer(pattern, code)
                  if not m.start()%2) == sorted(pc for pc,_ in calls)
    assert code[serial:serial+6] == bytes.fromhex('cf93 cfb7 f894')
    assert transfer(code,serial+6,True) == symbol('GCodeInput::transportFailed()')
    assert code[serial+10:serial+14] == bytes.fromhex('8111 02c0')
    assert code[serial+18:serial+24] == bytes.fromhex('cfbf cf91 0895')
    mask = row['foregroundMask']
    p = mask['terminalHeaterOffProof']
    assert p['requiredPrefix'] == [STOP+j for j in (2,4,8,10,12,14,18,22,26,30,34)]
    assert (p['cutCall'],p['machineCutCall']) == (STOP+18, STOP+26)
    contexts = mask['terminalHeaterOffContexts']
    assert sorted((c['function'].split(' [')[0], c['entryI']) for c in contexts) == [
        ('Commands::emergencyStop()+0x0',0),('Commands::emergencyStop()+0x0',1),
        ('UIDisplay::executeAction(int)',1)]
    assert all(c['sites'] == [hex(STOP+36),hex(STOP+42)] for c in contexts)
    assert (p['leaf'],p['machineLeaf'],p['loop'],p['restart'],p['normalReturn']) == (
        heat,machine,STOP+36,STOP+42,STOP+46)
    assert tuple(p['entryToAll'+s+'Cycles'] for s in ('Low','StepsLow','EnablesLow','OutputsSet')) == UPPER
    return body, code[heat:heat+28], code[machine:machine+66], calls, helper, symbol('main')


# Expected data-space changes, including low masks on shared ports.
MASK = {0x25:0xef,0x2e:0xdb,0x31:0xa2,0x22:0xc3,0x2b:0x7f,
        0x108:0xfe,0x102:0xc7,0xa0:0x57,0x28:0xcf}
FIXED = {0x4d6:0,0x809:1,0x4fe:0,0x7ec:0,0x7ed:0,0x71:0,0x91:0,0x6f:0,0x6e:0}


def terminal(code, state, watchdog, sreg, seed, STOP):
    """Small raw-word evaluator for this routine only. No listing-derived operands."""
    mem = dict.fromkeys(MASK.keys() | FIXED.keys(),seed)
    mem.update({0xaa2:state,0x4bd:watchdog})
    old, incoming = mem.copy(), sreg
    r = bytearray(32)
    pc, clocks, stack, changes = STOP, 0, [], []
    def put(addr,value):
        assert not sreg & 128 and addr in mem
        mem[addr] = value
        changes.append((clocks+2,addr,value))
    for _ in range(100):
        op = word(code,pc)
        nxt, elapsed = pc+2, 1
        z = r[30]+256*r[31]
        d = (op>>4)&31
        imm = (op>>4)&0xf0 | op&15
        if op == 0xb79f: r[25] = sreg
        elif op == 0x94f8: sreg &= 127
        elif op == 0xbf9f: sreg = r[25]
        elif op == 0x5081: r[24] = (r[24]-1)&255
        elif op == 0x3086: carry = r[24] < 6
        elif op == 0xf080:
            if carry: nxt,elapsed = pc+34,2
        elif op & 0xfe0f in (0x9000,0x9200):
            addr = word(code,pc+2)
            if op & 0x200: put(addr,r[d])
            else: r[d] = mem[addr]
            nxt,elapsed = pc+4,2
        elif op & 0xfffe == 0x940e:
            stack.append(pc+4)
            nxt,elapsed = transfer(code,pc,True),5
        elif op == 0x9508:
            if not stack:
                assert 1 <= state <= 6 and pc == STOP+48 and sreg == r[25] == incoming
                assert mem == old and not changes
                return 'return'
            nxt,elapsed = stack.pop(),5
        elif op & 0xf000 == 0xe000: r[d|16] = imm
        elif op & 0xff00 == 0x9800:
            addr = 0x20 + (op>>3 & 31)
            put(addr,mem[addr] & ~(1<<(op&7)))
            elapsed = 2
        elif op in (0x8210,0x8211,0x8380):
            put(z+(op&1),r[d])
            elapsed = 2
        elif op == 0x8180: r[24],elapsed = mem[z],2
        elif op & 0xf000 == 0x7000: r[d|16] &= imm
        elif op == 0x1181:
            if r[24] == r[1]:
                assert word(code,pc+2) == 0xcfff
                nxt,elapsed = pc+4,2
        elif op in (0xcfff,0x9519):
            assert not 1 <= state <= 6 and not stack and not sreg & 128
            if watchdog:
                assert pc == STOP+36 and op == 0xcfff
            else:
                assert pc == STOP+42 and op == 0x9519 and z == 0 and word(code,nxt) == 0xcfff
            assert mem == old | FIXED | {a:seed&m for a,m in MASK.items()}
            assert {a for _,a,_ in changes} == MASK.keys() | FIXED.keys()
            # BRCS falls through in one clock. The reported graph uses
            # two clocks for both successors and retains its full margin.
            expected = [(9,0x4d6),(17,0x809),(19,0x4fe),(21,0x25),(23,0x2e),
                        (27,0x7ec),(29,0x7ed),(31,0x71),(38,0x91),(45,0x6f),(47,0x6e),
                        (49,0x31),(51,0x31),(53,0x31),(55,0x22),(57,0x2b),(59,0x31),
                        (66,0x108),(68,0x22),(70,0x22),(72,0x22),(79,0x102),(86,0xa0),
                        (88,0x2e),(90,0x28),(92,0x28),(94,0x31)]
            assert [(t,a) for t,a,_ in changes] == expected
            assert tuple(changes[i][0]+1 for i in (4,14,18,26)) == UPPER
            assert changes[14][2] == seed & ~16 and changes[18][2] == seed & ~20
            return 'wait' if watchdog else 'restart'
        else:
            raise AssertionError((hex(pc),hex(op)))
        pc,clocks = nxt,clocks+elapsed
    raise AssertionError('no endpoint')


def run(paths):
    rows = []
    for i,path in enumerate(paths):
        code,data,labels,report = load(path,i)
        record = linked(code,data,labels,report,i)
        rows.append((data,*record[:3]))
        STOP = PINS[i][-1]
        counts = Counter(terminal(code,state,watchdog,sreg,seed,STOP)
                         for state in range(256) for watchdog in (0,1)
                         for sreg in (0x35,0xb5) for seed in (0x00,0x55,0xaa,0xff))
        assert counts == {'return':96,'wait':2000,'restart':2000}
        print((2992,2994,2995)[i], 'ctor',hex(PINS[i][3]),'helper',hex(record[4]),'main',hex(record[5]),
              'callers',[hex(pc) for pc,_ in record[3]], dict(counts))
        if i:
            assert rows[i] == rows[0]
            controls(code,data,labels,report,i,record[3])


def controls(code, data, labels, report, i, calls):
    _, _, entry, ctor, heat, machine, STOP = PINS[i]
    count = 0
    dynamic = (STOP+10, STOP+46, STOP+42, heat+10, machine+8, machine+60)
    for pc in (0x5092,entry+2,0x50a2,0x50d8,0x50fa,0x510a,ctor+4,calls[0][0]+2,calls[2][0]+2,
               STOP+20,STOP+28,*dynamic):
        bad = bytearray(code)
        bad[pc] ^= 1
        try:
            if pc in dynamic:
                terminal(bad,1 if pc == STOP+46 else 0,0,0xb5,255,STOP)
            else:
                linked(bad,data,labels,report,i)
        except AssertionError:
            count += 1
        else:
            raise AssertionError(('accepted mutation',hex(pc)))
    assert count == 17
    print('SOLO_START_STOP PASS controls',count,'upper',UPPER,'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit('Supply #2992, #2994 and optionally #2995 Arduino ZIPs with assertions enabled')
    run([Path(x) for x in sys.argv[1:]])
