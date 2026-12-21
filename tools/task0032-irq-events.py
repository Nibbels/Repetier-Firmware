#!/usr/bin/env python3
"""Check A73 event costs on a pinned canonical archive, for diagnosis only.

Supply the production checkout, ZIP, SHA-256 and tested commit in that order.
Use the same NetworkX installation as A73. Work is in memory only.

The A73 instruction decoder, state graph and reachability assumptions are
shared. Recheck all reached instruction bytes and vector targets against the
ELF, then independently count cyclic components and compute path costs.
The costs exclude interrupt entry and nested work. A Timer1 admission bound
does not bound execution of a complete invocation. This proves neither
control-flow completeness nor service rates, GPIO safety or release fitness.
"""
import argparse
from collections import Counter, deque
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import struct
import sys
from zipfile import ZipFile

import networkx as nx

sys.dont_write_bytecode = True

# Reference 4e487094. Changes to path classes or costs warrant a new review.
# Each board has a Timer1 admission maximum, six ISR body maxima and the PWM
# base plus four event increments, all in CPU clocks.
VECTORS = (21, 22, 23, 25, 26, 32)
EVENTS = ('heaterFrame', 'compensation', 'adcPublication', 'keyScan')
DUAL = (1378, (273, 1776, 77, 76, 80, 110), (385, 207, 73, 865, 246))
REFERENCE = {
    'RF1000': (1383, (255, 1489, 77, 76, 80, 106), (365, 175, 73, 630, 246)),
    'RF2000': DUAL,
    'RF2000v2': DUAL,
    'RF2000-X44': (1378, (252, 1585, 77, 76, 80, 101), (387, 167, 73, 712, 246)),
}
TIMER1_SIZES = {4: 42, 6: 11, 13: 14, 18: 14, 19: 33, 800: 2}
GRAPH_SHA256 = '2ae6e99b06107a6e4ebd9ef35fa7c51aead4b52f10a7d7ae67ac2881f0fb5d8b'

# Charge the full upper cost per instruction, including the worst skip even
# on a path where the following instruction has only one word.
CHARGES = {
    5: 'call ret reti eicall',
    4: 'rcall icall',
    3: 'cpse sbrc sbrs sbis sbic lpm elpm jmp',
    2: 'ld ldd lds st sts std rjmp adiw sbiw sbi cbi push pop mul muls mulsu',
    1: ('mov movw adc add and andi asr bld bst clc cli clr clt com cp cpc cpi dec '
        'eor inc in ldi lsl lsr neg nop or ori out rol ror sbc sbci sec sei set '
        'sub subi swap tst wdr'),
}
COST = {op: n for n, names in CHARGES.items() for op in names.split()}


def longest_paths(graph, ins, events, removed=frozenset(), bonus=None):
    """Kahn order after cuts. Merge equal event sets at the same machine state."""
    bonus = bonus or {}
    pending = {n: sum(p not in removed for p in graph.pred[n])
               for n in graph if n not in removed}
    roots = deque(n for n, degree in pending.items() if not degree)
    assert roots and (removed or len(roots) == 1)
    arriving, maxima = {}, {}
    while roots:
        node = roots.popleft()
        del pending[node]
        op = ins[node[0]][1]
        charge = (2 if op.startswith('br') else COST[op]) + bonus.get(node, 0)
        incoming = arriving.pop(node, {0: 0})
        event = events.get(node[0], 0)
        assert not any(mask & event for mask in incoming), 'repeated event'
        outgoing = {mask | event: value + charge for mask, value in incoming.items()}
        children = [x for x in graph.succ[node] if x not in removed]
        if not children:
            assert removed or op == 'reti'
            children = [None]
        for child in children:
            if child is None:
                dest = maxima
            else:
                pending[child] -= 1
                if not pending[child]:
                    roots.append(child)
                dest = arriving.setdefault(child, {})
            for mask, value in outgoing.items():
                dest[mask] = max(dest.get(mask, 0), value)
    assert not pending and not arriving, 'cycle survived the cuts'
    return maxima


def cycles(graph):
    """Kosaraju, with a persistent visited set in the second pass."""
    order = list(nx.dfs_postorder_nodes(graph.reverse(copy=False)))
    seen = set()
    for start in reversed(order):
        if start in seen:
            continue
        todo, component = [start], set()
        while todo:
            node = todo.pop()
            if node in seen:
                continue
            seen.add(node)
            component.add(node)
            todo.extend(graph.succ[node])
        if len(component) > 1 or graph.has_edge(start, start):
            yield component
    assert len(seen) == len(graph)


