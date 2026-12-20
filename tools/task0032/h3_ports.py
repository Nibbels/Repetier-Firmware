"""Direct AVR output paths for the fitted heater pins, checked after h3_control.

Cross-check with the separate lease cut, grant, revoke, RGB and guarded
STEP proofs. This scan does not classify arbitrary stores through pointers.
The C++ object and ABI premises, valid boot and actual board still matter.
"""
from bisect import bisect_right
from collections import Counter
from struct import unpack_from
from direct_2929 import short
from ownership_2929 import branches


def verify(board, row, code, ins, labels, pred, out, img, reject):
    keys = sorted(labels)
    def owner(pc):
        return short(labels[keys[bisect_right(keys,pc)-1]])
    pins = {'PB4': (0x25, 4)}
    if board == 'RF1000':
        pins['PH5'] = 0x102, 5
    else:
        pins['PE2'] = 0x2e, 2
        if board != 'RF2000-X44':
            pins['PH6'] = 0x102, 6
    assert set(pins)==set(row['leaseGpio']['cyclesFromFirstHandlerInstruction'])
    # Include writes to PINx. On the ATmega2560 these can toggle PORTx.
    watched = {addr-d: (name,d,bit) for name,(addr,bit) in pins.items() for d in range(3)}
    ports, modes = {}, {}
    for pc in code:
        w, = unpack_from('<H',img,pc)
        bit = None
        if w & 0xfe0f == 0x9200:  # STS
            addr, = unpack_from('<H',img,pc+2)
        elif w & 0xf800 == 0xb800:  # OUT
            addr = 32+(w&15)+((w>>5)&48)
        elif w & 0xfd00 == 0x9800:  # CBI or SBI
            addr,bit = 32+((w>>3)&31),w&7
        else:
            continue
        if addr in watched and bit in (None,watched[addr][2]):
            ports[pc] = (addr,bit)
        if addr in (0xb0,0xa0,0xc2):
            modes[pc] = addr
    # In the direct writer proof, startup sites cannot recur after
    # normal PWM admission. The terminal reset path restarts from CRT.
    main = {p for p in code if owner(p)=='main'}
    entry = min(main)
    local = {p:out[p]&main for p in main}
    arm, = [int(a,16) for a,r,op in row['foregroundMask']['explicitSystemRegisterSites']
            if r=='TIMSK3' and op=='sts' and int(a,16) in main and
            img[int(a,16)-2:int(a,16)]==b'\xf8\x94']
    boot = {p for p in ports if p in main}
    assert boot and max(boot)<arm and boot<=branches(local,entry)
    assert not boot&branches(local,arm)
    def check(raw, incoming, sites, highs):
        def word(p): return unpack_from('<H',raw,p)[0]
        def linear(p, prev):
            assert incoming[p]=={prev} and prev+ins[prev][0]==p
        # PB4 OC2A, PH6 OC2B. PH5 uses OC4C only on RF1000 as a heater.
        # PE2 XCK0 requires the USART0 to remain in asynchronous mode.
        required = {0xb0}
        if 'PH5' in pins: required.add(0xa0)
        if 'PE2' in pins: required.add(0xc2)
        for reg in required:
            changes = sorted(p for p,r in modes.items() if r==reg)
            if reg==0xc2:
                p, = changes
                assert owner(p)=='UsbSerial::begin'
                assert unpack_from('<HHH',raw,p-2)==(0xe086,0x9380,0xc2)
                linear(p,p-2)
            else:
                first,second = changes
                assert first in main and second in main and second<arm
                assert not {first,second}&branches(local,arm)
                assert unpack_from('<HH',raw,first)==(0x9210,reg)
                assert unpack_from('<HH',raw,second)==(0x9380,reg)
                # Same straight-line prefix as h3_timer35. Last r24
                # definition is LDI 1, all compare output bits are clear.
                p = second
                while word(p)!=0xe081:
                    assert len(incoming[p])==1
                    prev, = incoming[p]
                    assert entry<=prev<p
                    linear(p,prev)
                    p = prev
                    if word(p)==0xe081:break
                    assert ins[p][1] in ('sts','out','sbi','cbi') or (
                        ins[p][1]=='ldi' and (word(p)>>4)&15!=8)
        seen = Counter()
        positive = []
        for pc, (addr,b) in sites.items():
            name,d,bit = watched[addr]
            who = owner(pc)
            assert d!=2
            if addr<0x100:
                assert b==bit
                w = word(pc)
                assert w & 0xfd00 == 0x9800 and w&7==bit and 32+((w>>3)&31)==addr
                action = 'set' if w&0x200 else 'clear'
            elif who=='Lighting::setRgb':
                assert name=='PH6' and d==0
                # Value set and all incoming paths checked in p0-rgb.
                assert unpack_from('<9H',raw,pc-12)==(
                    0xb74f,0x94f8,0x9130,0x102,0x7c37,0x2b23,0x9320,0x102,0xbf4f)
                for a,c in ((2,0),(4,2),(8,4),(10,8),(12,10)):
                    linear(pc-12+a,pc-12+c)
                action = 'preserve'
            else:
                assert b is None and unpack_from('<HH',raw,pc)==(0x9380,addr)
                assert unpack_from('<HH',raw,pc-6)==(0x9180,addr)
                linear(pc,pc-2)
                linear(pc-2,pc-6)
                op = word(pc-2)
                assert op&0xf0f0 in (0x6080,0x7080)
                value = (op&15)|((op>>4)&240)
                setting = op>>12==6
                changed = value if setting else 255-value
                assert changed.bit_count()==1
                action = ('set' if setting else 'clear') if changed==1<<bit else 'preserve'
            seen[name,d,who,action] += 1
            if not d and action=='set':
                positive.append(pc)
        expected = Counter()
        for pin in pins:
            expected[pin,1,'main','set'] += 1
            expected[pin,0,'__vector_22','set'] += 1
            for who in ('main','__vector_21','__vector_22','revokeHeaterLocked'):
                expected[pin,0,who,'clear'] += 1
            if pin in ('PB4','PE2'):
                expected[pin,0,'failHeaterLease','clear'] += 1
            else:
                # The shared fail-off leaf uses Z rather than STS for H.
                # p0-cut verifies that sequence against the ELF and HEX.
                for d in (0,1):
                    expected[pin,d,'main','preserve'] += 3 if pin=='PH5' else 4
                if pin=='PH6':
                    expected[pin,0,'Lighting::setRgb','preserve'] += 1
        assert seen==expected, (seen-expected,expected-seen)
        assert sorted(positive)==sorted(int(p,16) for p in highs)
    progress = row['progressGrantDiagnostic']
    assert progress['verified'] and progress['guardSatisfied']
    highs = progress['pwmHighSites']
    check(img,pred,ports,highs)
    # Work below the archive pin. Each physical instruction is changed
    # independently. Also invalidate the linkage to the progress result.
    for p in ports:
        bad = bytearray(img)
        bad[p] ^= 16 if ports[p][1] is None else 1
        reject(check,bad,pred,ports,highs)
    reject(check,img,pred,ports,highs[:-1])
    reject(check,img,pred,{**ports,0:(0x23,4)},highs)
    for reg in (0xb0,0xa0 if board=='RF1000' else 0xc2):
        bad = bytearray(img)
        p = max(p for p,r in modes.items() if r==reg)
        bad[p-2 if reg==0xc2 else p] ^= 16
        reject(check,bad,pred,ports,highs)
    print(board,len(ports),'direct heater port sites,',len(highs),'PWM highs,',
          len(ports)+4,'controls rejected, releaseProof=false')
