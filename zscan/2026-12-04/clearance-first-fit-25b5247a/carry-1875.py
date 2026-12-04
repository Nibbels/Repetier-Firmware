#!/usr/bin/env python3
"""Conditional exact-image Timer1 prefix and own-cycle bounds after scan movement."""
import argparse
import hashlib
import importlib.util
import json
import sys
import zipfile
from functools import lru_cache
from pathlib import Path

CANONICAL = '339197f33cfa1cbe54f968a8f95465b0ec133742e205a505c0266995e9a0ca7e'
INTEGRATION = '25b5247a677c3649e54c19c59614cefd7b705c80'
BOARD_NAMES = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
MASK_STATE = {
    # These SRAM offsets are pinned to this artifact and reviewed from DWARF,
    # symbols, and the actual instruction loads in each image.
    'stepperWait': (0, 1, 2, 3),
    'PrintLine::queue': (0x8b8, 0x8b9, 0x8bc),
    'PrintLine::direct': (0x5c,),
    'Printer::zMotion': tuple(range(0xc, 0x14)),
    'Printer::extrusionOutput': (2, 3),
    'Printer::blockAll': (0,),
}
USES_ONE = set('adc add and andi asr bld bst clr com cp cpc cpi dec eor in inc ldi lsl lsr mov movw neg nop or ori out rol ror sbc sbci ser sub subi swap tst cli sei clc sec clt set bset bclr'.split())
USES_TWO = set('rjmp ld ldd lds st std sts push pop sbi cbi adiw sbiw mul muls mulsu fmul fmuls fmulsu'.split())


