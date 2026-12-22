"""Finite two-heater cut, linked code and stack diagnostics for RF2000 single.

The diagnostic reuses the two RF2000 heater outputs. X44 remains an
accessory only on Single. Do not copy a board's review or P0 gate status.
"""
from pathlib import Path
import runpy
import sys
import json
from zipfile import ZipFile
from unittest.mock import patch

D = Path(__file__).parent.resolve()
PAIR = runpy.run_path(str(D/'task0032-single.py'))
CFG = D/'task0034'
sys.path.insert(0,str(CFG))


def service(z, harness, board, row, code, fg, irq, masks, tables, ins):
    """Same EECR sensitivity and E admission assumptions as the four-board report."""
    from lease_response_bound import compose
    sys.path.insert(0,str(D/'task0032'))
    import advance_service as advance
    eecr = runpy.run_path(str(harness/'tools/task0032-eecr.py'))
    pending = runpy.run_path(str(harness/'tools/task0032-p0-pending.py'))
    pending['cut']['PINS'][PAIR['SINGLE']] = ('PB4','PE2')
    q = json.loads(z.read('task0032/irq-cpu.json'))['boards'][board]
    serial = json.loads(z.read('task0032/linked-transport.json'))['boards'][board]
    assert serial['elf_sha256'] == q['17']['conditionalOwnCpuBudget']['elfSha256'] == row['hashes']['build/Repetier.ino.elf']
    row['interrupts'] = q
    row['conditionalLeaseResponse'] = compose(row)
    baseline = json.loads(json.dumps(row))
    writes = eecr['sites'](baseline,code)
    assert len(writes)==5
    for pc in writes:
        try:
            eecr['sites'](baseline,code[:pc]+b'\0\0'+code[pc+2:])
        except AssertionError:
            continue
        raise AssertionError(('accepted wrong EECR opcode',board,pc))
    analyze = masks['analyze']
    def reprice(ops,labels,contexts,cost,terminal,source):
        assert writes.keys() <= {s[0][0] for c in contexts.values() for s in c['graph']}
        marked = ops.copy()
        for pc, op in writes.items():
            n,m,arg = ops[pc]
            assert m == op and n == 2
            marked[pc] = (n,eecr['Charged'](op),arg)
        def price(op):
            return cost(op) + 4*isinstance(op,eecr['Charged'])
        return analyze(marked,labels,contexts,price,terminal,source)
    with patch.dict(masks['inventory'].__globals__, analyze=reprice):
        new = masks['inventory'](z,board,fg,irq)
    old = row['foregroundMask']
    for k in ('contexts','states','closedMaskedCallees','maskedContexts','unresolvedContexts',
              'changedReturnIContexts','terminalHeaterOffContexts','terminalHeaterOffProof','explicitSystemRegisterSites'):
        assert old[k] == new[k]
    assert (old['maxInFlightInstructionCycles'],new['maxInFlightInstructionCycles']) == (5,6)
    curve = 'maxForegroundClocksByOpenInstructionCount'
    assert old['cumulativeForeground'][curve] == new['cumulativeForeground'][curve]
    assert len(new['cumulativeForeground'][curve]) == 64
    pending['check'](board,baseline,q,serial,code,pending['cut']['cut_symbols'](z.read(board+'/build/Repetier.ino.elf'),2))
    ranges = [[pc+ins[pc][0],pc+ins[pc][0]+2*len(values)] for pc,values in sorted(tables.items())]
    paths,minimum = advance.linked_compare_paths(z.read(board+'/disassembly.txt').decode(),ranges)
    assert minimum == 97 and max(p['readThroughClearUpperCycles'] for p in paths) < 64
    assert advance.review_elapsed_arrival_source(z,board+'/build/sketch/')['reviewed']
    retained, = (p['retainedTarget'] for p in paths if 'retainedTarget' in p)
    admission = advance.pending_admission_upper(q,new)['pendingToSelectionUpperCycles']
    assert admission == advance.pending_admission_upper(q,old)['pendingToSelectionUpperCycles']+3
    response = admission+q['21']['ownCpuBodyCycles']+advance.ENTRY
    assert retained['readThroughEnableUpperCycles']+response < 255*64
    bounds = runpy.run_path(str(D/'task0032-single-debt.py'))
    assert response == bounds['RESPONSE'][board]
    timer = runpy.run_path(str(D/'task0032-single-timer.py'))
    timer['verify'](z,harness/'tools',board,irq,q,new)
    print('DEBT', board, bounds['pause_family'](board), flush=True)
    print('MIXED', board, bounds['mixed_family'](board), flush=True)
    print('SERVICE',board,'response',response,'EECR',len(writes),
          'compareToLastLow',compose(dict(row,foregroundMask=new))['fromCompareEqualityCycles'],
          'releaseProof=False',flush=True)


def rearm(harness, board, row, elf, code, progress):
    # The shorter Single PWM handler reaches the zero block with a
    # direct BREQ. The X44 image needs the long BRNE/RJMP form.
    audit = vars(PAIR['adapted'](harness/'tools/task0032-p0-rearm.py',
                 "if name == 'RF1000':", "if name in ('RF1000', 'RF2000-Single'):",
                 'single_rearm'))
    audit['cut']['PINS'][PAIR['SINGLE']] = ('PB4','PE2')
    owners = audit['owners'](elf, 2)
    data = dict(row, progressGrantDiagnostic=progress)
    highs, grant, mutations = audit['check'](code, board, data, owners)
    for label, (pc, word) in mutations.items():
        assert audit['word'](code, pc) != word
        mutant = code.copy()
        mutant[pc:pc+2] = word.to_bytes(2, 'little')
        try:
            audit['check'](mutant, board, data, owners)
        except AssertionError:
            continue
        raise AssertionError(('accepted rearm', board, label))
    print('REARM', board, 'excluded HIGH', list(map(hex, highs)), 'excluded grant',
          hex(grant), 'mutations rejected', len(mutations), 'releaseProof=False', flush=True)


