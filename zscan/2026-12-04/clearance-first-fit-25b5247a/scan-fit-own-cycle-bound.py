#!/usr/bin/env python3
"""Conditional fit own-cycle bound for the four integrated Canonical #1875 ELFs."""
import argparse
import ast
import hashlib
import importlib.util
import json
import sys
import zipfile
from functools import lru_cache
from pathlib import Path

if not __debug__:
    raise SystemExit("Run without Python optimization so evidence assertions remain active.")

sys.dont_write_bytecode = True
sys.setrecursionlimit(20_000)
SOURCE_HEAD = '6e103761eadac4c23ef36ef201f5c2ff1e2ab6c6'
TARGET_HEAD = 'c440fc8e87b98920f7819e2c8e8afafe8fcd4bc9'
TESTED_MERGE = '25b5247a677c3649e54c19c59614cefd7b705c80'
CANONICAL_RUN = 47370362981
CANONICAL_ARTIFACT = 15861105541
CANONICAL_SHA = '339197f33cfa1cbe54f968a8f95465b0ec133742e205a505c0266995e9a0ca7e'
HEADER_SHA = '765b67e3d094687a257334993e9e864b38c04a0a92fea82cc012290b7ebf485e'
INTERPRETER_SHA = 'd7f5eeda5bfd7d311f51c1794c00833e58a213e48ec553d8355b042ae3bf3910'
CONTRACT_SHA = '2e2c1ddc20905006e562968186052da38ef767a20290262f252dd365936940d9'
EXPECTED = {'RF1000': {'build/Repetier.ino.elf': 'ca5409b28534d3c03c76dd5f1a3d23ec9a40df88b59404fd3ecb2d6a4b1d0c41',
            'build/Repetier.ino.hex': 'a2067a800c0f6b80bf849ed33038aa169cd1004216bee68d9b702a805a74ceeb',
            'symbols.txt': '2df849f15c76b9a25ada763270d9f221ff9b276f34d643e9f6e254f6e9e1f582',
            'disassembly.txt': 'a9475a9895e255b6300e75533afde7ee4360f5ccf4cf9a6865088dc8659a94cc'},
 'RF2000': {'build/Repetier.ino.elf': '2e765d3231f6df714367f376bf62d315f170ff0927728f655a54f25053690bf2',
            'build/Repetier.ino.hex': '6f8c88d4fdf09cef88975c15c35b49b6da5feeceba0e1b43b877c636c8b1f890',
            'symbols.txt': '6eeb8601ec71901cf5e097829a70267d9324a6bfe8b87a26ed311fa7b6e3a2bd',
            'disassembly.txt': 'c2e04729c05205d038f76b49e09f339986cd26950054d9fc82ea2aa2639e05eb'},
 'RF2000v2': {'build/Repetier.ino.elf': 'e36690a468df052a638847efe7b80d919fa3ede7c0592ffd25b58cd94ec06f0e',
              'build/Repetier.ino.hex': '28f29a1c7c57df45beec53eceac4d9058db7fcc251fd4ec878c53806215ab1f6',
              'symbols.txt': 'fac1993164a659967d5d119d3a62535c7c1cecb31b894a147c94bbb2c22851e1',
              'disassembly.txt': '93b508500555728eee66f36265e94dc845e18cc7bcb426ada7f8cfedbf3691b4'},
 'RF2000-X44': {'build/Repetier.ino.elf': 'e4105c0e601aea9b682f3c9b94095962e29720424cb13a025be0824e26d2efb0',
                'build/Repetier.ino.hex': 'f3b78a9dd98ec448b2b673eb74acaf87b4047e3f07a5ddd5f7353aa23da0e5e7',
                'symbols.txt': '2095600e452e0e4c6a522ace61741851f7b654629d850d1edc8537798f9c9f11',
                'disassembly.txt': '8717c390d366a533abd1689ce2a0921620164e8ea7be90ff0ca7b21e128a1f78'}}
# Each tuple gives the function-relative feedback source, target and maximum
# number of taken edges. The following six were reviewed on the linked ELF.
SOURCE_EDGES = {
    'advanceFit': [(0x98, 0x72, 24), (0x6ee, 0x68e, 24)],
    'consider': [(0x104, 0xfe, 16)],
    'loss': [(0x116, 0x50, 24)],
    'regression': [(0xac, 0x7a, 24), (0x1ac, 0x122, 24)],
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, required=True,
                    help='Checkout at the source head or tested merge')
parser.add_argument('--evidence', type=Path, required=True,
                    help='Original Canonical ZIP or a ZIP with identical board-prefixed replay inputs')
