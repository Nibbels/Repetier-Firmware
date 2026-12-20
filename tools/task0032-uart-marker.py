#!/usr/bin/env python3
"""Task0032 supplemental H3 diagnostic. Verify raw ATmega2560 USART words.

Usage: python3 -B task0032-uart-marker.py MERGE CANONICAL.zip NATIVE.zip

Check only these exact link shapes. Assume correct ABI, intact stack and named
objects, handlers running from vector entry without nesting, normal foreground
entry to the checked resend block, r1=0, valid reply pointer, 16..25 byte span,
one publisher and one consumer. No bound on time waiting for IRQ admission,
physical TX completion, ACK delivery, fault recovery or sustained throughput.
This never rewrites the P0 checks, historical limits or canonical evidence.
"""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from zipfile import ZipFile


def objects(elf):
    h = struct.unpack_from('<16sHHIIIIIHHHHHH', elf)
    assert h[0][:6] == b'\x7fELF\x01\x01' and h[2] == 83 and h[11] == 40
    table = [struct.unpack_from('<10I', elf, h[6] + 40*i) for i in range(h[12])]

    def data(s):
        return elf[s[4]:s[4]+s[5]]

    names = data(table[h[13]])
    code, = [s for s in table if names[s[0]:].startswith(b'.text\0')]
    bss, = [s for s in table if names[s[0]:].startswith(b'.bss\0')]
    assert code[3] == 0 and bss[3] >= 0x800200 and bss[3]+bss[5] <= 0x802200
    syms, = [s for s in table if s[1] == 2]
    strings = data(table[syms[6]])
    entries = {}
    for n, a, size, _, _, sec in struct.iter_unpack('<IIIBBH', data(syms)):
        name = strings[n:strings.index(0,n)].decode()
        entries.setdefault(name, []).append((a,size,sec))

    def obj(name, length, section):
        (a, size, sec), = entries[name]
        assert table[sec] == section and size == length
        assert section[3] <= a and a+length <= section[3]+section[5]
        return a

    ram = {k: obj(f'_ZN9UsbSerial{len(k)}{k}E', n, bss)-0x800000 for k,n in [
        ('rx_',258), ('tx_',66), ('resyncTxMarker_',1), ('lossFlags_',1),
        ('txPublished_',2), ('blockingTxFailed_',1)]}
    assert len({ram[k]+j for k in ram for j in range(entries[
        f'_ZN9UsbSerial{len(k)}{k}E'][0][1])}) == 329
    funcs = {k: obj(k, n, code) for k,n in [
        ('__vector_25',110), ('__vector_26',116),
        ('_ZN9UsbSerial12transmitFreeEv',16), ('_ZN9UsbSerial12tryWriteSpanEPKch',120),
        ('_ZN10GCodeInput14readFromSerialEv',860)]}
    return data(code), ram, funcs


def jump(address, call=False):
    assert 0 <= address < 0x40000 and not address % 2
    return [0x940c + 2*call + (address >> 17), (address >> 1) & 65535]


def base_subtract(reg, address):
    # SUBI low, SBCI high. Both operands encode -(ring base).
    def operand(d,k):
        return (d-16)*16 + (k & 15) + ((k & 240) << 4)
    return [0x5000 + operand(reg,-address), 0x4000 + operand(reg+1,-address >> 8)]


def check_words(image, pos, words):
    assert pos % 2 == 0
    assert tuple(words) == struct.unpack_from('<' + 'H'*len(words), image, pos), hex(pos)


