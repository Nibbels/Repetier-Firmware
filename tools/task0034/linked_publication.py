"""Positive publication on the exact Task0032 links.

Complete the path calculation in progress-grant-bound.py with the
one-shot Timer5 owner, the sticky failure latch and the physical endpoints.
The long snapshot failure remains charged in the admission calculation.
"""
from struct import pack
import linked_structure
from linked_response import absolute, direct_writes, symbol, word

# First check, snapshot, grant, WDI edges, rising heater writes, full and
# successful snapshot times, successful grant and last HIGH (clocks).
PATHS = {
    'RF1000': (0xe034,0xe064,0xe154, (0xda2c,0xda30), (0xdb32,0xdb48), 479,333,661,189),
    'RF2000': (0xd27e,0xd2ae,0xd3a8, (0xcc3c,0xcc40), (0xcd46,0xcd5c,0xcd6c), 710,487,829,227),
    'RF2000v2': (0x138fc,0x1392c,0x13a26, (0x132ba,0x132be), (0x133c4,0x133da,0x133ea), 710,487,829,227),
    'RF2000-X44': (0xe448,0xe478,0xe572, (0xde46,0xde4a), (0xdf4e,0xdf5c), 557,385,719,176),
}


def paths(board, row):
    image = linked_structure.crossing(board, row)
    if not image:
        return PATHS[board]
    # The six (dual: seven) endpoints and the first call moved together.
    start, snapshot, end, wdi, high, *cycles = PATHS[board]
    offset = image.publication_start - start
    return (start + offset, snapshot + offset, end + offset,
            tuple(p + offset for p in wdi), tuple(p + offset for p in high), *cycles)


def expected(board, row=None):
    start, snapshot, end, wdi, high, full, success, grant, rise = paths(board, row)
    return dict(progressCallSite=hex(start), snapshotCallSite=hex(snapshot), grantCommitSite=hex(end),
                wdiEdgeSites=list(map(hex,wdi)), pwmHighSites=list(map(hex,high)),
                unrestrictedSnapshotCycles=full, successfulSnapshotCycles=success,
                coarseGrantCycles=grant+full-success, progressCheckToGrantCycles=grant,
                progressCheckToWdiCycles=41, pwmProgressToLastHighCycles=rise,
                guardCycles=1024, guardSatisfied=True)


def accepted(board, row):
    bound = expected(board, row)
    return (row.get('progressGrantBound') == bound
            and row.get('progressGrantDiagnostic') == dict(bound, verified=True)
            and row['renewBound']['guard_cycles'] == bound['guardCycles'])