parser.add_argument('--board', required=True, choices=EXPECTED)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
args.out.write_text(json.dumps({'complete': False, 'release_proof': False}) + '\n')
repo = args.repo.resolve()
header_source = (repo / 'Repetier/PressureMeasurement.h').read_bytes()
assert sha(header_source) == HEADER_SHA
with zipfile.ZipFile(args.evidence) as archive:
    for name, digest in EXPECTED[args.board].items():
        assert sha(archive.read(f'{args.board}/{name}')) == digest, name
    copied_header = f'{args.board}/build/sketch/PressureMeasurement.h'
    if copied_header in archive.namelist():
        directive, contents = archive.read(copied_header).split(b'\n', 1)
        assert directive.startswith(b'#line 1 ') and contents == header_source
interpreter = repo / 'tools/avr-motion-diagnostics/linked_motion.py'
assert sha(interpreter.read_bytes()) == INTERPRETER_SHA
spec = importlib.util.spec_from_file_location('scan_bound_avr', interpreter)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
img = module.Image(args.evidence, args.board)

contract_file = repo / 'tools/task0032/planner-linked-window.py'
assert sha(contract_file.read_bytes()) == CONTRACT_SHA
contract_ast = ast.parse(contract_file.read_text())
LIB = next(ast.literal_eval(node.value) for node in contract_ast.body
           if isinstance(node, ast.Assign)
           and any(isinstance(t, ast.Name) and t.id == 'LIB' for t in node.targets))

used_cuts = {}
fit_mask_sites = set()


def target(pc):
    size, op, operands, _ = img.code[pc]
    if op in ('rjmp', 'rcall') or op.startswith('br'):
        return pc + size + int(operands[0][1:])
    return int(operands[0], 0)


def successors(pc):
    size, op, _, _ = img.code[pc]
    following = pc + size
    if op == 'ret':
        return []
    assert op not in ('ijmp', 'eijmp', 'icall', 'eicall', 'reti'), (hex(pc), op)
    if op in ('jmp', 'rjmp'):
        return [target(pc)]
    if op.startswith('br'):
        return [following, target(pc)]
    if op in ('cpse', 'sbrc', 'sbrs', 'sbic', 'sbis'):
        return [following, following + img.code[following][0]]
    return [following]


def cost(op):
    if op in ('call', 'ret'):
        return 5
    if op == 'rcall':
        return 4
    if op in ('cpse', 'sbrc', 'sbrs', 'sbic', 'sbis', 'jmp', 'lpm', 'elpm'):
        return 3
    if op.startswith('br') or op in TWO_CYCLE_OPS:
        return 2
    assert op in SINGLE_CYCLE_OPS, ('unreviewed opcode', op)
    return 1


SINGLE_CYCLE_OPS = set(
    'adc add and andi asr bld bst clr com cp cpc cpi dec eor in inc ldi lsl lsr mov '
    'movw neg nop or ori out rol ror sbc sbci ser sub subi swap tst cli sei clc sec '
    'clt set bset bclr'.split()
)
TWO_CYCLE_OPS = set(
    'rjmp ld ldd lds st std sts push pop sbi cbi adiw sbiw mul muls mulsu fmul '
    'fmuls fmulsu'.split()
)


def components(graph):
    index, low = {}, {}
    stack, active, result = [], set(), []

    def visit(node):
        index[node] = low[node] = len(index)
        stack.append(node)
        active.add(node)
        for successor in graph[node]:
            if successor not in index:
                visit(successor)
                low[node] = min(low[node], low[successor])
            elif successor in active:
                low[node] = min(low[node], index[successor])
        if low[node] == index[node]:
            component = set()
            while True:
                member = stack.pop()
                active.remove(member)
                component.add(member)
                if member == node:
                    break
            result.append(component)

    for node in graph:
        if node not in index:
            visit(node)
    return result


def bounded(graph, weight, cuts):
    groups = components(graph)
    index = {node: i for i, group in enumerate(groups) for node in group}
    dag, weights = {}, {}
    for i, group in enumerate(groups):
        dag[i] = {index[to] for node in group for to in graph[node] if to not in group}
        first = next(iter(group))
        if len(group) == 1 and first not in graph[first]:
            weights[i] = weight(first)
            continue
        subgraph = {node: [to for to in graph[node] if to in group] for node in group}
        witnesses = [(node, to) for node in group for to in subgraph[node] if (node, to) in cuts]
        assert len(witnesses) == 1, (
            'a cyclic component must have exactly one reviewed feedback edge',
            hex(min(group)), hex(max(group)), witnesses,
        )
        node, to = witnesses[0]
        used_cuts[node, to] = cuts[node, to]
        subgraph[node].remove(to)
        weights[i] = (cuts[node, to] + 1) * bounded(subgraph, weight, cuts)

    @lru_cache(None)
    def visit(i):
        return weights[i] + max((visit(to) for to in dag[i]), default=0)

    return max(map(visit, dag), default=0)