def verify(image, ram, funcs):
    rx, tx = ram['rx_'], ram['tx_']
    gate, loss = ram['resyncTxMarker_'], ram['lossFlags_']
    pub, bad = ram['txPublished_'], ram['blockingTxFailed_']
    rh, rt, th, tt = rx+256, rx+257, tx+64, tx+65
    # r1,r0,SREG,r1=0,RAMPZ, [r18], r24,r25,r30,r31 saved and restored.
    enter = [0x921f,0x920f,0xb60f,0x920f,0x2411,0xb60b,0x920f]
    save = [0x938f,0x939f,0x93ef,0x93ff]
    pop = [0x91ff,0x91ef,0x919f,0x918f]
    exit_ = [0x900f,0xbe0b,0x900f,0xbe0f,0x900f,0x901f,0x9518]
    r = [*enter,0x932f,*save,
         0x9180,0xc0,0x9120,0xc6,0x9190,loss,       # status, byte, saved loss
         0x718c,0x2b89,0xf079,                      # (status & 0x1c) | loss. Zero goes to head
         0x1398,0x9380,loss,                        # store only when changed
         *pop,0x912f,*exit_,
         0x91e0,rh,0xe081,0x0f8e,0x9190,rt,0x1389,0xc004,  # next=head+1 and compare tail
         0x9180,loss,0x6081,0xcfe6,                 # full, OR bit 0 and go to loss store
         0xe0f0,*base_subtract(30,rx),0x8320,0x9380,rh,0xcfe1]  # byte then head
    t = [*enter,*save,
         0x9180,tt,0x9190,th,0x1389,0xc010,        # tail == head skips data branch
         0x9180,0xc1,0x7d8f,0x9380,0xc1,           # empty, disable UDRIE only
         *pop,*exit_,
         0x2fe8,0xe0f0,*base_subtract(30,tx),0x8190,0x9390,0xc6,  # UDR0 = data[tail]
         0x5f8f,0x738f,0x9380,tt,                    # tail = (tail+1)&63
         0x9190,loss,0xff97,0xcfe6,                  # bit 7 clear leaves via restore
         0x9190,gate,0x1389,0xcfe2,                  # unequal new tail leaves via restore
         0x9180,loss,0x778f,0x9380,loss,0xcfdc]     # clear only bit 7
    for v,words in ((25,r),(26,t)):
        pc = funcs[f'__vector_{v}']
        check_words(image,v*4,jump(pc))
        check_words(image,pc,words)
    # From count in r16 and reply pointer in r12:r13. prefix = count-4
    # in r15, reject zero/underflow and insufficient transmitFree.
    free = funcs['_ZN9UsbSerial12transmitFreeEv']
    span = funcs['_ZN9UsbSerial12tryWriteSpanEPKch']
    p = funcs['_ZN10GCodeInput14readFromSerialEv'] + 0x2de
    check_words(image,free,[0x9180,tt,0x9190,th,0x5081,0x1b89,0x738f,0x9508])
    check_words(image,p,[
        0xef8c,0x2ef8,0x0ef0,0xf409,0xcf4c,0x150f,0xf408,0xcf49,
        *jump(free,True),0x1780,0xf408,0xcf44,
        0xb79f,0x94f8,                             # save SREG, CLI
        0x9180,loss,0x1181,0xc02a,0x9180,bad,0x1181,0xc026,
        0x9180,rh,0x9380,rt,                       # discard old RX
        0x9180,th,0x0d8f,0x738f,0x9380,gate,        # (head + prefix) & 63
        0xe880,0x9380,loss,0xbf9f,                  # bit 7 set, restore SREG
        0x2f60,0x01c6,*jump(span,True)])
    check_words(image,p+122,[0xbf9f,0xcf12])         # both error exits restore SREG
    check_words(image,span,[
        0x01fc,0x1161,0xc002,0xe081,0x9508,0x2b89,0xf199,0x3460,0xf588,
        0x9190,th,0x9120,tt,0x5021,0x1b29,0x732f,0x1726,0xf140,  # recheck free
        0x9181,0x2fa9,0xe0b0,*base_subtract(26,tx),0x938c,        # TX slot
        0x5f9f,0x739f,0x5061,0xf7b1,                             # wrap and loop
        0x9180,th,0x2f29,0x1b28,0x732f,0x9140,pub,0x9150,pub+1,
        0x0f24,0x2f35,0x1d31,0x9330,pub+1,0x9320,pub,0x9390,th, # publish once
        0x9180,0xc1,0xfd85,0xcfd1,0x9120,tt,0x1792,0xf269,        # conditional arm
        0x6280,0x9380,0xc1,0xcfc9,0xe080,0x9508])
    return r,t


