#!/usr/bin/env python3
"""RF2000-X44. Match every signed E transaction to linked G1, X and M400.

Isolated instruction replay, no elapsed peripheral time. The service bound
is a separate result and never uses an observed inter-vector interval.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import struct
import sys
import tempfile
from unittest.mock import patch
from zipfile import ZipFile

BOARD = 'RF2000-X44'
OUTPUT = 'Printer::extrusionOutput'
COMP = 'Printer::extrusionCompensation'
CMD = 'Commands::executeGCode(GCode*)'
UNIT = 1 << 23
AUTO = 419431
V_MAX = 14939
GAP = 1072
GAIN = 152
CAP = V_MAX * GAIN // 65536
SC = 1 << 20
REQUEST = 7 * SC // 2 + SC // 1024
PTR = 0x1e00
SHA = '1b16d0320fe91624862b47eaf07987b5c74c0f00'
DIGEST = 'c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61'
ELF = 'f23bc4cd807bdd71ec176ef26a41aae71dc4a449c4dba89d358bc26c28a57f7b'


def f32(n):
    return struct.unpack('<f', struct.pack('<f', n))[0]


def timing(z):
    import advance_service as service

    def read(name):
        return json.loads(z.read(name + '.json'))['boards'][BOARD]

    irq = read('task0032/irq-cpu')
    linked = read('a73-linked')
    fore = linked['foregroundMask']
    dump = z.read(BOARD+'/disassembly.txt')
    assert linked['hashes']['disassembly.txt'] == hashlib.sha256(dump).hexdigest()
    paths, lower = service.linked_compare_paths(dump.decode(), linked.get('verifiedSwitchTableRanges', ()))
    e = read('task0032/advance-service')
    assert e['elfSha256'] == linked['hashes']['build/Repetier.ino.elf'] == ELF
    assert json.loads(json.dumps(paths)) == e['linkedComparePaths']
    assert lower == e['minimumOwnBodyCycles']
    baseline = service.pending_admission_upper(irq, fore)
    assert baseline == e['pendingAdmission']
    assert baseline['pendingToSelectionUpperCycles'] == 3960
    assert fore['continuousForegroundHeaterResponseCycles'] == 999
    allowance = {**fore, 'continuousForegroundHeaterResponseCycles': 1002}
    admission = service.pending_admission_upper(irq, allowance)
    arm = irq['17']['acyclicAdmissionMaskedBodyCycles']
    drain, = [r['fullyMaskedAcyclicCalleeCycles'] for r in fore['rows']
              if r['function'].startswith('ExtrusionOutput::drain(')]
    owner = service.review_elapsed_arrival_source(z, BOARD + '/build/sketch/')
    # CI extracts in directory order, ZIP members are lexicographic.
    for mapping in (owner, e['elapsedArrivalSourceReview']):
        mapping['directSourceAssignments'].sort(key=lambda row: row[0])
    assert json.loads(json.dumps(owner)) == e['elapsedArrivalSourceReview']
    assert max(r['readThroughClearUpperCycles'] for r in e['linkedComparePaths']) == 47 < 64
    kept, = [p['retainedTarget'] for p in e['linkedComparePaths'] if 'retainedTarget' in p]
    assert kept['oldDistanceTicks'] == [0, 1] and kept['readThroughEnableUpperCycles'] == 9
    assert irq['21']['ownCpuBodyCycles'] + 10 == e['ownInvocationUpperCycles'] == 262
    r = admission['pendingToSelectionUpperCycles'] + 262 + 9
    assert (arm, drain, r) == (1378, 323, 4234)
    start = 2 * 64 + r + 2 * (42 * 64 + r) + 1
    assert irq['17']['conditionalOwnCpuBudget']['elfSha256'] == ELF
    return irq, dict(block=38*64+r, first=arm+start, drain=drain+start, premises=admission['premises'],
                     foreground=allowance['continuousForegroundHeaterResponseCycles'],
                     resume=admission['charges']['twoResumedInstructions'])


def bounds(t, ratio=AUTO):
    # For either orientation, charge 10B(1+rho) per same-sign booking.
    # Whole lines: telescope the base carry only across complete lines.
    # Negative signed base counts have cost <= -10B before the carry.
    b, first = t['block'], t['first']
    cost = 10 * b * (UNIT + ratio)
    assert 0 <= ratio <= UNIT and (b, first) == (6666, 19585)
    assert (16_000_000 + V_MAX - 1) // V_MAX == GAP
    assert int(f32(f32((REQUEST / SC) / 30) * f32(20 * f32(65.536)))) == GAIN
    assert CAP == 34
    suffix = prefix = inside = 0
    for n in (30, 31, 1402):
        whole = 9 * (n-1) * GAP * UNIT
        if cost * (REQUEST+1) > whole * SC or 10 * b * ratio > whole:
            return None
        for e in range(1, 5):
            # Bookings precede the corresponding X rise. Charge only
            # guaranteed inner gaps, including zero across each join.
            slots = [j*n//e for j in range(e)]
            for a, i in enumerate(slots):
                suffix = max(suffix, cost*(e-a)-9*(n-1-i)*GAP*UNIT)
                prefix = max(prefix, cost*(a+1)-9*max(0, i-1)*GAP*UNIT)
                for k, j in enumerate(slots[a:], a):
                    inside = max(inside, cost*(k-a+1)-9*max(0, j-i-1)*GAP*UNIT)
    # Pay one base step times (1+rho) for the entire middle and one
    # ECMP remainder difference for the entire window, even at reversals.
    burst = (max(inside, suffix+prefix+cost)+10*b*(UNIT-1)) // UNIT
    u = 1 + (burst+9*first)//(10*b)
    width = u + CAP
    assert width < 16382
    return dict(burst=burst, baseResidual=[-width, u], pendingAbs=width,
                signedEpoch=burst+10*first+10*b*(CAP-1),
                drainToLastPulse=t['drain']+(width-1)*b)


def image(source, z, archive, directory):
    from foreground_fixture import prepare_image, required_layout
    from command_foreground import required_layout as commands
    import planner_foreground as planner
    tools = source / 'tools/task0032'
    tm = runpy.run_path(str(tools/'tool-motion-linked.py'))
    el = tm['module']('energy', tools/'current-direct-energy-linked.py')
    for header in ('ExtrusionCompensation.h', 'PreparedDirectProfile.h'):
        z.extract(BOARD + '/build/sketch/' + header, directory)
    elf = Path(z.extract(BOARD + '/build/Repetier.ino.elf', directory))
    assert hashlib.sha256(elf.read_bytes()).hexdigest() == ELF
    el.original_layout(elf, {**tm['LAYOUT'], **required_layout(BOARD),
                             **planner.required_layout(), **commands()})
    with patch.object(el.sl.lt, 'BOARDS', (BOARD,)):
        mod = el.load_interpreter(directory)
    img = prepare_image(mod, mod.Image(archive, BOARD))
    return mod, img


def active_window(img, irq, prices, slots, stats, t, tails):
    # A conditional finite queue. No more publications after N16, no
    # changes to the fixed motion, no correction/split or terminal paths.
    from math import isqrt
    a = 228570
    rates = [isqrt(min(3503**2, 2*a*min(i, 31-i))) for i in range(32)]
    intervals = [(32_000_000+u+v-1)//(u+v) for u, v in zip(rates, rates[1:])]
    assert [period for period, _ in slots] == intervals
    assert min(intervals) == 6112 and max(intervals) == 47338
    allowed = {'queueExecutor', 'queueEnergyPlan', 'queueRoot', 'queuePeriod',
               'correctionDeadline', 'queueRecompute', 'advanceLead', 'cmpPendingWork',
               'queueFinish', 'correctionService'}
    costs = {key: own for key, (own, _) in prices.costs.items()
             if 'queueExecutor' in key and set(key) <= allowed}
    assert all(shape in costs for _, shape in slots)
    own = max(costs.values())
    assert own == 6713
    for v, charge in [('22', 1567), ('23', 87)]:
        row = irq[v]
        assert not row['interruptOpenSites'] and not row['unresolvedOwnCpuCycles']
        assert row['ownCpuBodyCycles'] + 10 == charge
    phase = irq['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']
    assert phase['compareSpacingCycles'] == 4096
    gate = irq['17']['pendingAdvanceGate']
    assert gate['gateEntry'] == '0xe7a0' and gate['entryBeforeGateUpperCycles'] == 390
    assert ('0xe792', 61000) in tails['fixed']
    assert img.code[0xe844][1:3] == ('subi', ('r24', '0x80'))
    assert img.code[0xe846][1:3] == ('sbci', ('r25', '0xFF'))
    assert img.code[0xe902][1:3] == ('subi', ('r24', '0x60'))
    assert img.code[0xe904][1:3] == ('sbci', ('r25', '0xFF'))
    assert img.code[0x9fe0][1] == 'cli'
    assert tails['max_cycles'] <= 115
    # Timer1 has priority and cannot be re-entered. Include one old
    # COMPB/OVF each, a fresh release at t=0, then regular grids.
    foreground = 1024
    assert t['foreground'] + t['resume'] <= foreground
    temp = foreground + 1567 + 10 + 390
    assert temp < min(intervals)
    r = 0
    while True:
        work = foreground + own + (2+r//4096)*1567 + (2+r//16384)*87
        if work == r:
            break
        assert r < work < 61000
        r = work
    # No long wait or re-trigger. Each further slot is within a period
    # plus a full anchor allowance. Include the CTC reset tick.
    assert r == 15746 and r + 160 < 61000 and r + max(intervals) < 65280
    assert stats['toCliOwn'] == 31 < 160-tails['max_cycles']
    assert stats['toDrainOwn'] == 120
    last = r*len(slots) + sum(intervals[1:]) + len(slots)-1
    entry = last + stats['toDrainOwn']
    assert entry == 813746 and t['drain'] == 18530
    return dict(classes=len(costs), own=own, temporaryTop=temp, response=r,
                lastReti=last, drainEntry=entry, lastPulse=entry+t['drain'])


def replay(mod, img, irq, t, tails, mode):
    import printline_layout as pl
    import planner_foreground as snap
    from advance_chain_linked import prepare_chain, MotionPathCharge
    prices = MotionPathCharge(irq)
    held, signed = mode == 'held', mode == 'signed'
    count = 2 if held else 256
    suffix = []

    c, base, q = prepare_chain(mod, img, ((144, 0, 1, 0),)*3, 5000, 1000, 0, True, 36)
    init = snap.initialize_planner(c, mod, prefix_e_steps=0, append_e_steps=4)
    assert init['prefixEndpointXYZ'] == [1432, 1000, 1000]
    assert init['stepsPerMm'] == [f32(152.38)]*2+[1280, 280]
    assert init['extrusionIntervalTicks'] == 36 and c.symget(OUTPUT, 1, 15) == 1
    assert init['appendExtrusion']['advanceMilliseconds'] == 20
    # Three fixed X-only travel profiles, as in g1_stream_linked.trial.
    for slot in range(3):
        at = base + slot * pl.SLOT_SIZE
        distance = f32(144*init['mmPerStep'][0])
        speed = f32(distance*f32(5000/144))
        c.put(at, 7)
        c.mem[at+20:at+48] = struct.pack('<7f', speed, speed, 0, 0, 0, 1/speed, distance)
    data = bytearray()
    assert img.addr('__bss_end') < PTR
    rows = Counter()
    summary = Counter()
    stats = Counter()
    tx = snap.tx_state(c)
    end_x, previous, carry, e_units = 1432, 0., 0., 0
    weight = base_net = out = 0

    pending = img.addr(OUTPUT)
    write = c.write
    writes = []

    def trace(addr, value):
        if pending <= addr < pending+2:
            assert not c.flag(7)
            writes.append((c.cy, addr-pending))
        write(addr, value)

    c.write = trace

    def state():
        p = c.symget(OUTPUT, 2, signed=True)
        lead = c.symget(OUTPUT, 2, 2)
        assert not c.symget(OUTPUT, 1, 16)
        assert 0 <= lead <= CAP
        stats['lead'] = max(stats['lead'], lead)
        stats['pending'] = max(stats['pending'], abs(p))
        return p, p-lead

    def vector(number):
        c.timeline, c.edges, c.calls, c.timer_writes = [], [], [], []
        c.timer_live = number == 17
        c.cy, c.sreg = 7, c.sreg & 127
        c.timer0_counter_samples = []
        c.timer0_reads = c.timer0_flag_cleared_at_wrap = 0
        if number == 17:
            c.mem[0x6f], c.mem[0x36] = 2, 0
        else:
            assert c.mem[0x6e] == 7
            c.mem[0x35] &= ~2
        c.run(number*4, return_pc=c.pc)
        assert c.flag(7)
        c.timer_live = False
        summary['timer'+str(number)] += 1

    def settle():
        nonlocal out
        turns = 0
        while c.mem[0x6e] & 2:
            before, residual = state()
            vector(21)
            after, new = state()
            if c.edges:
                (axis, rise, a), (axis2, fall, b) = c.edges
                assert axis == axis2 == 'E0' and (rise, fall) == (1, 0) and b-a >= 31
                sign = 1 if c.mem[0x22] & 64 else -1
                assert before-after == residual-new == sign
                summary['forward' if sign > 0 else 'backward'] += 1
                out += sign
            else:
                assert (after, new) == (before, residual)
            turns += 1
            assert turns <= 50
        assert abs(state()[0]) <= 1

    def command(payload):
        c.mem[PTR:PTR+45] = payload
        assert len(payload) == 45
        c.setpair(24, PTR)
        c.cy, c.sreg, c.edges, c.timeline = 0, 128, [], []
        c.run(img.symbols[CMD], limit=300000)
        assert c.minsp > PTR + 45 and tx == snap.tx_state(c)

    # Inspect the linked argument before the planner consumes it.
    prepare = img.symbols['MotionPlanner::prepareCheckedMove(PrintLine&, float const*, float, '
                          'unsigned char, bool, unsigned int, float const*, MoveTarget const*)']
    requests = []
    ordinary = c.boundary

    def request(pc):
        ordinary(pc)
        if pc == prepare:
            ptr = c.pair(10)
            assert 0x200 <= ptr <= 0x21fc
            requests.append(bytes(c.mem[ptr:ptr+4]))

    def publish(i):
        nonlocal end_x, previous, carry, e_units
        sign = -1 if signed and (i-1)//8 % 2 else 1
        e_units += sign
        x, target = f32(i/5), f32(e_units/80)
        if held and i == 2:
            sign, target = -1, f32(.010)
        body = struct.pack('<HHHHfff', 0x11cd, 0, 14+i, 1, x, target, 5880)
        data.extend(body + bytes([sum(body)%255, sum((20-k)*b for k, b in enumerate(body))%255]))
        requests.clear()
        with patch.object(c, 'boundary', request):
            command(body[:6] + bytes(2) + body[6:12] + bytes(8) + body[12:] + bytes(15))
        slot = base+((c.get(q+3)-1) % pl.QUEUE_CAPACITY)*pl.SLOT_SIZE
        actual = snap.floats(c, 'Printer::extrusionPlanner', 3)
        assert actual[:2] == [target, 0.]
        demand = f32(f32(target-previous)*280)
        assert requests == [struct.pack('<f', demand)]
        amount = c.get(slot+16, 4) * sign
        assert abs(demand)*SC <= REQUEST and -.5 <= actual[2] < .5
        assert abs(demand+carry-amount-actual[2])*SC <= 1
        assert amount*sign in ((1,) if held and i == 2 else (3, 4))
        next_x = int(f32(x * f32(152.38)) + .5)
        n = abs(next_x-end_x)
        assert n in ((1402,) if i == 1 else (30, 31))
        flags = 0x96 | int(i > 1) | (8 if sign > 0 else 0)
        assert c.get(slot+2) == 0 and c.get(slot+3) == flags, (i, c.get(slot+3), hex(slot))
        assert c.get(slot+4, 4) == c.get(slot+pl.REMAINING, 4) == n
        assert c.get(slot+8, 8) == 0
        v, gain = c.get(slot+pl.V_MAX, 2), c.get(slot+pl.ADVANCE, 2)
        assert 0 < v <= V_MAX and 0 <= gain <= GAIN
        assert gain == int(f32(f32(max(demand, 0)/n) * f32(20*f32(65.536))))
        rows[n, amount, gain] += 1
        end_x, previous, carry = next_x, target, actual[2]
        return slot, n, amount, v, gain

    def slot_step(slot, n, amount, v, gain, j):
        nonlocal weight, base_net
        assert c.get(q, 2) == slot and c.get(slot+pl.REMAINING, 4) == n-j
        assert (c.get(slot+pl.V_MAX, 2), c.get(slot+pl.ADVANCE, 2)) == (v, gain)
        period = c.symget('StepExecutor::stepIntervalTicks', 4)
        assert period >= (16_000_000 + v - 1)//v >= GAP
        stats['periodMin'] = min(stats.get('periodMin', period), period)
        sign = 1 if amount > 0 else -1
        e = abs(amount)
        booked = ((j+1)*e+n-1)//n - (j*e+n-1)//n
        error = c.symget('StepExecutor::stepErrors', 4, 28, signed=True)
        assert error == ((e*j+n-1)//n)*n-e*j, (error, n, j, e)
        ratio = (j*9323 + summary['x']*17) % (AUTO+1) if signed else AUTO
        if held:
            ratio = 0
        c.symput(COMP, ratio, 4)
        expected = sign * booked
        before = state()[1]
        weight += ratio*expected
        base_net += expected
        writes.clear()
        vector(17)
        (axis, rise, a), (axis2, fall, b) = c.edges
        assert axis == axis2 == 'X' and (rise, fall) == (1, 0) and b-a >= 31
        change = state()[1]-before
        assert sorted(k for t, k in writes if t < a) == sorted([0, 1]*abs(change)), (j, writes, a, change)
        assert c.symget(COMP, 4, 4) == weight % UNIT
        assert state()[1] == base_net + weight//UNIT - out
        assert state()[1]-before == expected + weight//UNIT - (weight-ratio*expected)//UNIT
        if held and n == 31:
            assert not c.mem[0x6e] & 2 and state() == (-1,-1)
            assert c.symget(OUTPUT, 1, 13) == 1
            assert c.symget('stepperWait', 4) == 0
            pcs = [pc for _, pc, *_ in c.timeline]
            sample, commit = (0xe8fa, 0xe912) if j+1 == n else (0xe83c, 0xe854)
            assert pcs.index(0xe792) < pcs.index(0xe7a0) < pcs.index(sample) < pcs.index(commit)
            shape, _, _ = prices.classify(c.timeline, c.cy)
            suffix.append((period, shape))
        summary['x'] += 1
        summary['bookings'] += booked
        summary['pairs'] += int(abs(state()[1]-before) == 2)

    def m400(last=None):
        # Enter the real foreground wait one X step early. The first
        # service return permits the last T1. The next permits COMPA.
        old = c.boundary
        check = img.find('Commands::checkForPeriodicalActions(')
        drain = img.find('ExtrusionOutput::drain(')
        resume = img.find('Commands::waitForMotion(') + 0xac
        assert img.code[resume-4][1] == 'call' and int(img.code[resume-4][2][0], 0) == check
        assert img.code[resume][1] == 'rjmp'
        cuts, cli = [], []
        def observe(pc):
            old(pc)
            if last and len(cuts) == 1 and len(cli) == 2:
                assert not c.flag(7)
            if pc == 0x9fe0:
                cli.append(c.cy)
            if pc == drain:
                assert not c.flag(7) and not c.get(q+4)
                cuts.append((pc, c.cy, state()))
            if pc != resume:
                return
            assert c.flag(7)
            cuts.append((pc, c.cy, state()))
            # Invoke full vectors on the same live M400 stack.
            saved = bytes(c.r), c.sreg, c.sp
            stamp = c.cy
            with patch.object(c, 'boundary', old):
                if last and len(cuts) == 1:
                    assert c.get(q+4) == 1
                    slot_step(*last)
                    assert not c.get(q+4)
                else:
                    assert c.symget(OUTPUT, 1, 14)
                    settle()
            assert saved == (bytes(c.r), c.sreg, c.sp), (saved, bytes(c.r), c.sreg, c.sp)
            c.pc, c.cy = resume, stamp
        with patch.object(c, 'boundary', observe):
            command(struct.pack('<H4xH37x', 2, 400))
        assert not c.get(q+4) and state() == (0,0) and base_net + weight//UNIT == out
        assert not c.symget(OUTPUT,1,14)
        summary['m400'] += 1
        assert c.symget(COMP, 4, 4) == weight % UNIT
        assert snap.floats(c, 'Printer::extrusionPlanner', 3)[2] == carry
        if last:
            assert [pc for pc, _, _ in cuts] == [resume, drain, resume, drain]
            assert [p for _, _, p in cuts] == [(-1,-1)]*3 + [(0,0)]
            stats['toDrainOwn'] = cuts[1][1] - cuts[0][1]
            stats['toCliOwn'] = cli[1]-cuts[0][1]
        else:
            assert [pc for pc, _, _ in cuts] in ([drain], [drain, resume, drain])

    def check_position(x):
        for off in (0, 8):
            assert c.symget('Printer::xyMotion', 4, off, signed=True) == x
        assert c.symget(OUTPUT, 4, 5) == 36

    check_position(1000)
    while c.get(q+4):
        vector(17)
        if c.edges:
            (axis, rise, a), (axis2, fall, b) = c.edges
            assert axis == axis2 == 'X' and (rise, fall) == (1, 0) and b-a >= 31
            summary['prefix'] += 1
        assert state() == (0, 0) and not c.mem[0x6e] & 2 and summary['timer17'] < 500
    assert summary['prefix'] == 432
    check_position(1432)
    for first in range(1, count+1, 32):
        assert not c.get(q+4)
        lines = [publish(i) for i in range(first, min(first+32, count+1))]
        for k, (slot, n, amount, v, gain) in enumerate(lines):
            while not c.get(q, 2):
                vector(17)
                assert not c.edges and c.get(q+4) and summary['timer17'] < 12000
            for j in range(n):
                if held and k == 1 and j == n-1:
                    m400((slot, n, amount, v, gain, j))
                    break
                slot_step(slot, n, amount, v, gain, j)
                settle()
        assert c.get(q+4) == 0 and state()[0] == state()[1]
        if not held:
            m400()
        check_position(end_x)
    digest = hashlib.sha256(data).hexdigest()
    assert summary['x'] == (1433 if held else 9174)
    if not held and not signed:
        assert len(data) == 5632 and digest == '0262606d11c0fd8ca2093642265d6eacfccb26ecd7d1d676843e103e8150f613'
    assert summary['bookings'] == (5 if held else 896)
    if held:
        assert (base_net, out) == (3, 3)
    else:
        assert summary['prefix']+summary['x'] == 9606 and end_x == 7802
        assert (base_net, out) == ((0, -1) if signed else (896, 940))
    active = active_window(img, irq, prices, suffix, stats, t, tails) if held else None
    return dict(activeWindow=active, events=summary, observations=stats, base=base_net, net=out, phase=weight % UNIT,
                generatedWireSha256=digest, endX=end_x, totalX=summary['x']+summary['prefix'],
                profiles=[[*key, val] for key, val in sorted(rows.items())])


def main(source, archive):
    if not __debug__:
        raise SystemExit('assertions required')
    root = source / 'tools'
    tools = root / 'task0032'
    paths = sorted(root.rglob('*.py'))
    stamp = hashlib.sha256(b''.join(
        p.relative_to(root).as_posix().encode() + bytes(1) + hashlib.sha256(p.read_bytes()).digest()
        for p in paths)).hexdigest()
    assert stamp == '9391df282ab7226201030dec805ef81b3175ec9434c001f3b05520c3fdeeb88d'
    sys.path[:0] = [str(tools), str(root/'avr-motion-diagnostics')]
    sha = hashlib.sha256()
    with archive.open('rb') as f:
        for chunk in iter(lambda: f.read(262144), b''):
            sha.update(chunk)
    assert sha.hexdigest() == DIGEST
    with ZipFile(archive) as z, tempfile.TemporaryDirectory() as work:
        info = json.loads(z.read('summary.json'))
        assert info['sha'] == SHA and info['host_requested'] and not info['failures']
        assert info['targets'][BOARD]['elf_sha256'] == ELF
        irq, t = timing(z)
        mod, img = image(source, z, archive, Path(work))
    tails = runpy.run_path(str(tools/'current-compare-tail-linked.py'))['analyze'](img)
    limit = (9*29*GAP*UNIT*SC)//(10*t['block']*(REQUEST+1))-UNIT
    legacy = (9*29*GAP*UNIT)//(10*t['block']*4)-UNIT
    assert legacy == 413767 < AUTO < limit == 1668440
    assert bounds(t, limit) and bounds(t, limit+1) is None
    tests = {mode: replay(mod, img, irq, t, tails, mode) for mode in ('held', 'steady', 'signed')}
    print(json.dumps(dict(board=BOARD, build=2995, commit=SHA, archive=DIGEST, elf=ELF,
                          conditional=True, releaseProof=False, timing=t, maxRatioUnits=limit,
                          fixedRatioUnits=AUTO, atFixed=bounds(t), atLimit=bounds(t, limit),
                          functional=tests), indent=2))


if __name__ == '__main__':
    main(*[Path(p).resolve() for p in sys.argv[1:]])