def dominates(start, candidate, use):
    todo, seen = [start], set()
    while todo:
        pc = todo.pop()
        if pc == candidate or pc in seen:
            continue
        if pc == use:
            return False
        seen.add(pc)
        todo.extend(successors(pc))
    return True


def instructions(start):
    graph = {}
    todo = [start]
    while todo:
        pc = todo.pop()
        if pc not in graph:
            graph[pc] = successors(pc)
            todo.extend(graph[pc])
    return graph


cuts = {}
source_cuts = {}
for name, rows in LIB.items():
    if name not in img.symbols:
        continue
    start = img.symbols[name]
    for source, target_offset, count in rows:
        assert start + target_offset in successors(start + source), (name, source, target_offset)
        cuts[start + source, start + target_offset] = count
divide = img.symbols['__divsf3x']
assert divide + 0x9a in successors(divide + 0xb6)
cuts[divide + 0xb6, divide + 0x9a] = 8
for name, rows in SOURCE_EDGES.items():
    matches = [(symbol, start) for symbol, start in img.symbols.items()
               if f'ProbeTrace::{name}(' in symbol and img.sizes[symbol]]
    assert len(matches) == 1, (name, matches)
    symbol, start = matches[0]
    for source, target_offset, count in rows:
        feedback, destination = start + source, start + target_offset
        assert destination in successors(feedback) and dominates(start, destination, feedback)
        cuts[feedback, destination] = count
        source_cuts[feedback, destination] = {
            'symbol': symbol,
            'feedback_offset': hex(source),
            'target_offset': hex(target_offset),
            'maximum_taken': count,
        }


routines = {}


@lru_cache(None)
def function(start):
    def weight(pc):
        size, op, _, _ = img.code[pc]
        # Numerical code preserves I except for the linked SP update.
        if op == 'cli':
            sequence = tuple(img.code[pc + offset][:3] for offset in (-2, 0, 2, 4, 6))
            assert sequence == (
                (2, 'in', ('r0', '0x3f')),
                (2, 'cli', ()),
                (2, 'out', ('0x3e', 'r29')),
                (2, 'out', ('0x3f', 'r0')),
                (2, 'out', ('0x3d', 'r28')),
            ), (hex(pc), sequence)
            fit_mask_sites.add(hex(pc))
        elif op == 'out' and img.code[pc][2][0] == '0x3f':
            assert img.code.get(pc - 4, (None, None))[1] == 'cli', (hex(pc), op)
        else:
            assert op not in ('sei', 'bset', 'bclr'), (hex(pc), op)
        callee = (function(target(pc))
                  if op in ('call', 'rcall') and target(pc) != pc + size else 0)
        return cost(op) + callee

    result = bounded(instructions(start), weight, cuts)
    routines[img.labels.get(start, hex(start))] = result
    return result


bounds = {name: function(img.find(f'ProbeTrace::{name}('))
          for name in ('beginFit', 'advanceFit')}
assert len(fit_mask_sites) == 7
assert set(source_cuts) <= set(used_cuts), 'a reviewed source edge was not used'
witnesses = [
    dict(feedback=hex(source), target=hex(destination), maximum_taken=limit,
         source_review=source_cuts.get((source, destination)),
         instructions=[(hex(pc), img.code[pc]) for pc in sorted(img.code)
                       if max(0, destination - 10) <= pc <= source])
    for (source, destination), limit in sorted(used_cuts.items())
]
result = {
    'complete': True,
    'conditional_only': True,
    'release_proof': False,
    'board': args.board,
    'worker_head': SOURCE_HEAD,
    'target_head': TARGET_HEAD,
    'tested_merge': TESTED_MERGE,
    'canonical_run_id': CANONICAL_RUN,
    'canonical_artifact_id': CANONICAL_ARTIFACT,
    'canonical_artifact_sha256': CANONICAL_SHA,
    'source_header_sha256': HEADER_SHA,
    'interpreter_sha256': INTERPRETER_SHA,
    'library_contract_sha256': CONTRACT_SHA,
    'input_sha256': EXPECTED[args.board],
    'own_cycle_bounds': bounds,
    'used_feedback_witnesses': witnesses,
    'routines': routines,
    'avr_stack_pointer_cli_sites': sorted(fit_mask_sites),
    'fit_mask_and_admission_allowance_cycles': 5,
    'assumptions': [
        'The source capture is sealed and has at most 24 points. Its phase and index are valid.',
        'Finite-operand/normalization and loop-count contracts inherited from the pinned AVR soft-float review.',
        'Interrupt demand, peripheral wait, callers and other foreground work are excluded.',
    ],
}
args.out.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'board': args.board, 'own_cycle_bounds': bounds}))