def walk(words, branches, seen):
    """Take a complete path in the verified handler, using its actual skip width."""
    choices = iter(branches)
    pc = cycles = 0
    events = []
    while True:
        assert 0 <= pc < len(words)
        seen.add(pc)
        w = words[pc]
        pc += 1
        if w == 0x9518:  # ATmega2560 RETI, 3-byte PC
            assert next(choices,None) is None
            return cycles+5, events
        if w >> 12 == 0xc:  # RJMP
            pc += ((w & 4095) ^ 2048) - 2048
            cycles += 2
        elif w == 0xf079:  # BREQ
            taken = next(choices)
            pc += taken*((w >> 3) & 127)
            cycles += 1+taken
        elif w in (0x1398,0x1389,0xff97):  # CPSE, SBRS
            skip = 0
            if next(choices):
                skip = 2 if words[pc] == 0x9380 else 1
            cycles += 1+skip
            pc += skip
        elif w & 0xfc0f == 0x9000:  # LDS or STS
            cycles += 2
            events.append(('W' if w & 0x200 else 'R', words[pc], cycles))
            pc += 1
        elif w & 0xfc0f == 0x900f:  # PUSH or POP
            cycles += 2
        elif w in (0x8320,0x8190):  # ST or LD via Z
            cycles += 2
            events.append(('W' if w==0x8320 else 'R', 'slot', cycles))
        else:
            assert w >> 12 in (0,2,4,5,6,7,11,14)
            cycles += 1


def timing(r,t,m):
    seen_rx,seen_tx = set(),set()
    # RX BREQ tests (loss | status&28)==0. CPSE tests equal previous
    # loss on the error path, or (head+1)==tail on the good path.
    rx = [walk(r,b,seen_rx) for b in [(1,0),(1,1),(0,0),(0,1)]]
    # TX CPSE tests ring empty, SBRS tests quarantine, then CPSE marker.
    tx = [walk(t,b,seen_tx) for b in [(1,),(0,0),(0,1,0),(0,1,1)]]
    for words,seen in [(r,seen_rx),(t,seen_tx)]:
        assert seen | {i+1 for i in seen if words[i]&0xfc0f==0x9000} == set(range(len(words)))
    for _,events in rx:
        assert events[:3] == [('R',0xc0,23),('R',0xc6,25),('R',m['lossFlags_'],27)]
    for _,events in tx[1:]:
        assert events[:4] == [('R',m['tx_']+65,21),('R',m['tx_']+64,23),
                              ('R','slot',32),('W',0xc6,34)]
    writes = [[(a,c) for op,a,c in events if op == 'W'] for _,events in rx+tx]
    assert writes == [[('slot',45),(m['rx_']+256,47)],[(m['lossFlags_'],46)],
                      [(m['lossFlags_'],33)],[],[(0xc1,30)],
                      [(0xc6,34),(m['tx_']+65,38)],[(0xc6,34),(m['tx_']+65,38)],
                      [(0xc6,34),(m['tx_']+65,38),(m['lossFlags_'],51)]], writes
    return tuple(c for c,_ in rx),tuple(c for c,_ in tx)


def marker_cases():
    # Prior tail advances commute with foreground preparation up to the
    # atomic head store: TX consumes only the old prefix, a second free
    # check can only improve, and an empty-ring interrupt leaves tail intact.
    # A single split count suffices for any interleaving before that store.
    shapes = rotations = splits = skipped = 0
    for count in range(16,26):  # 1..10 decimal digits
        for old in range(64-count):
            shapes += 1
            for head in range(64):
                rotations += 1
                tail = (head-old)&63
                marker = (head+count-4)&63
                new = (head+count)&63
                arrivals = [(tail+i)&63 for i in range(1,old+count+1)]
                assert len(set(arrivals)) == old+count and tail not in arrivals
                assert arrivals[-5] == marker and arrivals[-1] == new
                for consumed in range(old+1):
                    current = (tail+consumed)&63
                    assert (current-head-1)&63 >= count
                    assert (new-current)&63 == old-consumed+count
                    distance = (marker-current)&63
                    assert distance == old-consumed+count-4 and distance > old-consumed
                    splits += 1
                    skipped += old > 38  # conservative extra cases beyond free>=25
    return dict(shapes=shapes, rotations=rotations, splits=splits, extra=skipped)