def analyze(archive, harness, board, *review):
    assert board in PAIR['BOARDS']
    import subprocess
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=harness,text=True).strip() == '0e71ea8a15103c89ce9c47b9260db9541e0947a2'
    assert not subprocess.check_output(['git','status','--porcelain'],cwd=harness)
    cut = runpy.run_path(str(harness/'tools/task0032-p0-cut.py'))
    cut['PINS']['RF2000-Single'] = ('PB4','PE2')
    config = runpy.run_path(str(CFG/'global-a73-evidence.py'))['generate']
    with patch.dict(config.__globals__, BOARDS=PAIR['BOARDS']):
        report = config(archive, PAIR['digest'](archive), PAIR['BASE'])
    row = report['boards'][board]
    assert row['hashes']['build/Repetier.ino.hex'] == PAIR['EXPECTED'][board]
    # Only the optional PORTH heater is absent. Leave the X44 accessory
    # vs. cooler branches unchanged. No PH6 on a one-tool RF2000.
    spec = 'board not in ("RF2000-X44","RF2000-Single")'
    lease = (CFG/'lease_gpio_latency.py').read_text()
    assert lease.count('board!="RF2000-X44"') == lease.count('board != "RF2000-X44"') == 1
    env = {}
    exec(compile(lease.replace('board!="RF2000-X44"',spec).replace('board != "RF2000-X44"',spec),
                 str(CFG/'lease_gpio_latency.py'),'exec'),env)
    reset = PAIR['adapted'](CFG/'terminal_reset_proof.py', 'board!="RF2000-X44"', spec, 'terminal_reset_proof')
    with patch.dict(sys.modules, terminal_reset_proof=reset):
        masks = runpy.run_path(str(CFG/'foreground-irq-masks.py'))
    context = runpy.run_path(str(CFG/'contextual-stack-diagnostic.py'))
    fg = context['fg']
    startup = runpy.run_path(str(CFG/'startup-stack.py'))
    switches = runpy.run_path(str(CFG/'switch-table-guards.py'))
    irq = runpy.run_path(str(CFG/'irq-mask-cfg.py'))
    grants = runpy.run_path(str(CFG/'progress-grant-bound.py'))
    with ZipFile(archive) as z:
        elf = z.read(board+'/build/Repetier.ino.elf')
        image = startup['elf_text'](elf)
        listing = z.read(board+'/disassembly.txt').decode()
        symbols = z.read(board+'/symbols.txt').decode()
        startup['verify'](board,image,listing,symbols,fg)
        ins, tables, labels = fg.decode_linked(listing,board,image)
        validated = switches['prove_tables'](ins,tables,labels,fg.target)
        print(board, 'verified tables',len(validated['tables']), flush=True)
        row['leaseGpio'] = env['gpio_latency'](board,ins,labels,fg.target,require_priority_fallback=True)
        terminal = reset.verify(board,ins,labels,symbols,fg.target,irq['cost'])
        row['foregroundMask'] = dict(terminalHeaterOffProof=terminal)
        code = cut['flash'](z,board,row)
        owners = cut['cut_symbols'](elf,2)
        result, end, masked, sites = cut['check'](code,board,row,owners)
        origins = (owners['failHeaterLease'][0],int(row['leaseGpio']['priorityFallback']['21']['flagReadSite'],16)+12)
        # Both swapped-owner and NOP mutations are needed at each leaf.
        tests = [(pc,False) for pc in sorted(sites)] + [(pc,True) for pc in origins]
        for pc, swap in tests:
            mutant = code.copy()
            if swap:
                mutant[pc+4:pc+6],mutant[pc+8:pc+10] = code[pc+8:pc+10],code[pc+4:pc+6]
            else:
                mutant[pc:pc+2] = bytes(2)
            try:
                cut['check'](mutant,board,row,owners)
            except AssertionError:
                continue
            raise AssertionError(('missed mutation', board,pc))
        print(board,'cut',result,'terminal',end,'outputs',terminal['entryToAllOutputsSetCycles'],
              'masked',masked,'mutations rejected',len(tests),flush=True)
        m = masks['inventory'](z,board,fg,irq)
        assert m['terminalHeaterOffProof']==terminal and m['terminalHeaterOffContexts']
        progress = grants['verify'](ins,labels,fg.target,irq['cost'],m)
        print(board,'progress', {k:v for k,v in progress.items() if k.endswith('Cycles')}, flush=True)
        row['foregroundMask'] = m
        rearm(harness, board, row, elf, code, progress)
        service(z,harness,board,row,code,fg,irq,masks,tables,ins)
        if review:
            reference, tools = review
            owners = runpy.run_path(str(D/'task0032-single-owners.py'))
            owners['review'](reference, tools, PAIR, z, board, row, image, symbols, ins, labels,
                             tables, fg.target, progress, context['owner_fingerprint'](z, board+'/'))
        data = row['interrupts']
        assert data['17']['conditionalOwnCpuBudget']['elfSha256'] == row['hashes']['build/Repetier.ino.elf']
        nested = data['17']['stackBytesIncludingPc'] + max(d['stackBytesIncludingPc'] for v,d in data.items() if v!='17')
        foreground = context['inventory'](z,board,False,False)['diagnosticBytes']
        print(board,'conditional stack',foreground,nested,'remaining',row['staticFree']-foreground-nested,
              'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (4,6):
        raise SystemExit(__doc__)
    analyze(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3], *map(Path,sys.argv[4:]))
