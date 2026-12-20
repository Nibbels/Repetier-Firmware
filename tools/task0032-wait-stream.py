"""UART busy chains with periodic T0 competitors, conditional on healthy operation.

No outside E start, no Timer1 work in the steady regime. A separate
finite case admits a fresh Timer1 CMP continuation during the chain.
Start with enabled RX, no older RX, clean T0 flags/grid or the same
bounded history, and <=5 foreground clocks until each admission when
pending. Includes the in-flight instruction and any post-RETI delay.
This is a hardware read bound, not a software-ring or release guarantee.
"""
from functools import lru_cache
import json

from pwm_sample_state import edge_cycles, operands


def service(g, root, ins, cost, target, q, v):
    """Reuse the closed IRQ graph. Exact branches, 10 clocks per entry.

    Use only pulse loops whose sole entry, trip count and exit are
    witnessed. Check against the original conservative bound first.
    """
    assert len(g) == q['states'] and not q['interruptOpenSites']
    assert not q['unresolvedOwnCpuCycles'] and v in (21, 26)
    pc = {x[0]: x for x in g}
    assert len(pc) == len(g) and not list(g.predecessors(root))
    guard = None
    if v == 21:
        p, = [a for a in pc if ins[a][1] == 'in' and operands(ins[a][2]) == ('r24','0x18')]
        assert ins[p+2][1] == 'lds' and operands(ins[p+2][2]) == ('r25','0x0071')
        assert ins[p+6][1:] == ('and','r24, r25')
        assert ins[p+8][1] == 'andi' and operands(ins[p+8][2]) in (
            ('r24','0x06'), ('r24','0x0e'))
        guard = p+10
        assert ins[guard][1] == 'breq' and 'heaterLeaseFailed' in ins[guard+4][2]
        for pred, node in zip((p,p+2,p+6,p+8), (p+2,p+6,p+8,guard)):
            assert {x[0] for x in g.predecessors(pc[node])} == {pred}
        assert {x[0] for x in g.successors(pc[guard])} == {guard+2, target(ins[guard][2])}

    delays = {}
    for loop in q['ownCpuCyclesComponents']:
        assert loop['states'] == 2 and v == 21
        dec, br = (root[0] + int(loop[k].split('+')[1],16) for k in ('first','last'))
        assert ins[dec][1:] == ('dec','r18') and br == dec+2
        assert ins[dec-2][1] == 'ldi' and operands(ins[dec-2][2]) == ('r18','0x08')
        assert ins[br][1] == 'brne' and target(ins[br][2]) == dec
        assert {x[0] for x in g.predecessors(pc[dec])} == {br, dec-2}
        assert {x[0] for x in g.predecessors(pc[br])} == {dec}
        assert {x[0] for x in g.successors(pc[br])} == {dec, br+2}
        delays[br] = 7*(cost('dec') + cost('brne'))

    @lru_cache(None)
    def visit(x, exact):
        p = x[0]
        if not g.out_degree(x):
            assert ins[p][1] == 'reti'
            return cost('reti')
        def charge(y):
            return edge_cycles(ins, cost, target, x, y) if exact else cost(ins[p][1])
        # A healthy E invocation finds no enabled pending heater expiry.
        return delays.get(p,0) + max(charge(y)+visit(y,exact) for y in g.successors(x)
            if not (p in delays and y[0] == p-2)
            and not (exact and p == guard and y[0] == p+2))

    assert visit(root,False) == q['ownCpuBodyCycles']
    return 10 + visit(root,True)