def loss_cases():
    # Branch transfers of the exact words checked above. Compare a byte
    # received either side of the TX marker with a sticky-bit contract.
    def receive(state, status, full):
        error = (status & 0x1c) | state
        if error:
            return error, False
        if full:
            return state | 1, False
        return state, True

    count = 0
    for old in range(128):
        for status in range(256):
            for full in (False,True):
                before, stored = receive(old | 128, status, full)
                assert not stored and before & 128
                after, accepted = receive((old | 128) & 127, status, full)
                for bit in (4,8,16):
                    required = bool(old&bit or status&bit)
                    assert bool(before&bit) == bool(after&bit) == required
                valid = not old and not status&28
                assert before&1 == old&1
                assert after&1 == (old&1 or int(valid and full))
                assert after&128 == 0 and accepted == (valid and not full)
                count += 1
    return count


def controls(image, ram, funcs):
    rx = funcs['__vector_25']
    tx = funcs['__vector_26']
    span = funcs['_ZN9UsbSerial12tryWriteSpanEPKch']
    p = funcs['_ZN10GCodeInput14readFromSerialEv'] + 0x2de
    cases = [(25*4,0x0000), (rx+36,0x708c),       # vector, ignore FE
             (rx+102,0x0000), (tx+76,0x0000),      # byte stores
             (tx+84,0x0000), (tx+108,0xe080),      # tail update, clear all errors
             (p,0xef8d), (p+28,0x0000),             # early/late prefix, omit CLI
             (p+62,0x0000), (p+122,0x0000),         # marker store, no failure restore
             (span+46,0x0000), (span+88,0x0000)]    # payload, head publication
    for pos,value in cases:
        mutated = bytearray(image)
        assert struct.unpack_from('<H',image,pos)[0] != value
        struct.pack_into('<H',mutated,pos,value)
        try:
            verify(mutated,ram,funcs)
        except AssertionError:
            continue
        raise AssertionError(('accepted damaged word',hex(pos)))
    return len(cases)


def main(merge, canonical, native):
    print(marker_cases(),'loss pairs',loss_cases())
    digests = [sha256(Path(file).read_bytes()).hexdigest() for file in (canonical,native)]
    boards = ['RF1000','RF2000','RF2000v2','RF2000-X44']
    with ZipFile(canonical) as c, ZipFile(native) as n:
        pair = json.loads(n.read('build-comparison.json'))
        assert pair['testedMerge'] == merge and pair['arduinoSha256'] == digests[0]
        a = json.loads(c.read('a73-linked.json'))
        i = json.loads(c.read('task0032/irq-cpu.json'))
        assert a['merge'] == i['testedMerge'] == merge and not a['archiveFailures']
        for z,digest in zip((c,n),digests):
            print(merge,digest)
            s = json.loads(z.read('summary.json'))
            assert s['sha'] == merge and not s['failures'] and set(s['targets']) == set(boards)
            assert len(z.namelist()) == len(set(z.namelist()))
            for board in boards:
                assert pair['boards'][board]['allDifferencesResolved']
                elf = z.read(board+'/build/Repetier.ino.elf')
                pin = sha256(elf).hexdigest()
                assert pin == s['targets'][board]['elf_sha256']
                image,ram,funcs = objects(elf)
                rx,tx = timing(*verify(image,ram,funcs),ram)
                assert rx == (74,71,58,58) and tx == (53,66,70,76)
                if z is c:
                    row = a['boards'][board]
                    assert row['hashes']['build/Repetier.ino.elf'] == pin
                    for irq in (row['interrupts'],i['boards'][board]):
                        assert irq['25']['ownCpuBodyCycles'] == 76 >= max(rx)
                        assert irq['26']['txEventBodyCycles'] == {'emptyRing':54,'byteDelivered':80}
                        assert tx[0] <= 54 and max(tx[1:]) <= 80
                print(board,pin[:12],rx,tx,'controls',controls(image,ram,funcs))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(*sys.argv[1:])
