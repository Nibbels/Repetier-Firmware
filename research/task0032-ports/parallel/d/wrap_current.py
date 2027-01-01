"""Recompute X44 Timer0 bounds from source checkout, Arduino #3002 and Native #1438."""
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

import solo_clock_words as words
from solo_coreless import BOARD, ROOT, STUBS
import solo_timer_carry as carry
import solo_tx_phase as phase
from parallel.d import current, wrap, wrap_window
from parallel.d.wrap_graph import source_tools

ENTRY, A, LIMIT = 10, 262, 23
GRID, WRAP = 4096, 16384


def foreground(z, ctx, mask, irq, arm):
    """Same open-instruction recurrence as solo_timer_carry, with the current arm site."""
    cumulative, analyze = mask['cumulative'], mask['analyze']
    curves = {}

    def intercept(ins, labels, contexts, cost, terminal, source, sites):
        def measured(ins, contexts, cost, closed):
            class Mark(str):
                pass

            def priced(bonus):
                marked = ins.copy()
                for pc in sites | {arm}:
                    n, op, args = ins[pc]
                    name = Mark(op)
                    name.extra = bonus if pc == arm else 4
                    marked[pc] = (n, name, args)

                def price(op):
                    return cost(op) + getattr(op, 'extra', 0)

                charged = {}
                for key in closed:  # Every masked child was closed before its caller.
                    graph, calls = contexts[key]['graph'], contexts[key]['calls']
                    path = {}
                    for u in nx.topological_sort(graph):
                        child = charged[calls[u]] if u in calls else 0
                        path[u] = child + price(marked[u[0][0]][1]) + max(
                            (path[v] for v in graph.pred[u]), default=0)
                    charged[key] = max(path.values())
                walk = cumulative(marked, contexts, price, charged, limit=LIMIT)
                return walk['maxForegroundClocksByOpenInstructionCount']

            assert arm not in sites and len(sites) == 5
            for bonus in (A, 65536):
                curves[bonus] = priced(bonus)
            return cumulative(ins, contexts, cost, closed, limit=LIMIT)

        with patch.dict(analyze.__globals__, cumulative=measured):
            return analyze(ins, labels, contexts, cost, terminal, source, sites)

    with patch.dict(mask['inventory'].__globals__, analyze=intercept):
        row = mask['inventory'](z, BOARD, ctx['fg'], irq, price_eeprom=True)
    stats = {**row, **row['eepromAdmission']}
    assert stats['maskedCalleesAllClosed'] and not stats['changedReturnIContexts']
    assert not stats['unresolvedContexts'] and max(curves[65536]) < 3*65536
    assert (stats['maxInFlightInstructionCycles'], stats['extraPerVisit']) == (6, 4)
    return stats, curves[A]