def sites(z, board, g, ins, sync):
    """Independent extra bits above the original event mask."""
    hal = z.read(board + '/build/sketch/HAL.cpp').decode()
    for marker in ('return requestedDuty[c] && (TIMSK3&leaseMask(c)) && fixedLeaseLive<c>(now);',
                   'return continuityChannel<0>(now) || continuityChannel<1>(now)',
                   '|| continuityChannel<2>(now)', 'left>heaterLeaseGuard && left<=heaterLeaseDuration',
                   'constexpr uint16_t heaterLeaseGuard = 4;', 'constexpr uint16_t heaterLeaseDuration = 12500;'):
        assert marker in hal
    returns = {p+ins[p][0] for p in sync}
    reads = sorted({x[0] for x in g if returns.intersection(x[1])
                    and ins[x[0]][1] == 'lds' and operands(ins[x[0]][2]) == ('r24','0x0071')})
    assert len(reads) == (3 if board in ('RF2000','RF2000v2') else 2)
    assert all(returns.intersection(x[1]) for x in g if x[0] in reads)
    extra = {}
    for i, p in enumerate(reads,1):
        # The short-circuit expression reaches TIMSK3 only after a
        # nonzero request. A live enabled lease ends the OR immediately.
        load = p-8 if ins[p-2][1] == 'breq' else p-10
        assert ins[load][1] == 'lds' and 'requestedDuty' in ins[load][2]
        assert ins[load][2].startswith('r24, ') and ins[load+4][1:] == ('and','r24, r24')
        branch = load+6
        if p == branch+2:
            assert ins[branch][1] == 'breq'
        else:
            assert ins[branch][1] == 'brne' and ins[branch+2][1] == 'rjmp'
        for pred,node in ((load,load+4),(load+4,branch),(branch,p)):
            assert {y[0] for x in g if x[0]==node for y in g.predecessors(x)} == {pred}
        assert ins[p+4][1:] == ('sbrs',f'r24, {i}')
        extra[p] = 16 << i

    if board == 'RF2000-X44':
        # The only build with a linked cooler frame gate. Both private
        # byte counters start at zero and advance once per service.
        for marker in ('static uint8_t pwm_count_cooler = 0;', 'constexpr uint8_t coolerPwmStep = 1;',
                       'pwm_count_cooler += coolerPwmStep;', 'if (pwm_count_cooler == 0)'):
            assert marker in hal
        # On the full period the newly updated heater bit 2 is clear
        # whenever the old cooler counter is zero. An offset by one
        # service would already invalidate that implication.
        def overlaps(offset):
            return any((n-offset)%256 == 0 and (2*(n+1))&4 for n in range(256))
        assert not overlaps(0) and overlaps(1)
        pcs = {x[0] for x in g if '::pwm_count_cooler>' in ins[x[0]][2]}
        p, = [a for a in pcs if ins[a][1] == 'lds' and ins[a+4][1:] == ('cpse','r24, r1')]
        store, = [a for a in pcs if ins[a][1] == 'sts']
        assert store-6 in pcs and ins[store-2][1] == 'subi'
        assert ins[store][2].split(';')[0].strip().endswith(', r24')
        assert ins[p][2].startswith('r24, ') and ins[store-6][2].startswith('r24, ')
        for pred,node in ((p,p+4),(store-6,store-2),(store-2,store)):
            assert {y[0] for x in g if x[0]==node for y in g.predecessors(x)} == {pred}
        assert operands(ins[store-2][2]) == ('r24','0xff')
        assert ins[p+6][1] == 'rjmp'
        assert {y[0] for x in g if x[0]==p+8 for y in g.predecessors(x)} == {p+4}
        assert all(dict(x[4]).get(1) == 0 for x in g if x[0] == p+4)
        extra[p+8] = 16
    # Optional tighter class when the panel has no brake request.
    # Retain ui_check_keys(), all edge transitions and compensation.
    brake, = {x[0] for x in g if ins[x[0]][1] == 'call'
              and 'PrintLine::hasStoppableDirectMove()' in ins[x[0]][2]}
    assert 'if (jogKeys_.braking() && PrintLine::hasStoppableDirectMove())' in z.read(
        board+'/build/sketch/Ui.cpp').decode()
    assert ins[brake-2][1] == 'breq' and ins[brake-4][1:] == ('and','r24, r24')
    assert ins[brake-8][1] == 'lds' and '<uid+' in ins[brake-8][2]
    assert {y[0] for x in g if x[0]==brake for y in g.predecessors(x)} == {brake-2}
    extra[brake] = 256
    return extra