def timer1(graph, ins, components):
    # A successor of SEI or an enabling SREG restore can still block admission.
    def delay(node):
        _, op, arg = ins[node[0]]
        return op == 'sei' or (op == 'out' and int(arg.split(',')[0], 0) == 0x3f)

    allowed = {n for n in graph if n[-1] and not any(delay(p) for p in graph.pred[n])}
    assert Counter(map(len, components)) == TIMER1_SIZES
    assert all(c & allowed for c in components)
    # Checking one opportunity per component alone could miss a nested loop.
    return longest_paths(graph, ins, {}, removed=allowed)[0]


def compa(graph, ins, components):
    """Only collapse an LDI/DEC/BRNE pulse delay with one witnessed entrance."""
    dag = graph.copy()
    extra = {}
    for component in components:
        dec, branch = sorted(component, key=lambda n: n[0])
        assert ins[dec[0]][1] == 'dec' and ins[branch[0]][1] == 'brne'
        assert dec[0] + 2 == branch[0]
        load, = set(graph.pred[dec]) - {branch}
        assert set(graph.succ[dec]) == {branch} and set(graph.pred[branch]) == {dec}
        assert len(graph.succ[branch]) == 2 and dec in graph.succ[branch]
        width, op, arg = ins[load[0]]
        reg, imm = arg.split(';')[0].strip().split(', ')
        assert op == 'ldi' and reg == ins[dec[0]][2] and load[0] + width == dec[0]
        assert 0 <= int(imm, 0) <= 255
        repetitions = int(imm, 0) or 256
        extra[dec] = 3 * (repetitions - 1)
        dag.remove_edge(branch, dec)
    return longest_paths(dag, ins, {}, bonus=extra)


def data_address(symbols, pattern, size=1):
    row, = re.findall(r'^([0-9a-f]{8}) ' + format(size, '08x') + r' [bB] ' +
                     pattern + r'$', symbols, re.M)
    address = int(row, 16) - 0x800000
    assert 0x200 <= address <= 0x2200 - size
    return address


def pwm_sites(pcs, ins, symbols):
    heater = data_address(symbols, '__vector_22::pwm_count_heater')
    adc = data_address(symbols, r'[^\n]*temperatureAdcCount[^\n]*')
    sites = {}
    for pc in pcs:
        _, op, arg = ins[pc]
        operands = arg.split(';')[0].strip().split(', ')
        if op in ('call', 'rcall'):
            if 'checkHeaterLeases()' in arg:
                sites[pc] = 1
            if 'pingWatchdog()' in arg:
                sites[pc] = 2
        if op == 'sts' and int(operands[0], 0) == adc and operands[1] == 'r1':
            sites[pc] = 4
        if op == 'sbrs' and operands == ['r24', '2'] and pc - 4 in pcs:
            _, prev, args = ins[pc - 4]
            if prev == 'lds' and int(args.split(';')[0].split(',')[1], 0) == heater:
                assert args.startswith('r24,') and pc + 4 in pcs
                sites[pc + 4] = 8
    assert sorted(sites.values()) == [1, 2, 4, 8], sites
    return sites


def udre_template(symbols):
    """Relocate the reviewed handler for the 64-byte TX ring and resync marker."""
    tx = data_address(symbols, 'UsbSerial::tx_', 66)
    flags = data_address(symbols, 'UsbSerial::lossFlags_')
    marker = data_address(symbols, 'UsbSerial::resyncTxMarker_')
    assert len(set(range(tx, tx + 66)) | {flags, marker}) == 68

    def immediate(base, register, value):
        return base | ((value & 0xf0) << 4) | ((register - 16) << 4) | (value & 15)

    offset = (-tx) & 0xffff
    words = [
        0x921f, 0x920f, 0xb60f, 0x920f, 0x2411, 0xb60b, 0x920f, 0x938f, 0x939f, 0x93ef, 0x93ff,
        0x9180, tx + 65, 0x9190, tx + 64, 0x1389, 0xc010,  # compare tail with head
        0x9180, 0xc1, 0x7d8f, 0x9380, 0xc1,  # disable UDRIE on empty
        0x91ff, 0x91ef, 0x919f, 0x918f, 0x900f, 0xbe0b, 0x900f, 0xbe0f, 0x900f, 0x901f, 0x9518,
        0x2fe8, 0xe0f0, immediate(0x5000, 30, offset), immediate(0x4000, 31, offset >> 8),
        0x8190, 0x9390, 0xc6, 0x5f8f, 0x738f, 0x9380, tx + 65,  # transmit and advance
        0x9190, flags, 0xff97, 0xcfe6, 0x9190, marker, 0x1389, 0xcfe2,
        0x9180, flags, 0x778f, 0x9380, flags, 0xcfdc,  # clear only bit 7 at marker
    ]
    return struct.pack('<58H', *words)