def import_path(package, file):
    spec = importlib.util.spec_from_file_location(package, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cost(op):
    if op in ('call', 'ret', 'reti'):
        return 5
    if op == 'rcall':
        return 4
    if op in ('cpse', 'sbrc', 'sbrs', 'sbic', 'sbis', 'jmp', 'lpm', 'elpm'):
        return 3
    if op.startswith('br') or op in USES_TWO:
        return 2
    assert op in USES_ONE, ('unsupported cycle cost', op)
    return 1


def diagnostic(img, constants, allow_remainder, prefix_only=False):
    """Bound a no-motion, healthy entry with arbitrary 16-bit delay carry."""

    entry = img.symbols['__vector_17']
    known = {img.addr(symbol) + offset: 0
             for symbol, offsets in MASK_STATE.items() for offset in offsets}
    # Normal Timer0, only overflow and heater Compare B interrupts enabled.
    # No armed heater expiry witness in this steady, healthy timing case.
    known[0x6e] = 5
    if allow_remainder:
        for index in (0, 1):
            del known[img.addr('stepperWait') + index]
    # Recognize the linked high/low commit of the temporary OCR1A=61000.
    patterns = []
    for pc in range(entry, entry+680, 2):
        ins = [img.code.get(pc+offset) for offset in (0, 2, 4, 8)]
        if any(item is None for item in ins):
            continue
        a, b, hi, lo = ins
        if a[1] == b[1] == 'ldi' and a[2][1].lower() == '0x48' and b[2][1].lower() == '0xee' and \
                hi[1:3] == ('sts', ('0x0089',b[2][0])) and lo[1:3] == ('sts', ('0x0088',a[2][0])):
            patterns.append(pc+8)
    assert len(patterns) == 1, (img.symbols['__vector_17'], patterns)
    top_commit, = patterns
    nested_sites = set()
    seen_top = False
    mask_sites, reads, writes = set(), set(), set()
    visiting = set()

    def dest(pc, size, op, args):
        return pc + size + int(args[0][1:]) if op.startswith('br') or op in ('rjmp','rcall') else int(args[0],0)

    @lru_cache(None)
    def walk(pc, returns, rv, fv, stack, memory):
        state = (pc, returns, rv, fv, stack, memory)
        assert state not in visiting, ('unbounded cycle', hex(pc))
        visiting.add(state)
        size, op, args, comment = img.code[pc]
        after = pc + size
        cells = dict(memory)
        taken = constants.branch(op, ', '.join(args), rv, fv)
        old_regs = dict(rv)
        rv, fv, stack = constants.transfer(op, ', '.join(args), rv, fv, stack)
        nonlocal seen_top
        if pc == top_commit:
            seen_top = True
            if prefix_only:
                visiting.remove(state)
                return cost(op)
        assert op not in ('icall','eicall','ijmp','eijmp'), (hex(pc),op)
        if op == 'sei':
            assert allow_remainder and not prefix_only
            assert [(img.code[pc+i][0],img.code[pc+i][1]) for i in (0,2,4,6)] == [(2,'sei'),(2,'nop'),(2,'nop'),(2,'cli')]
            nested_sites.add(pc)
        if op == 'lds':
            address = int(args[1],0)
            if address in cells:
                value = cells[address]
                if value is not None:
                    reads.add((hex(pc),hex(address),value,comment))
                    r = dict(rv)
                    r[int(args[0][1:])] = value
                    rv = tuple(sorted(r.items()))
        if op == 'sts' and int(args[0],0) in cells:
            address = int(args[0],0)
            value = old_regs.get(int(args[1][1:]))
            writes.add((hex(pc),hex(address),value,comment))
            cells[address] = value
        assert op not in ('st','std'), (hex(pc),'unreviewed indirect store')
        if op == 'in' and args[1] == '0x18':
            # No enabled heater lease expiry flag on entry. Expiry is a
            # terminal outcome and ceases to be a healthy periodic service.
            r = dict(rv)
            r[int(args[0][1:])] = 0
            rv = tuple(sorted(r.items()))
        if op == 'out' and args[0] == '0x3f':
            mask_sites.add(hex(pc))
        memory = tuple(sorted(cells.items()))
        if op in ('call','rcall'):
            callee = dest(pc,size,op,args)
            assert callee != after and after not in returns
            children = [(callee,returns+(after,),stack)]
        elif op == 'ret':
            assert returns
            children = [(returns[-1],returns[:-1],stack)]
        elif op == 'reti':
            assert not returns and not stack
            children = []
        elif op in ('jmp','rjmp'):
            children = [(dest(pc,size,op,args),returns,stack)]
        elif op.startswith('br') or op in ('cpse','sbrc','sbrs','sbic','sbis'):
            alt = (dest(pc,size,op,args) if op.startswith('br')
                   else after+img.code[after][0])
            children = []
            if taken is not True:
                children.append((after,returns,stack))
            if taken is not False:
                children.append((alt,returns,stack))
        else:
            children = [(after,returns,stack)]
        result = cost(op) + max((walk(next_pc,next_ret,rv,fv,next_stack,memory)
                                 for next_pc,next_ret,next_stack in children), default=0)
        visiting.remove(state)
        return result

    bound = walk(entry, (), (), (), (), tuple(sorted(known.items())))
    assert seen_top
    assert len(nested_sites) <= 1
    return {'timer1_own_body_upper_cycles': bound, 'cfg_states': walk.cache_info().currsize,
            'temporary_top_write': hex(top_commit),
            'nested_instruction_sites': sorted(hex(pc) for pc in nested_sites),
            'known_loads': sorted(reads), 'tracked_stores': sorted(writes,key=repr),
            'sreg_restore_sites': sorted(mask_sites)}


def main():
    if not __debug__:
        raise SystemExit('Run with assertions enabled.')
    sys.setrecursionlimit(20_000)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    canonical_hash = hashlib.sha256(args.archive.read_bytes()).hexdigest()
    sy = args.repo/'tools/avr-motion-diagnostics/linked_motion.py'
    module = import_path('linked_motion', sy)
    constants = import_path('avr_constant', args.repo/'tools/task0034/avr_constant.py')
    with zipfile.ZipFile(args.archive) as z:
        tested_merge = json.loads(z.read('summary.json'))['sha']
        assert tested_merge == INTEGRATION, tested_merge
        if canonical_hash != CANONICAL:
            selection = Path(__file__).with_name('ci-inputs.json').read_bytes()
            assert hashlib.sha256(selection).hexdigest() == '9deeec05a1e502536db29202eaa4eeafef4953e8d9c08fa29ce63d57c3987d0b'
            for board, row in json.loads(selection)['boards'].items():
                for member, expected in row['members'].items():
                    assert hashlib.sha256(z.read(f'{board}/{member}')).hexdigest() == expected
    boards = {}
    for board in BOARD_NAMES:
        image=module.Image(args.archive,board)
        boards[board]={
            'idle': diagnostic(image,constants,False),
            'temp_write_prefix': diagnostic(image,constants,True,True),
            'with_carry': diagnostic(image,constants,True),
        }
    result = {'tested_merge':tested_merge,'canonical_archive_sha256':CANONICAL,
              'conditional_only':True,'release_proof':False,'boards':boards}
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print({b: {k:v['timer1_own_body_upper_cycles'] for k,v in row.items()} for b,row in boards.items()})


if __name__ == '__main__':
    main()
