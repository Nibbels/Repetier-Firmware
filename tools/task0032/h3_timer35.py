"""Verify the Timer3 lease clock and Timer5 progress clock in h3_control.

Uses its complete direct writer list, predecessor sets and known register
owners. Assumes normal startup, a valid stack and the AVR ABI. No proof of
arbitrary pointers, other peripherals, absolute time or physical switching.
"""
from bisect import bisect_right
from collections import Counter
import re
from struct import unpack_from
from direct_2929 import short


def verify(board, writes, ins, labels, pred, raw, symbols, reject):
    pcs = sorted(labels)
    def owner(pc):
        return short(labels[pcs[bisect_right(pcs, pc)-1]])
    watched = sorted((int(p,16),name) for p,name,_ in writes
                     if re.fullmatch(r'(TIMSK|TCCR|TCNT|TIFR|OCR)[35][A-Z]*', name))
    assert len(watched) == 57
    startup = [p for p,name in watched if owner(p)=='main']
    assert len(startup) == 42
    def matches(who, reg):
        return [p for p,name in watched if owner(p)==who and name==reg]
    def symbol(name):
        a, = re.findall(r'^([0-9a-f]{8}) 00000001 [bB] _ZN12_GLOBAL__N_1\d+'+name+
                        r'E(?:\.lto_priv\.\d+)?$', symbols, re.M)
        assert 0x800200 <= int(a,16) < 0x802200
        return int(a,16)-0x800000
    ready, started, active = map(symbol, ('heaterLeaseReady','watchdogStarted','watchdogActive'))
    assert len({ready,started,active}) == 3
    reset3, arm3 = matches('main','TIMSK3')
    reset5, arm5 = matches('main','TIMSK5')
    ack, = matches('synchronizeHeaterSamples','TIFR3')
    renew, = matches('tryThermalWatchdogFeed','OCR5AH')
    assert reset3 < reset5 < arm3 < arm5
    assert Counter(owner(p) for p,_ in watched if owner(p)!='main') == {
        'HAL::setHeaterDuty':8, 'revokeHeaterLocked':1, 'Commands::emergencyStop':1,
        'failHeaterLease':1, '__vector_21':1, 'tryThermalWatchdogFeed':2,
        'synchronizeHeaterSamples':1}

    def check(img, incoming):
        def word(pc):
            return unpack_from('<H', img, pc)[0]
        def linear(start, end):
            pc = start
            while pc < end:
                after = pc+ins[pc][0]
                if after < end:
                    assert incoming[after] == {pc}, (hex(after), incoming[after])
                pc = after
            assert pc == end
        def block(start, words):
            assert unpack_from('<%dH' % len(words), img, start) == tuple(words), hex(start)
            end = start+2*len(words)
            linear(start,end)
            return end
        # Both resets run in the straight-line pre-admission prefix. Track
        # only immediate register definitions. No unspecified load or ALU.
        values = {1:0}
        cli = labels_inv['main'] + (0 if board=='RF1000' else 18)
        assert word(cli) == 0x94f8
        linear(cli, reset5+34)
        assert reset5+34==matches('main','TCCR5B')[1]+4
        before = {}
        for pc in range(cli+2, reset5+34, 2):
            if pc not in ins:
                continue
            before[pc] = values.copy()
            w = word(pc)
            if w & 0xf000 == 0xe000:
                values[16+((w>>4)&15)] = (w & 15) | ((w>>4)&240)
            else:
                assert w & 0xfe0f==0x9200 or w & 0xf800==0xb800 or w & 0xfd00==0x9800
        # Prescaler /64 and phase-correct PWM here are temporary. Masks
        # must be zero and the later applications must replace both modes.
        for start, base, mask, flag in [(reset3,0x90,0x71,0x18),(reset5,0x120,0x73,0x1a)]:
            p = block(start, zero(base, mask))
            assert word(p) == out(flag,18)
            assert before[p].get(18)==0x2f
            assert before[p+2].get(24)==1 and before[p+6].get(25)==3
            block(p+2, [0x9380,base,0x9390,base+1])
        # Timer3. Save I, CLI, stop, zero counter and compare registers,
        # clear only the owned flags, normal /256, publish ready, restore I.
        end = block(arm3-4, [0xb78f,0x94f8] + zero(0x90,0x71) +
                    sum(([0x9210,p] for p in range(0x9d,0x97,-1)),[]) +
                    [0xe09f,out(0x18,25),0xe094,0x9390,0x91,
                     0xe021,0x9320,ready,0xbf8f])
        assert end < arm5
        # Timer5. Masked startup, counter 0, deadline 12500, clear OCF5A
        # once, normal /256, publish both watchdog state bytes.
        assert word(arm5-6)==0x94f8
        assert word(arm5-4)&0xff00==0x9800 and word(arm5-2)&0xff00==0x9a00
        last = block(arm5, zero(0x120,0x73) +
                     [0xed84,0xe390,0x9390,0x129,0x9380,0x128,
                      0xe082,out(0x1a,24),0xe084,0x9380,0x121,
                      0xe081,0x9380,started,0x9380,active])
        linear(arm5-6,last)
        assert all(p < last for p in startup)
        # Sample rollover acknowledges TOV3 only. Positive grants and
        # revocations are checked by the paired grant and revoke scripts.
        block(ack-2, [0xe081,out(0x18,24)])
        # Progress renewal reads TCNT5 L/H then OCR5A L/H. Accept the
        # unsigned window (deadline - 5 - now) < 12496 only if OCF5A=0.
        # Add 12500 without W1C. Both failures bypass the write pair.
        p = block(renew-38, [0x9140,0x124,0x9150,0x125,0x9120,0x128,0x9130,0x129,
                            0x5025,0x0931,0x1b24,0x0b35,0x3d20,0x4330])
        assert word(p)&0xfc07==0xf400 and word(p+2)==0x99d1
        assert word(p+4)&0xf000==0xc000
        target = p+2+2*((word(p)>>3)&127)
        assert p < target <= p+128 and target > renew+8
        assert p+6+2*(word(p+4)&4095)==target
        assert incoming[p]=={p-2} and incoming[p+2]=={p} and incoming[p+4]=={p+2}
        assert incoming[p+6]=={p+2}
        block(p+6, [0x524c,0x4c5f,0x9350,0x129,0x9340,0x128])
    def zero(base,mask):
        return sum(([0x9210,p] for p in [mask,base+1,base,base+2,base+5,base+4]),[])
    def out(a,r):
        return 0xb800 | ((a&0x30)<<5) | (r<<4) | (a&15)
    labels_inv = {n:p for p,n in labels.items()}
    check(raw,pred)
    bad_sites = [reset3+24, reset5+26, arm3-2,arm3+24,arm3+48,arm3+52,arm3+60,arm5-6,arm5+24,arm5+38,
                 arm5+40,arm5+54,ack-2,renew-22,renew-14,renew-10,renew-8,renew-4,renew+6]
    for pc in bad_sites:
        changed = bytearray(raw)
        changed[pc] ^= 1
        reject(check,changed,pred)
    for pc in (arm3,arm5,ack,renew,renew+4):
        reject(check,raw,{**pred,pc:pred[pc]|{0}})
    print(board,'57 Timer3/5 direct writes, clock startup, TOV3 and progress renewal,',
          len(bad_sites)+5,'controls rejected, releaseProof=false',flush=True)