def rejects(check, *args):
    try:
        check(*args)
    except AssertionError:
        return
    raise AssertionError('mutant accepted')


def match_handler(blob, template):
    assert blob == template, 'changed UDRE handler'


def check_udre(image, pc, symbols):
    template = udre_template(symbols)
    actual = image[pc:pc + len(template)]
    match_handler(actual, template)
    for i in range(len(actual)):
        bad = bytearray(actual)
        bad[i] ^= 1
        rejects(match_handler, bad, template)
    return len(actual)


def observer(image, symbols, result):
    def observe(v, graph, entry, ins, raw, name):
        assert v not in result
        # ATmega2560 application vector table, four bytes per absolute JMP.
        opcode, low = struct.unpack_from('<HH', image, 4 * v)
        assert opcode in (0x940c, 0x940d)
        assert entry[0] == 2 * (low + ((opcode & 1) << 16))
        pcs = {node[0] for node in graph}
        for pc in pcs:
            assert all(image[k] == raw[k] for k in range(pc, pc + ins[pc][0]))
        components = list(cycles(graph))
        inventory = Counter()
        for c in components:
            addresses = [n[0] for n in c]
            inventory[(len(c), name(min(addresses)), name(max(addresses)))] += 1
        data = result[v] = dict(states=len(graph), loops=inventory)
        if v == 17:
            data['masked'] = timer1(graph, ins, components)
        elif v == 21:
            data['costs'] = compa(graph, ins, components)
        else:
            assert not components
            events = {}
            if v == 22:
                events = data['sites'] = pwm_sites(pcs, ins, symbols)
            if v == 26:
                data['byteControls'] = check_udre(image, entry[0], symbols)
                send, = [pc for pc in pcs if ins[pc][1] == 'sts' and
                         int(ins[pc][2].split(',')[0], 0) == 0xc6]
                events = {send: 1}
            data['costs'] = longest_paths(graph, ins, events)
    return observe


def graph_builder(directory):
    # The pinned producer keeps the graph local. Observe it in memory at the
    # one point after traversal and before the original bound computation.
    path = directory / 'irq-mask-cfg.py'
    source = path.read_bytes()
    assert sha256(source).hexdigest() == GRAPH_SHA256, 'review graph builder'
    anchor = '        def masked_bound(mask, retain_path=False):'
    source = source.decode()
    assert source.count(anchor) == 1
    hook = '        observe(v, g, root, ins, raw, name)\n'
    scope = {'__name__': 'irq_event_diagnostic', '__file__': str(path)}
    exec(compile(source.replace(anchor, hook + anchor), str(path), 'exec'), scope)
    return scope


def compare(irq, actual, board):
    admission, cpu, pwm = REFERENCE[board]
    assert set(irq) == set(actual) == {17, *VECTORS}
    for v, row in irq.items():
        assert row['states'] == actual[v]['states']
        assert row['unresolvedAdmissionMaskedCycles'] == 0
        assert Counter((s['states'], s['first'], s['last']) for s in
                       row['ownCpuCyclesComponents']) == actual[v]['loops']
    timer = irq[17]
    assert timer['ownCpuBodyCycles'] is None
    assert timer['unresolvedOwnCpuCycles'] == sum(actual[17]['loops'].values()) == 116
    assert timer['acyclicAdmissionMaskedBodyCycles'] == actual[17]['masked'] == admission
    assert not timer['admissionMaskedCycles']
    assert sum(actual[21]['loops'].values()) == (2 if board in ('RF2000', 'RF2000v2') else 1)
    for v, bound in zip(VECTORS, cpu):
        assert irq[v]['ownCpuBodyCycles'] == max(actual[v]['costs'].values()) == bound
        assert irq[v]['acyclicAdmissionMaskedBodyCycles'] == bound
        assert irq[v]['unresolvedOwnCpuCycles'] == 0 and not irq[v]['interruptOpenSites']
    tx = irq[26]['txEventBodyCycles']
    assert actual[26]['costs'] == {0: 54, 1: 80}
    assert tx == {'emptyRing': 54, 'byteDelivered': 80}
    pwm_row = irq[22]['eventCostDiagnostic']
    assert pwm_row['entryCyclesExcluded'] is True and pwm_row['releaseProof'] is False
    assert pwm_row['baseBodyCycles'] == pwm[0] and pwm_row['peakBodyCycles'] == cpu[1]
    assert pwm_row['eventSurchargeCycles'] == dict(zip(EVENTS, pwm[1:]))
    assert pwm_row['candidateMinAverageSpacingInvocations'] == dict(zip(EVENTS, (128, 62, 32, 2)))
    assert set(pwm_row['eventSites']) == set(EVENTS)
    assert {int(pc, 16): 1 << EVENTS.index(k) for k, pc in
            pwm_row['eventSites'].items()} == actual[22]['sites']
    seen = set()
    for row in pwm_row['pathClasses']:
        events = row['events']
        assert len(set(events)) == len(events) and set(events) <= set(EVENTS)
        mask = sum(1 << EVENTS.index(k) for k in events)
        assert mask not in seen
        seen.add(mask)
        assert row['bodyCycles'] == actual[22]['costs'][mask]
        assert row['bodyCycles'] == pwm[0] + sum(pwm_row['eventSurchargeCycles'][k] for k in events)
    assert seen == set(actual[22]['costs']) == set(range(16))