def verify(board, row, code, symbols, ins, entries):
    diagnostic = row['progressGrantDiagnostic']
    assert diagnostic == dict(expected(board, row), verified=True)

    def obj(name, size=1):
        addr, n = symbol(symbols, r'(?:\(anonymous namespace\)::'+name+
                         r'|_ZN12_GLOBAL__N_1\d+'+name+r'E\.lto_priv\.\d+)')
        assert n == size and 0x800200 <= addr <= 0x802200-size
        return addr-0x800000

    def helper(name):
        return symbol(symbols, r'\(anonymous namespace\)::'+name+r'\(\).*')

    def check(p, *words):
        assert code[p:p+len(words)*2] == pack('<'+'H'*len(words), *words), (board, hex(p))

    def call(p, dest):
        assert ins[p][1] == 'call' and absolute(code, p, 0x940e) == dest

    def stores(addr):
        return {p for p, (w, op, _) in ins.items() if op == 'sts' and word(code, p+2) == addr}

    def single_entry(start, end):
        assert all(start <= p < dest for dest in range(start+2, end, 2) for p in entries.get(dest, ()))

    active, started = obj('watchdogActive'), obj('watchdogStarted')
    failed, ready = obj('heaterLeaseFailed'), obj('heaterLeaseReady')
    leaf, _ = helper('failHeaterLease')
    test, length = helper('checkHeaterLeases')
    live, _ = helper('watchdogProgressLive')
    ping, _ = helper('pingWatchdog')
    main, size = symbol(symbols, 'main')
    pwm, width = symbol(symbols, '__vector_22')
    terminal = row['foregroundMask']['terminalHeaterOffProof']
    assert terminal['leaf'] == leaf and absolute(code, 4*22, 0x940c) == pwm

    # Active has only the pre-start stop branches in setup, one true
    # publication under CLI, and terminal shutdown through the fixed cut.
    arm, = stores(started)
    stop = terminal['cutCall']-4
    init = stores(active) - {stop, arm+4}
    assert len(init) == 2 and main < arm < main+size and arm+4 in stores(active)
    for p in [stop, *init]:
        assert p == stop or main <= p < main+size
        check(p, 0x9210, active)
    pins = '4098 389a' if board == 'RF1000' else '1798 0f9a'
    assert code[arm-54:arm] == bytes.fromhex(
        'f894 '+pins+' 10927300 10922101 10922001 10922201 10922501 10922401 '
        '84ed 90e3 90932901 80932801 82e0 8abb 84e0 80932101 81e0')
    check(arm, 0x9380, started, 0x9380, active)
    single_entry(arm-54, arm+12)
    call(arm+8, ping)
    # No TIMSK5 enable. Only initial peripheral setup and initial arming
    # can acknowledge the sticky flag. Runtime writes renew OCR5A only.
    writes = direct_writes(row['foregroundMask'], row['interrupts'])
    feed, span = symbol(symbols, r'tryThermalWatchdogFeed\(.*')
    runtime = []
    for (p, reg, op), owners in writes.items():
        if not reg.startswith(('TIMSK5','TCCR5','TCNT5','TIFR5','OCR5','ICR5')):
            continue
        assert owners == ['fg']
        if reg == 'TIMSK5':
            check(p, 0x9210, 0x73)
        if not main <= p < arm:
            assert feed <= p < feed+span
            runtime.append((p, reg))
    assert [r for p,r in sorted(runtime)] == ['OCR5AH', 'OCR5AL']

    # Both cuts write one, as checked by linked_response.raw_cuts. There
    # is no runtime clear. Not ready or failed forces a zero return.
    latch = stores(failed)
    assert len(latch) == 2 and leaf+2 in latch
    for p in latch:
        check(p-2, 0xe081, 0x9380, failed)
    ret = test+length-2
    assert 0 < ret-test-8 < 128
    check(test, 0x9180, ready, 0x2388, 0xf001 | ((ret-test-8)//2 << 3),
          0x9190, failed, 0x1191, 0xc000 | ((ret-test-18)//2))
    check(ret-2, 0xe080, 0x9508)

    # Setter keeps its verdict in r13 across the leaf. Its inactive or
    # failed exit cuts and restores SREG. No jump past a positive test.
    start, _, grant, wdi, highs, *_ = paths(board, row)
    check(start-18, 0xb6af, 0x94f8)
    call(start-14, test)
    check(start-10, 0x2ed8, 0x9180, active, 0x2388, 0xf021)
    call(start, live)
    check(start+4, 0x1181, 0xc004)
    call(start+8, leaf)
    check(start+12, 0xbeaf)
    check(start+16, 0x20dd, 0xf3e1)
    assert all(start-18 <= p < start+20 for dest in range(start-16, start+20, 2)
               if dest not in (start+8, start+12) for p in entries.get(dest, ()))
    check(grant-14, 0x9380, obj('heaterGrantProgress'), 0x01d6, 0x92bc,
          0x9180, 0x71, 0x2b08, 0x9300, 0x71)

    # During setup positive duties are impossible until watchdogActive.
    # In the non-nesting PWM vector a dead clock goes through the latch
    # before the lease test. The zero branch clears every heater frame.
    vp, = [p for p in entries[live] if pwm <= p < pwm+width]
    check(vp-8, 0x9180, active, 0x2388, 0xf031)
    call(vp, live)
    check(vp+4, 0x1181, 0xc002)
    call(vp+8, leaf)
    call(vp+12, test)
    single_entry(vp-8, vp+18)
    check(vp+16, 0x2388)
    branch = vp+18
    # Both single-tool vectors reach the zero frame with a forward BREQ.
    if board in ('RF1000','RF2000-X44'):
        w = word(code, branch)
        assert w & 0xfe07 == 0xf001
        zero = branch+2+2*((w >> 3) & 63)
        pc = branch+2
    else:
        check(branch, 0xf409)
        w = word(code, branch+2)
        assert w & 0xf800 == 0xc000
        zero = branch+4+2*(w & 2047)
        pc = branch+4
    frame, n = symbol(symbols, '__vector_22::pwm_pos_set')
    frame -= 0x800000
    duties = obj('requestedDuty', len(highs)+2)
    assert 0x200 <= frame <= 0x2200-n and n == len(highs)+1
    for i, high in enumerate(highs):
        check(zero+i*4, 0x9210, frame+i)
        check(pc, 0x9180, duties+i, 0x7f8e, 0x9380, frame+i)
        pc += 10
        if not i or (i == len(highs)-1 and board != 'RF1000'):
            check(pc, 0x1181, 0x9a2c if not i else 0x9a72)
            assert pc+2 == high
            pc += 4
        else:
            check(pc, 0x2388, 0xf029, 0x9180, 0x102, 0x6280 if board == 'RF1000' else 0x6480,
                  0x9380, 0x102)
            assert pc+10 == high
            pc += 14
    single_entry(vp-8, pc)

    # Ping only from locked setup or COMPB. Verify the fitted WDI pin.
    assert len(entries[ping]) == 2
    caller, = entries[ping]-{arm+8}
    assert pwm <= caller < pwm+width
    call(caller, ping)
    check(ping, 0x9180, active, 0x2388, 0xf049)
    call(ping+8, live)
    bit = 0x40 if board == 'RF1000' else 0x17
    assert wdi == (ping+20, ping+24)
    check(ping+20, 0x9a00+bit, 0x9508, 0x9800+bit, 0x9508)
    single_entry(ping, ping+28)
    return {k:v for k,v in diagnostic.items() if k != 'verified'}