def images(archives, fg):
    """Match the load images, resolving actual one-JMP tail stubs at pointer sites."""
    def decode(z):
        target = json.loads(z.read('summary.json'))['targets'][BOARD]
        elf = z.read(ROOT+'Repetier.ino.elf')
        assert sha256(elf).hexdigest() == target['elf_sha256']
        assert json.loads(z.read(BOARD+'/verification.json'))['status'] == 'verified'
        size = target['sections']['.text']
        assert struct.unpack_from('<8I', elf, 52) == (1,148,0,0,size,size,5,2)
        assert struct.unpack_from('<8I', elf, 84) == (1,148+size,0x800200,size,680,680,6,1)
        code = bytearray(elf[148:148+size+680])
        listing = z.read(BOARD+'/disassembly.txt').decode()
        ins, tables, labels = fg.decode_linked(listing, BOARD, code)
        regions = [(j+ins[j][0], j+ins[j][0]+2*len(ts)) for j,ts in tables.items()]
        assert len(regions) == 13 and sum(hi-lo for lo,hi in regions) == 538
        stubs = {}
        for pc in STUBS:
            opcode,low = struct.unpack_from('<HH',code,pc)
            assert opcode in (0x940c,0x940d)
            stubs[pc] = 2*(low+((opcode & 1)<<16))
        parts = []
        for lo,hi in regions + [(0x5092,0x5094)]:
            for p in range(lo,hi,2):
                pointer = 2*struct.unpack_from('<H',code,p)[0]
                depth = int(pointer in stubs)
                pointer = stubs.get(pointer,pointer)
                assert 0x5094 <= pointer < size and pointer in ins
                assert depth == (pointer >= 0x20000)
                parts.append((p,depth,pointer))
                code[p:p+2] = bytes(2)
        assert len(set(stubs.values())) == len(stubs) == 177
        assert {pc for _,_,pc in parts} == set(stubs.values())
        code[STUBS.start:STUBS.stop] = bytes(STUBS.stop-STUBS.start)
        return code, parts, regions, labels, ins

    code, parts, tables, labels, ins = decode(archives[0])
    assert (code, parts, tables) == decode(archives[1])[:3]
    wrap.pins(code)
    # Anchor names in the previous source checks only. The CFG, opcodes,
    # return addresses, cycle counts and pointer comparison use actual PCs.
    main, = (pc for pc, name in labels.items() if name == 'main')
    delta = main-0x359cc
    assert -512 < delta <= 0
    arm = carry.ARM+delta
    def named(pc):
        return pc if pc < 0x2d1f8 else pc-delta
    aliases = {named(p):v for p,v in ins.items()}
    assert len(aliases) == len(ins)
    carry.anchors(aliases)
    stores = set()
    for pc,(_,op,arg) in aliases.items():
        if pc >= 0x5094 and op in ('out','sts','sbi','cbi'):
            addr = int(arg.split(',')[0],0) + (0 if op == 'sts' else 32)
            if addr in words.REGISTERS:
                stores.add(pc)
    assert len(stores) == 25
    assert all(any(base <= pc < base+len(raw)//2 for base,raw in words.BLOCKS.items())
               for pc in stores)
    for base, raw in words.BLOCKS.items():
        p = base if base < 0x2d1f8 else base+delta
        assert code[p:p+len(raw)//2].hex() == raw
    return arm, aliases, tables


def vectors(z, advance, irq, arm, aliases, tables):
    from foreground_open_budget import path_bounds
    from lease_gpio_latency import gpio_latency

    assert advance.review_elapsed_arrival_source(z,ROOT+'sketch/')['reviewed']
    paths, _ = advance.linked_compare_paths(z.read(BOARD+'/disassembly.txt').decode(), tables)
    assert max(r['readThroughClearUpperCycles'] for r in paths) < 64
    kept, = [r['retainedTarget'] for r in paths if 'retainedTarget' in r]
    assert int(kept['maskEnable'],16) == arm
    samples = {int(r['counterRead'],16) for r in paths if r['owner'] == '__vector_21'}
    costs, curves = {}, []
    cost, target = irq['cost'], irq['target']

    def admission(g, ins):
        start = next(iter(g))
        if start[0] == target(ins[4*21][2]):
            with redirect_stdout(sys.stderr):
                phase.lease_bound(ins, irq)
            assert phase.LATCHED[0] == 236
            # For coincident branch destinations allow the cheaper edge.
            def lower(u, v, data):
                width,op,_ = ins[u[0]]
                if op.startswith('br') or op in irq['SKIP']:
                    return 1 if v[0] == u[0]+width else 2
                return cost(op)
            dist = nx.single_source_dijkstra_path_length(g,start,weight=lower)
            assert {u[0] for u in dist if u[0] in samples} == samples
            costs['sample'] = min(d for u,d in dist.items() if u[0] in samples)
        return irq['admission_blocked_states'](g,ins)

    def timer1(g, root, ins):
        gate = irq['pending_advance_gate'](z, BOARD+'/', g, root, ins)
        costs['gate'] = gate
        first, = (u for u in g if u[0] == int(gate['gateEntry'],16))
        assert not any(u[0] == arm for u in nx.ancestors(g,first))
        blocked = irq['admission_blocked_states'](g,ins)
        part = g.subgraph(nx.descendants(g,first) | {first})
        assert all(part.out_degree(u) or ins[u[0]][1] == 'reti' for u in part)
        index = {u:i for i,u in enumerate(part)}
        edges = [[index[v] for v in part[u]] for u in part]
        closed = [u in blocked for u in part]
        def walks(prices):
            f,p = path_bounds(edges,closed,prices,LIMIT,root=index[first])
            s,c = path_bounds(edges,closed,prices,LIMIT,root=index[first],return_only=True)
            assert c[:3] == [None]*3 and c[3] is not None
            return f,p,s
        arms = [int(u[0] == arm) for u in part]
        assert [max(x) for x in walks(arms)] == [2,1,1]
        curves.extend(walks([cost(ins[u[0]][1])+A*int(u[0]==arm) for u in part]))
        assert curves[1][:3] == [2,3,4]
        return irq['timer1_exclusion'](g,root,ins)

    def pwm(z, p, g, root, ins, labels, cost, target):
        event = irq['event_costs'](z,p,g,root,ins,labels,cost,target)
        assert not any(u[0] == 0x35ece+arm-carry.ARM for u in g)
        carry.adc(g,root,aliases,target,event)
        gpio = gpio_latency(BOARD,ins,{v:k for k,v in labels.items()},target,True)
        cut = gpio['priorityFallback']['22']
        costs['low'] = ENTRY+max(cut['cyclesFromFirstHandlerInstruction'].values())
        return event

    with patch.dict(irq['inventory'].__globals__, admission_blocked_states=admission,
                    timer1_exclusion=timer1, event_costs=pwm):
        q = irq['inventory'](z,BOARD,constant_pwm=True)
    q[17]['pendingAdvanceGate'] = costs.pop('gate')
    costs['enable'] = kept['readThroughEnableUpperCycles']
    return q, costs, curves


def prices(q):
    assert set(q) == {17,21,22,23,25,26,32}
    for v,r in q.items():
        if v != 17:
            assert not r['interruptOpenSites'] and not r['unresolvedOwnCpuCycles']
            if v != 21:
                assert all(reg != 'TIMSK0' for _,reg,_ in r['explicitSystemRegisterSites'])
    assert ENTRY+q[21]['ownCpuBodyCycles'] == A
    assert max(ENTRY+q[v]['ownCpuBodyCycles'] for v in (23,25,26,32)) == 111
    event = q[22]['eventCostDiagnostic']
    p = event['phaseAndRearmDiagnostic']
    assert p['compareSpacingCycles'] == GRID and p['compareFlagDelayCycles'] == 64
    assert p['visibleFlagToNextEqualityCycles'] == GRID-64
    assert p['bodyThroughOcr0bWriteUpperCycles']+ENTRY == wrap.PREFIX
    forbidden = set(p['excludedEventCombination'])
    assert forbidden == {'heaterFrame','keyScan'}
    paths = [(ENTRY+r['bodyCycles'],set(r['events'])) for r in event['pathClasses']
             if not forbidden.issubset(r['events'])]
    return (max(t for t,_ in paths),
            max(t for t,ev in paths if 'adcPublication' not in ev),
            max(t for t,ev in paths if 'heaterFrame' in ev))


def wide(proof, heavy, ordinary):
    """solo_timer_chunks restricted to regular Timer1, including a split final wait."""
    fg, fragment, prefix, suffix = proof
    gap, short = 101+31*64+1, 101+2*64+1
    assert 2*short+255*64+1 > WRAP+A and 202+1 < short
    assert 236+heavy+2 < gap and heavy < GRID
    assert 2*236+fragment[3] < gap+short
    assert prefix[4]+236 < gap and prefix[4]+2*236+max(fg)+404 < 2*gap

    def window(h, b, cost, tail):
        available = 1+(h+A+gap-short)//gap
        base = 111+6+cost+tail
        bounds = [base+236*available+fragment[1+available+b+2]]
        for m in range(1+(b+1)//2):
            assert max(1+available+1+m+2+b,available+6+b-m) <= LIMIT
            aba = b == 1 and m == 1
            a = 3 if aba else available
            kt = 1+a+1+m+2+b
            ko = 1 if aba else 4 if not b else 1+a+1+b
            starts = 400*m
            if m:
                starts += prefix[4 if aba else kt]
            if m == 2:
                starts += prefix[kt//2]
            bounds.append(base+236*a+suffix[ko]+starts+fg[a+6+b-m]+404)
        return max(bounds)

    direct = window(GRID-64,0,0,wrap.PREFIX)
    prior = window(2*GRID-64,1,heavy+ordinary,wrap.PREFIX)-GRID
    if max(direct,prior) >= GRID-64:
        raise ValueError('OCR0B deadline not closed')
    ack = window(WRAP,4,heavy+4*ordinary,64+ENTRY)
    if ack >= WRAP:
        raise ValueError('Overflow deadline not closed')
    return direct,prior,ack


def fixed(proof, heavy, ordinary):
    """I=36, regular entries, no inherited short wait. Reprice the previous B."""
    fg,fragment,prefix,suffix = proof
    gap = 101+37*64+1
    assert 236+heavy+2 < gap

    def ocr(h,b,cost):
        a = 1+(h+A)//gap
        # A single B cannot pass a fresh Timer1 gate.
        stays = fragment[1+a+b+2]
        leaves = suffix[1+a+b+1]+fg[a+6+b]+404
        return 111+6+a*236+cost+wrap.PREFIX+max(stays,leaves)

    direct = ocr(GRID-64,0,0)
    prior = ocr(2*GRID-64,1,heavy+ordinary)-GRID
    select = max(direct,prior)-wrap.PREFIX
    paid = GRID-64-select
    if paid <= wrap.PREFIX:
        raise ValueError('Previous COMPB not selected soon enough')

    def ack(b,full,light):
        h = 64+b*GRID
        assert b in (2,3) and h < WRAP
        a = 1+(h+A)//gap
        carry_in = max(111+full+(b-1)*light, full+b*light-paid)
        common = 6+64+ENTRY+carry_in+a*236
        stays = fragment[1+a+b+2]
        leaves = suffix[1+a+b+1]+fg[a+6+b]+404
        split = wrap_window.reserve(suffix,prefix,1+a+1+1+2+b,1+a+b+1)
        passes = split+400+fg[a+6+b-1]+404
        result = common+max(stays,leaves,passes)
        if result >= h:
            raise ValueError('Window exceeds assumed number of B flags')
        return result

    return dict(direct=direct,prior=prior,paid=paid,
                wrapAck=ack(3,heavy,ordinary),withAssumedWarmCosts=ack(2,850,467))


def compose(advance, stats, fg, q, costs, curves):
    gate = q[17]['pendingAdvanceGate']
    assert (gate['entryBeforeGateUpperCycles'],gate['bodyToPendingAdmissionUpperCycles']) == (390,392)
    assert (advance.DIRECTION_DELAY,advance.CHUNK,advance.PRESCALE) == (40,254,64)
    assert advance.phase_replay()['earliestFlagAfterCounterReadCycles'] == 129
    assert costs['sample'] >= 101
    assert (q[17]['selfMask']['statePairs'] > 0 and not q[17]['unresolvedAdmissionMaskedCycles'])
    response = advance.pending_admission_upper({str(v):r for v,r in q.items()},stats)
    selected = response['pendingToSelectionUpperCycles']
    total = selected + A + costs['enable']
    assert total < WRAP-64
    full,ordinary,frame = prices(q)
    proof = (fg,*curves)
    direct,prior,ack = wide(proof,full,ordinary)
    result = wrap.limits(full,frame,costs['low'],ocr=max(direct,prior),ack=ack)
    return dict(foregroundStates=stats['states'],timer1States=q[17]['states'],
                prices=[full,ordinary,frame],compaSelection=selected,compaThroughService=total,
                compaPhaseSelection=response['withReviewedPwmPhaseUpperCycles'],
                compaCases=response['byInterruptedContextUpperCycles'],details=costs,
                direct=direct,prior=prior,regular=result,fixed36=fixed(proof,full,ordinary),
                curvesSha256=sha256(json.dumps(proof).encode()).hexdigest())


def diagnostics(z,advance,q):
    """Match the nominal CI numbers without treating conditional P0 fields as a pass."""
    audit = json.loads(z.read('a73-linked.json'))
    cpu = json.loads(z.read('task0032/irq-cpu.json'))
    service = json.loads(z.read('task0032/advance-service.json'))
    assert audit['merge'] == cpu['testedMerge'] == service['testedMerge'] == current.CURRENT
    assert audit['archiveSha256'] == cpu['sha256'] == service['sha256']
    row = audit['boards'][BOARD]
    gate = audit['p0SoftwareGate']
    assert not gate['releaseProof'] and not row['reviewedImageOwnership']['reviewedImageMatched']
    unresolved = sorted(k for k,ok in gate['boardChecks'][BOARD].items() if not ok)
    assert 'progressCheckToPublication' in unresolved and 'physicalGpioCutAndComposedResponse' in unresolved
    for name in ('disassembly.txt','build/Repetier.ino.elf'):
        assert sha256(z.read(BOARD+'/'+name)).hexdigest() == row['hashes'][name]
    for v,r in q.items():
        linked = cpu['boards'][BOARD][str(v)]
        for k in ('states','interruptOpenSites','acyclicAdmissionMaskedBodyCycles','ownCpuBodyCycles',
                  'pendingAdvanceGate','eventCostDiagnostic','selfMask'):
            if k in r:
                assert json.loads(json.dumps(r[k])) == linked[k], (v,k)
    nominal = advance.pending_admission_upper({str(v):r for v,r in q.items()},row['foregroundMask'])
    assert nominal == service['boards'][BOARD]['pendingAdmission']
    lease = row['conditionalLeaseResponse']
    guard = row['progressGrantDiagnostic']
    high = max(guard[k] for k in ('pwmProgressToLastHighCycles','progressCheckToGrantCycles',
                                  'progressCheckToWdiCycles'))
    assert guard['verified'] and guard['guardSatisfied'] and high < guard['guardCycles'] == 1024
    assert lease['beforePwmPending']['timer3FlagVisibility'] == 256
    assert not lease['releaseProof']
    return dict(nominalSelection=nominal['pendingToSelectionUpperCycles'],
                nominalThroughService=service['boards'][BOARD]['flagToRearmOrDisarmUpperCycles'],
                nominalCharges=nominal['charges'],conditionalLease=lease['fromCompareEqualityCycles'],
                progressDiagnostic=high,p0Open=unresolved)


def run(source, arduino, native):
    current.bind((arduino,native))
    advance,(ctx,mask,irq) = source_tools(source)
    gpio = source/'tools/task0034/lease_gpio_latency.py'
    assert sha256(gpio.read_bytes()).hexdigest() == '8b205831bd21a66c11e5e28f11add3e6b64b45633c8b078d64b170a2a1b28d13'
    with ZipFile(arduino) as z, ZipFile(native) as n:
        for name in ('HAL.cpp','Printer.cpp','ExtrusionOutput.h','StepExecutor.cpp'):
            assert (source/'Repetier'/name).read_bytes() == z.read(ROOT+'sketch/'+name).split(b'\n',1)[1]
        arm,aliases,tables = images((z,n),ctx['fg'])
        q,costs,curves = vectors(z,advance,irq,arm,aliases,tables)
        stats,fg = foreground(z,ctx,mask,irq,arm)
        result = compose(advance,stats,fg,q,costs,curves)
        result['ci'] = diagnostics(z,advance,q)
    return dict(sha=current.CURRENT,board=BOARD,conditional=True,releaseProof=False,
                runHistory=False,physicalAcceptance=False,**result)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