def negative_controls(irq, actual, board):
    pwm = (22, 'eventCostDiagnostic')
    cases = [
        ((17, 'ownCpuBodyCycles'), actual[17]['masked']),
        ((17, 'unresolvedOwnCpuCycles'), 25),
        ((17, 'ownCpuCyclesComponents', 0, 'states'), 0),
        ((17, 'unresolvedAdmissionMaskedCycles'), 1),
        ((25, 'ownCpuBodyCycles'), 75),
        ((21, 'unresolvedOwnCpuCycles'), 1),
        ((26, 'txEventBodyCycles', 'byteDelivered'), 68),
        ((26, 'txEventBodyCycles', 'emptyRing'), 0),
        (pwm + ('pathClasses',), [irq[22]['eventCostDiagnostic']['pathClasses'][0]] * 16),
        (pwm + ('pathClasses', 0, 'bodyCycles'), 0),
        (pwm + ('eventSurchargeCycles', 'keyScan'), 0),
        (pwm + ('releaseProof',), True),
    ]
    for path, replacement in cases:
        bad = deepcopy(irq)
        node = bad
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = replacement
        rejects(compare, bad, actual, board)
    return len(cases)


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('sha256')
    parser.add_argument('tested_sha')
    args = parser.parse_args()
    assert re.fullmatch('[a-f0-9]{64}', args.sha256)
    assert re.fullmatch('[a-f0-9]{40}', args.tested_sha)
    directory = args.checkout.resolve() / 'tools/task0034'
    sys.path.insert(0, str(directory))
    generate = runpy.run_path(str(directory / 'global-a73-evidence.py'))['generate']
    elf_text = runpy.run_path(str(directory / 'startup-stack.py'))['elf_text']
    # generate verifies the ZIP digest, tested commit, recovery and ELF/map/HEX hashes.
    archive = generate(args.archive, args.sha256, args.tested_sha)
    builder = graph_builder(directory)
    with ZipFile(args.archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        summary = json.loads(z.read('summary.json'))
        assert summary['build_profile'] == 'standard-recovery'
        assert summary['host_requested'] is True and summary['avr_requested'] is True
        report = json.loads(z.read('a73-linked.json'))
        assert report['merge'] == args.tested_sha and not report['archiveFailures']
        assert set(report['boards']) == set(REFERENCE)
        assert report['p0SoftwareGate']['timer1FullInvocationWcet'] is None
        print(args.tested_sha, args.sha256, 'diagnostic only, releaseProof=false')
        for board, data in report['boards'].items():
            assert archive['boards'][board]['hashes'] == data['hashes']
            image = elf_text(z.read(board + '/build/Repetier.ino.elf'))
            symbols = z.read(board + '/symbols.txt').decode()
            actual = {}
            builder['observe'] = observer(image, symbols, actual)
            fresh = builder['inventory'](z, board, constant_pwm=True)
            saved = {int(v): row for v, row in data['interrupts'].items()}
            assert len(saved) == len(data['interrupts'])
            compare(fresh, actual, board)
            compare(saved, actual, board)
            count = negative_controls(saved, actual, board)
            print(board, 'Timer1 SCCs', sum(actual[17]['loops'].values()),
                  'admission', actual[17]['masked'], 'bodies',
                  [max(actual[v]['costs'].values()) for v in VECTORS],
                  'PWM classes', len(actual[22]['costs']), 'UDRE', actual[26]['costs'],
                  'negative controls', count, 'report,', actual[26]['byteControls'], 'UDRE bytes',
                  flush=True)


if __name__ == '__main__':
    main()
