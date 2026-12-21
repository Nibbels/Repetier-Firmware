"""Path-specific stack on #2977 and #2979. Pass PROBE_ROOT and CANONICAL_ZIP.

Reuse A73 local frames, source guards and the linked table proof. Recompute
caller prefixes by forward propagation, separate serial and panel contexts,
and check stack deltas to each indirect target. Paths need not be feasible.
Assume the A73 application ABI, three-byte PC, EIND=0, intact memory and
returns, guard ownership, no aliased writes and its conditional IRQ bound.
No release decision, global stack proof, bootloader or electrical claim.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

ARCHIVES = {
    '2ea7914b817afb25c22cbf0f65a5710eb5c69aea96fc82b444815b492f253c44': 'f3eb2e0e0b90f65de5eb040e3f81317a1f583374',
    '603e8777ccf658782f001115544146e39b1a86b62dc7db5257ced113befa94e8': '59885aba669f4b4db54c445fd3282ee34936eda3',
}
STOP = 'Commands::emergencyStop()'
PREVIEW = 'GCodeInput::serviceEmergencyInput()'


def prefixes(frame, report, ctx):
    """Propagate from main, counting suspended caller bytes before each frame."""
    names = {int(f['address'],16):f['name'] for f in frame['frames']}
    local = {int(f['address'],16):f['localPeakBytes'] for f in frame['frames']}
    assert report['completionOwnerWithoutExtraPruning']
    assert not report['phaseHypothesesApplied'] and not report['reviewedLifetimeCallers']
    guards = [p for p,_ in ctx['GUARDS'][:4]]
    outgoing = defaultdict(list)
    for edge in frame['calls']:
        a,b = int(edge['caller'],16), int(edge['callee'],16)
        for site in edge['sites']:
            outgoing[a].append((b,site['callerBytes']))
    first = (int(frame['main'],16),0,0)
    todo, seen = [first], set()
    edges, indegree, blocked = defaultdict(list), Counter(), Counter()
    while todo:
        node = todo.pop()
        if node in seen:
            continue
        seen.add(node)
        a,bits,depth = node
        for b,cost in outgoing[a]:
            name = names[b]
            mask = sum(1<<i for i,p in enumerate(guards) if name.startswith(p))
            parse = name.startswith('UIDisplay::parse(')
            if bits & ctx['HOMING_MASK'] and mask == 2:
                blocked['homing excludes scan dispatch'] += 1
            elif bits & mask:
                blocked[guards[mask.bit_length()-1]] += 1
            elif parse and depth == 2:
                blocked['LCD parse depth'] += 1
            else:
                if ctx['homing_owner'](name):
                    mask |= ctx['HOMING_MASK'] | 1
                child = (b, bits | mask, depth + parse)
                edges[node].append((child,cost))
                indegree[child] += 1
                todo.append(child)
    assert len(seen)==report['contextStates'] and dict(blocked)==report['prunedContextEdges']
    # Kahn traversal counts parallel call sites. Tail entries already share the
    # caller's return address or have zero cost in the split LCD inventory.
    todo = [first]
    best, prefix = {first:0}, {}
    total = 0
    while todo:
        node = todo.pop()
        total += 1
        a = node[0]
        prefix[a] = max(prefix.get(a,0),best[node])
        for child,cost in edges[node]:
            best[child] = max(best.get(child,0),best[node]+cost)
            indegree[child] -= 1
            if not indegree[child]:
                todo.append(child)
    assert total == len(seen) and set(prefix)==set(names)
    assert max(prefix[a]+local[a] for a in prefix)==report['diagnosticBytes']
    return names, local, prefix


def switch_stack(trace, tables, proof, prefix):
    resolved = {int(t['dispatch'],16):[int(x,16) for x in t['targets']] for t in proof['tables']}
    assert tables.keys()==resolved.keys()
    owners = Counter()
    peak,peak_root = 0,None
    for root, cfg in trace.items():
        edges = cfg['edges']
        for state, children in edges.items():
            pc,depth = state[:2]
            if pc not in tables:
                continue
            owners[pc] += 1
            assert len(tables[pc]) == len(resolved[pc])
            assert children == {(dest,*state[1:]) for dest in tables[pc]}
            for raw, final in zip(tables[pc],resolved[pc]):
                if raw != final:
                    assert edges[(raw,*state[1:])] == {(final,*state[1:])}
                assert (final,*state[1:]) in edges
            if prefix[root]+depth > peak:
                peak,peak_root = prefix[root]+depth,root
    assert owners.keys()==tables.keys() and len(owners)==13 and sum(map(len,tables.values()))==269
    return sum(owners.values()),peak,peak_root


def reset_stack(trace, names, local, prefix, mask, code):
    stop, = [a for a,n in names.items() if n==STOP]
    ui, = [a for a,n in names.items() if n.startswith('UIDisplay::executeAction(')]
    serial, = [a for a,n in names.items() if '::resetFromSerial()' in n]
    preview, = [a for a,n in names.items() if n==PREVIEW]
    p = mask['terminalHeaterOffProof']
    loop, restart = p['loop'],p['restart']
    expected = {(STOP+'+0x0',0), (STOP+'+0x0',1), (names[ui]+'+0x0',1)}
    assert Counter((c['function'],c['entryI']) for c in mask['terminalHeaterOffContexts']) == Counter(expected)
    assert all(c['sites']==[hex(loop),hex(restart)] for c in mask['terminalHeaterOffContexts'])
    # Two aliases of the serial CALL, one UI CALL and a UI tail JMP.
    calls = [(root,s[0],s[1]) for root,cfg in trace.items() for s,dest in cfg['calls'].items()
             if dest==stop]
    assert len(calls)==3 and {root for root,_,_ in calls}=={serial,preview,ui}
    assert {(site,size) for root,site,size in calls if root!=ui}=={(serial+14,4)}
    assert {root for root,cfg in trace.items() if any(s[0]==restart for s in cfg['edges'])}=={stop,ui}
    assert local[stop]==6 and local[p['leaf']]==local[p['machineLeaf']]==3
    for root in (stop,ui):
        cfg = trace[root]
        for pc in (stop, p['cutCall'],p['machineCutCall'],loop,restart,p['normalReturn']):
            state, = [s for s in cfg['edges'] if s[0]==pc]
            assert state[1]==3
            if pc==restart:
                assert not cfg['edges'][state]
            elif pc in (p['cutCall'],p['machineCutCall']):
                assert cfg['calls'][state]==(p['leaf'] if pc==p['cutCall'] else p['machineLeaf'])
    # EICALL to vector 0 adds three bytes. JMP and the straight CRT prefix
    # have no stack traffic before the known SPH/SPL pair resets the stack.
    assert code[restart-4:restart+4] == bytes.fromhex('f0e0 e0e0 1995 ffcf')
    assert code[:2]==bytes.fromhex('0c94')
    start = int.from_bytes(code[2:4],'little')*2
    assert code[start:start+12]==bytes.fromhex('1124 1fbe cfef d1e2 debf cdbf')
    base = {root:prefix[root]+size for root,_,size in calls}
    assert max(base.values())==prefix[stop]
    return tuple(base[root]+3+3 for root in (serial,preview,ui))+(prefix[ui]+3+3,)


def board(z, name, row, helpers):
    ctx, fg = helpers.CTX, helpers.FG
    records = []
    original = fg.inventory
    def capture(*args, **kw):
        assert kw==dict(split_lcd_row_tail=True)
        records.append(original(*args, **kw))
        return records[-1]
    with patch.object(fg,'inventory',capture):
        assert ctx['inventory'](z,name,False,False)==row['foreground']
    frame, = records
    trace = {}
    raw = original(z,name,True,trace)
    assert not raw['errors']
    names,local,prefix = prefixes(frame,row['foreground'],ctx)
    elf = z.read(name+'/build/Repetier.ino.elf')
    symbols = z.read(name+'/symbols.txt').decode()
    assert helpers.sram(elf,symbols) == row['staticFree']
    code = helpers.CRT['elf_text'](elf)
    listing = z.read(name+'/disassembly.txt').decode()
    ins,tables,labels = fg.decode_linked(listing,name,code)
    proof = helpers.SWITCH['prove_tables'](ins,tables,labels,fg.target)
    assert helpers.CRT['verify'](name,code,listing,symbols,fg)==row['crt']
    # Traversal with unsplit LCD tails records every local transition. Cross-check
    # the projection against the split foreground inventory at relevant frames.
    roots = {a for a,r in trace.items() if any(s[0] in tables for s in r['edges'])}
    roots.update(a for a,n in names.items() if n.startswith((STOP,PREVIEW,'UIDisplay::executeAction('))
                 or '::resetFromSerial()' in n)
    def projection(f):
        return ([r for r in f['frames'] if int(r['address'],16) in roots],
                sorted((e['caller'],e['callee'],str(e['sites'])) for e in f['calls']
                       if int(e['caller'],16) in roots))
    assert projection(raw) == projection(frame)
    switches = switch_stack(trace,tables,proof,prefix)
    mask = row['foregroundMask']
    terminal = reset_stack(trace,names,local,prefix,mask,code)
    peak = max(*terminal,switches[1],row['crt']['preMainStackBytes'])
    left = row['staticFree'] - peak - row['conditionalInterruptBytes']
    assert left >= row['conditionalFreeBytes'] > 0
    # Both maxima branch from the same amount of suspended caller storage
    # at manageTemperatures. This is a path comparison, no extra pruning.
    witness = row['foreground']['witness']
    idx, = [i for i,f in enumerate(witness) if f['function']=='Extruder::manageTemperatures()']
    common = sum(f['bytes'] for f in witness[:idx+1])
    manage, = [a for a,n in names.items() if n==witness[idx]['function']]
    record, = [a for a,n in names.items() if n.startswith('ThermalEmergency::ReportCursor<')
               and '::recordLine(' in n]
    assert names[switches[2]].startswith('ThermalEmergency::ReportLine::cause(')
    assert prefix[manage]+witness[idx]['bytes']==common==prefix[record]
    assert prefix[switches[2]]==common+9 and switches[1]==common+12
    for a,b,n in ((manage,record,witness[idx]['bytes']),(record,switches[2],9)):
        assert any(dest==b and s[1]==n for s,dest in trace[a]['calls'].items())
    assert sum(f['bytes'] for f in witness[idx+1:])==100
    assert row['foreground']['diagnosticBytes']==common+100

    controls(trace,names,local,prefix,mask,code,tables,proof)
    print(name,'reset',terminal,'switch',switches[:2],'common',common,
          'with full IRQ reserve',left,'8 controls rejected, releaseProof=False',flush=True)


def controls(trace,names,local,prefix,mask,code,tables,proof):
    def reject(check,*args):
        try:
            check(*args)
        except AssertionError:
            return
        raise AssertionError('mutation accepted')
    def reset(t=trace, l=local, c=code):
        reject(reset_stack,t,names,l,prefix,mask,c)
    p = mask['terminalHeaterOffProof']
    start = int.from_bytes(code[2:4],'little')*2
    for pos in (p['restart']-4,p['restart'],start+10):
        reset(c=code[:pos]+bytes(2)+code[pos+2:])
    stop, = [a for a,n in names.items() if n==STOP]
    reset(l={**local,stop:3})  # missing the EICALL return PC
    preview, = [a for a,n in names.items() if n==PREVIEW]
    cfg = trace[preview]
    missing = {s:b for s,b in cfg['calls'].items() if b!=stop}
    reset(t={**trace,preview:{**cfg,'calls':missing}})
    ui, = [a for a,n in names.items() if n.startswith('UIDisplay::executeAction(')]
    cfg = trace[ui]
    edges = dict(cfg['edges'])
    restart, = [s for s in edges if s[0]==p['restart']]
    edges[restart] = {(restart[0]+2,*restart[1:])}
    reset(t={**trace,ui:{**cfg,'edges':edges}})
    del edges[restart]
    edges[(restart[0],restart[1]+3,*restart[2:])] = set()
    reset(t={**trace,ui:{**cfg,'edges':edges}})
    a,s = next((a,s) for a,r in trace.items() for s in r['edges'] if s[0] in tables)
    cfg = trace[a]
    edges = dict(cfg['edges'])
    edges[s] = {(t,d+3,y,pair) for t,d,y,pair in edges[s]}
    reject(switch_stack,{**trace,a:{**cfg,'edges':edges}},tables,proof,prefix)


def main(probe,path):
    commit=ARCHIVES[sha256(path.read_bytes()).hexdigest()]
    sys.path.insert(0,str(probe/'tools/task0032'))
    import stack_2929 as helpers
    with ZipFile(path) as z:
        a = json.loads(z.read('a73-linked.json'))
        assert a['merge']==commit and a['releaseProof'] is False and not a['archiveFailures']
        assert set(a['boards'])==set(helpers.BOARDS)
        for name,row in a['boards'].items():
            board(z,name,row,helpers)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    main(*map(Path,sys.argv[1:]))