def check(z, board, q, tables, extended, services, parts):
    wire = json.loads(z.read('task0032/linked-transport.json'))
    transport = wire['boards'][board]
    assert transport['rx'] and all(row['reads'] == 1 and row['first_read'] == [33]
                                   for row in transport['rx'])
    read, byte, fg = 33, wire['character_cycles'], 5
    rx, ovf = (10 + q[str(v)]['ownCpuBodyCycles'] for v in (25,23))
    a, tx = services[21], services[26]
    assert (byte, rx, ovf, tx) == (640,86,87,86)
    assert a == (249 if board in ('RF2000','RF2000v2') else 236)
    assert all(not q[str(v)]['interruptOpenSites'] and not q[str(v)]['unresolvedOwnCpuCycles']
               for v in (21,22,23,25,26))
    advance = json.loads(z.read('task0032/advance-service.json'))['boards'][board]
    assert advance['elapsedArrivalSourceReview']['reviewed']
    assert advance['flagToRearmOrDisarmUpperCycles'] < advance['flagToNextUnchangedEqualityCycles']
    assert max(r['readThroughClearUpperCycles'] for r in advance['linkedComparePaths']) < 64
    # Fixed 36..254 tick E period, no inherited short chunk and no
    # outside start. A disarms or spaces its next selection by >=36 ticks.
    spacing = 36*64
    phase = q['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']
    period = phase['compareSpacingCycles']
    deadline = phase['visibleFlagToNextEqualityCycles']
    assert (period,deadline) == (4096,4032)
    assert phase['compareFlagDelayCycles'] == period-deadline

    # Bootstrap the periodic cover without assuming the ADC phase.
    # B can be blocked once by a lower vector and at most one A. OVF
    # similarly permits one B. Count partial services at full price.
    pwm = max(tables[2].values())
    response_b = max(rx,tx,ovf) + 2*fg + a + pwm
    response_o = max(rx,tx) + 3*fg + a + pwm + ovf
    assert response_b < deadline and response_o + a < spacing
    assert response_b + response_o < deadline and response_o + 64 < 4*period
    # First miss induction. Even if every restart were as late as RETI,
    # a healthy <=2048-clock conversion completes before the next poll.
    # Require the first conversion ready and a recent previous successful
    # publication. First execution after setup is outside the proof.
    assert deadline-response_b > 2048
    hal = z.read(board + '/build/sketch/HAL.cpp').decode()
    for marker in ('const uint8_t control = ADCSRA;', 'temperatureAdcCount = 0;',
                   'ADCSRA |= _BV(ADIF) | _BV(ADSC);', 'serviceTemperatureAdc();'):
        assert marker in hal
    # Include the longest allowed last chain after the quiet prehistory.
    assert (32+1)*period + response_b + 4*byte < 65536*256

    # At most one TOV3 handling as in sample_limits. With synchronized
    # phases no ADC publication shares heaterFrame or keyScan. Only
    # on dual-extruder boards when compensation and publication coincide
    # with a TOV3 handling, assume every requested channel is enabled,
    # has 5..12500 ticks left at the snapshot and no pending expiry.
    assert not any(m&224 for m,n in extended if n == 0)
    def eligible(m):
        need_live = m&6 == 6 and board in ('RF2000','RF2000v2')
        return m&9 != 9 and not (m&4 and m&9) and (not need_live or (m&224).bit_count() <= 1)

    live = max(v for (m,n),v in extended.items() if n <= 1 and eligible(m))
    aligned = max(v for m,v in tables[1].items() if not (m&4 and m&9))
    assert live <= aligned
    recent = max(tables[1].values())
    assert (live,aligned) == {'RF1000': (751,751), 'RF2000-X44': (799,799),
                              'RF2000': (800,832), 'RF2000v2': (800,832)}[board]

    # One prior byte, second completes at or inside B. As in fifo(),
    # no other competitor through this chain. Include the third RX if
    # it joins. No key scan together with the X44 cooler frame.
    occupied = max(v for (m,n),v in extended.items()
                   if not m&4 and m&9 != 9 and not (m&16 and m&8))
    allowance = byte-1-occupied-read
    assert allowance >= 13 and occupied+allowance+read == byte-1
    assert occupied+allowance+read+rx+allowance < 2*byte
    assert occupied+3*(allowance+rx) < 2*byte
    assert occupied + allowance+1 + read == byte
    if board == 'RF2000-X44':
        assert max(v for m,v in tables[2].items() if not m&4) == 599 and occupied == 593

    _, prefix, _, full = parts['continuation']
    assert full[:8] == [None]*8
    assert prefix[:7] == sorted(prefix[:7])
    def chain(b, *, use_a=True, use_tx=True, cmp=False, carry_a=False):
        # The next completion joins if visible by the preceding RX RETI,
        # including ties. TX cannot start inside such a chain: either RX
        # is pending or its non-nesting handler is active. A carry cannot
        # buy an opening in a T1 selected later. There is no old T1.
        assert not carry_a or use_a
        tx_carry = use_tx and not carry_a
        competitors = b + ovf + use_a*a + tx_carry*tx
        reads = []
        for i in range(4):
            # One mandatory open instruction per nested RETI. A fresh
            # continuation cannot finish in the prefix. Price its whole
            # prefix even if it starts very late or never arrives.
            opens = i + 2 + int(use_a and not carry_a)
            assert full[opens] is None
            # Split the available returns between foreground and T1.
            # j services before T1 give j+1 foreground grants including
            # the initial one (or resumed instruction after a carry).
            # Its own linked prefix already counts every resumed T1
            # instruction. There is no return from T1 to foreground.
            own = fg*(opens+1)
            if cmp:
                own = max(own, max(fg*(j+1) + 10 + prefix[opens-j] for j in range(opens+1)))
            work = competitors + i*rx + own
            reads.append(work+read)
            # Cut at the proposed read deadline. A second A is impossible
            # up to this cut. No other vector can nest after selection
            # inside the final RX, even if an A arrives before its RETI.
            assert not use_a or reads[-1]+carry_a*a < spacing
            assert reads[-1] < (i+2)*byte, (board, b, reads)
            end = work+rx
            assert end+response_b < deadline and end+response_o+64 < 4*period
            if end < (i+1)*byte:
                return reads, end
        raise AssertionError((board,b,reads))

    # No T1. The next empty-chain arrival may use the same release
    # bounds without per-chain limits on the interrupt sources.
    # For A carry the steady case need not split it from TX explicitly:
    # even counting both, every cut precedes the second A selection.
    steady = chain(live)
    assert steady[1]+a < spacing
    no_a = chain(recent,use_a=False)
    assert max(steady[0][0],no_a[0][0]) <= 1275
    if board in ('RF2000','RF2000v2'):
        assert aligned+a+ovf+tx+4*fg+read >= 2*byte
        assert live+a+ovf+tx+4*(fg+2)+read >= 2*byte

    # One final chain may include a fresh T1 CMP continuation from
    # any point, without assuming when it enters. No unrestricted restart
    # at a gap after such a chain. An A carry precludes a TX carry.
    ordinary = max(tables[2][m] for m in (0,1,2,3,8))
    clear = max(v for m,v in tables[0].items() if not (m&4 and m&9))
    last = dict(all=chain(ordinary,cmp=True), carry=chain(ordinary,cmp=True,carry_a=True),
                noTX=chain(clear,use_tx=False,cmp=True),
                noTXcarry=chain(clear,use_tx=False,cmp=True,carry_a=True),
                noA=chain(live,use_a=False,cmp=True))
    # Extra PWM work is not silently admissible. A fresh CMP alone at
    # the maximum split plus all competitors exceeds the sufficient test
    # for the key+compensation case, even after the X44 cooler saving.
    if board != 'RF1000':
        assert last['all'][0][0] + occupied-ordinary >= 2*byte
    assert max(data[0][0] for data in last.values()) <= 1266
    assert all(m&8 for m,n in extended if m&256)
    no_panel_brake = max(v for (m,n),v in extended.items()
                         if not m&(4|256) and m&9 != 9 and not (m&16 and m&8))
    assert no_panel_brake == occupied-24
    assert no_panel_brake + 37 + read < byte
    assert no_panel_brake + 3*(37+rx) < 2*byte
    both = chain(no_panel_brake,cmp=True)
    overhang = chain(no_panel_brake,cmp=True,carry_a=True)
    assert max(both[0][0],overhang[0][0]) <= 1268
    print('UART_PANEL',board,'no ADC or panel brake',no_panel_brake,
          'occupied read',no_panel_brake+fg+read,
          'CMP',both,overhang,'releaseProof=False',flush=True)
    print('UART_CHAIN',board,'A/TX',a,tx,'B/O response',response_b,response_o,
          'occupied B/grant',occupied,allowance,'live B',live,
          'steady with/without A',steady,no_a,'fresh CMP',last,'releaseProof=False',flush=True)
