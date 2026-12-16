"""Additional foreground envelope, retaining the original A73 report.

Usage: python3 heater_rx.py CANONICAL.zip REPOSITORY/tools/task0034 [BOARD]
Requires NetworkX and Python 3.10+. Evidence is locked to #2929 attempt 2.
Covers normal operation on an intact AVR CPU, ABI, clocks and valid
memory aliases, under all A73 and conditionalTimer3SnapshotRefinement
premises. No claim for startup, terminal waits or arbitrary traffic.

The RX envelope starts at the *first* visible RXC with no pending older
byte/service. RX remains enabled and pending until chosen. No intersection
with T1, COMPA, COMPB, TOV0 or another RX handler. Allow one non-nesting
lower-priority TX or Timer3 handler already selected or active, including
entry. The 1280-clock reference assumes two full 8N1 frames at exactly
250 kbaud after visibility. This is a conditional first-read inequality,
not a continuous-stream, software-buffer, fault or hardware guarantee.
"""
import bisect
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from zipfile import ZipFile
import networkx as nx

SHA = '5d4b3a188efc128fde2696e277eb536787b5f308'
ZIP = '85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d'
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')


def module(name):
    spec=importlib.util.spec_from_file_location(name,tools/(name+'.py'))
    out=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(out)
    return out


def graph(z,board,base):
    trace={}
    frame=fg.inventory(z,board,True,trace)
    assert not frame['errors']
    ins,_,labels=fg.decode_linked(z.read(board+'/disassembly.txt').decode(),board)
    contexts=mask.discover(ins,trace,int(frame['main'],16),irq.WRITES,irq.NO_WRITE)
    term=mask.verify_terminal_reset(board,ins,labels,z.read(board+'/symbols.txt').decode(),fg.target,irq.cost)
    assert term==base['terminalHeaterOffProof']
    pc=sorted(labels)
    closed={}
    bounds={(r['function'],r['entryI']):r['fullyMaskedAcyclicCalleeCycles']
            for r in base['rows'] if r['fullyMaskedAcyclicCalleeCycles'] is not None}
    for key,v in contexts.items():
        v['graph'],_=mask.classify_graph(v['graph'],v['calls'],v['entry'],term)
        start=pc[bisect.bisect_right(pc,key[0])-1]
        name=labels[start]+'+'+hex(key[0]-start)
        if (name,key[1]) in bounds:
            closed[key]=bounds[name,key[1]]
    assert len(closed)==len(bounds)==base['closedMaskedCallees']
    assert len(contexts)==base['contexts']
    return ins,labels,contexts,closed


def lease_bound(ins,labels,ctx,closed,symbols,channels):
    """Charge only the masked *group*, never cheaper isolated calls."""
    def symbol(part,size):
        fields,=[s.split() for s in symbols.splitlines() if part in s]
        assert int(fields[1],16)>=size and fields[2].lower()=='b'
        return int(fields[0],16)-0x800000
    duty=symbol('requestedDuty',channels+2)
    sample=symbol('heaterSampleState',channels)
    progress=symbol('heaterGrantProgress',1)
    latch=symbol('heaterLeaseFailed',1)
    cells=[duty+i for i in range(channels)]+[sample+i for i in range(channels)]+[progress,latch]
    assert len(set(cells))==len(cells) and min(cells)>=0x200

    def find(part):
        k,=[k for k in closed if part in labels.get(k[0],'')]
        assert k[1]==0
        return k
    fail=find('::failHeaterLease()')
    check=find('::checkHeaterLeases()')
    one=find('revokeHeaterLocked(unsigned char)')
    group=find('HAL::revokeAllHeaters()')
    wrapper=find('Printer::revokeHeaterOutputsLocked()')

    def op(pc):
        _,verb,args=ins[pc]
        args=args.partition(';')[0].strip()
        def canon(s):
            s=s.strip()
            return int(s,0) if s.startswith('0x') else s
        return (verb,*(canon(s) for s in args.split(','))) if args else (verb,)

    def paths(key):
        # Exhaust the exact A73 acyclic context, including all skip paths.
        context=ctx[key]
        graph=context['graph']
        todo=[(context['entry'],[],[],0)]
        result=[]
        while todo:
            state,pcs,calls,total=todo.pop()
            pc=state[0][0]
            assert not state[1] and pc not in pcs and len(result)<1000
            child=context['calls'].get(state)
            if child:
                calls=calls+[(len(pcs),child)]
                total+=closed[child]
            total+=irq.cost(ins[pc][1])
            pcs=pcs+[pc]
            if op(pc)==('ret',):
                assert not list(graph.successors(state))
                result.append((pcs,[op(p) for p in pcs],calls,total))
            else:
                edges=list(graph.successors(state))
                assert edges
                todo.extend((nxt,pcs,calls,total) for nxt in edges)
        assert max(row[-1] for row in result)==closed[key]
        return result

    # Nonzero latch survives all GPIO and shutdown writes. r1 is ABI zero.
    (_,ops,calls,_),=paths(fail)
    assert not calls and ops[:3]==[('ldi','r24',1),('sts',latch,'r24'),('sts',progress,'r1')]
    tail=[('ldi','r30',duty&255),('ldi','r31',duty>>8),('st','Z','r1')]
    tail+=[('std',f'Z+{i}','r1') for i in range(1,channels)]+[('sts',0x71,'r1'),('ret',)]
    assert ops[-len(tail):]==tail
    gpio=[o for o in ops[3:-len(tail)] if o[0]!='cbi']
    if gpio:
        assert gpio[:3]==[('ldi','r30',2),('ldi','r31',1),('ld','r24','Z')]
        assert len(gpio)==5 and gpio[3][:2]==('andi','r24') and gpio[4]==('st','Z','r24')

    # The channel survives the call in r29. The sample and duty pointers
    # are channel+base modulo 65536. Only the latter writes duty[channel].
    def add(reg,addr):
        return [('subi',f'r{reg}',(-addr)&255),('sbci',f'r{reg+1}',(-addr>>8)&255)]
    for _,ops,calls,_ in paths(one):
        (i,child),=calls
        assert child==check and ops[4]==('mov','r29','r24')
        assert all('r29' not in o for o in ops[5:i])
        assert ops[i+1:i+6]==[('mov','r24','r29'),('ldi','r25',0),('movw','r30','r24')]+add(30,sample)
        j=ops.index(('st','Z','r1'))
        assert ops[j-3:j]==add(24,duty)+[('movw','r30','r24')]
        assert all(o[0] in ('ld','lds','sbrs','rjmp','andi','st','sts','com','and') and
                   not set(o).intersection(('r24','r25','r30','r31')) for o in ops[i+6:j-3])
        for k,o in enumerate(ops):
            assert o[0] not in ('std','out','sei')
            if o[0]=='st':
                assert k==j or (i+6<=k<j-3 and o==('st','Z','r18'))
            if o[0]=='sts':
                assert o[1] in (0x71,progress,0x102)

    # Guard by the actual CPSE and BREQ edges. Timer, flags, ready and
    # other inputs are otherwise independent on every invocation.
    variants=[]
    for pcs,ops,calls,total in paths(check):
        assert [c for _,c in calls] in ([],[fail])
        assert all(o[0] not in ('st','sts','std','out','sei') for o in ops)
        needs_clear=False
        if ('lds','r25',latch) in ops:
            i=ops.index(('lds','r25',latch))
            assert i==3 and ops[i+1]==('cpse','r25','r1')
            needs_clear=pcs[i+2]!=pcs[i+1]+2
            assert not calls or needs_clear
            if not needs_clear:
                assert ops[i+2][0]=='rjmp' and not calls
        else:
            assert not calls and len(ops)<=5
        required=set()
        for ch in range(channels):
            load=('lds','r25',duty+ch)
            if load in ops:
                i=ops.index(load)
                assert ops[i+1]==('and','r25','r25') and ops[i+2][0]=='breq'
                if pcs[i+3]!=fg.target(ins[pcs[i+2]][2]):
                    required.add(ch)
        variants.append((needs_clear,required,bool(calls),total))
    assert set.union(*(v[1] for v in variants))==set(range(channels))

    def cost(zero):
        # False means no known failure: allow both initial latch values.
        dp={False:0}
        for ch in range(channels):
            nxt={}
            for latched,prefix in dp.items():
                for clear,required,fault,total in variants:
                    if (latched and clear) or (zero and any(i<ch for i in required)):
                        continue
                    state=latched or fault
                    nxt[state]=max(nxt.get(state,0),prefix+total)
            dp=nxt
        return max(dp.values())

    raw=channels*closed[check]
    latch_only=cost(False)
    joint=cost(True)
    assert 0<joint<latch_only<raw
    result={}
    for key in (group,wrapper):
        (pcs,ops,calls,total),=paths(key)
        j=pcs.index(group[0])
        assert [c for i,c in calls if i>=j]==[one]*channels
        assert ops[j:j+3]==[('push','r28'),('in','r28',0x3f),('cli',)]
        assert ops[j+3:-3]==[o for ch in range(channels) for o in (('ldi','r24',ch),('call',one[0]))]
        assert ops[-3:]==[('out',0x3f,'r28'),('pop','r28'),('ret',)]
        result[key]=total-raw+joint
    return result,dict(paths=len(variants),independent=raw,latchOnly=latch_only,both=joint)


def local_stop(ins,labels,ctx,costs):
    v,=[v for (p,i),v in ctx.items() if i and 'Printer::stopForForegroundFault(' in labels.get(p,'')]
    g=v['graph'].subgraph(s for s in v['graph'] if mask.blocked(s))
    depth={}
    for s in nx.topological_sort(g):
        child=v['calls'].get(s)
        charge=irq.cost(ins[s[0][0]][1])+(costs[child] if child and not s[1] else 0)
        depth[s]=charge+max((depth[p] for p in g.predecessors(s)),default=0)
    return max(depth.values())


def test(z,name,a,vectors,serial,frame):
    digest=sha256(z.read(name+'/build/Repetier.ino.elf')).hexdigest()
    assert digest==a['hashes']['build/Repetier.ino.elf']==serial['elf_sha256']
    assert digest==vectors['17']['conditionalOwnCpuBudget']['elfSha256']
    assert set(a['interrupts'])==set(vectors)=={'17','21','22','23','25','26','32'}
    base=a['foregroundMask']
    ins,labels,ctx,closed=graph(z,name,base)
    def curve(costs):
        v=mask.cumulative(ins,ctx,irq.cost,costs,limit=3)
        return v['maxForegroundClocksByOpenInstructionCount']
    before=curve(closed)
    assert before==base['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount'][:4]
    key,cost,snap=mask.snapshot_wrap_cover(ins,labels,ctx,closed,irq.cost,z.read(name+'/build/sketch/HAL.cpp').decode())
    assert all(v==base['conditionalTimer3SnapshotRefinement'][k] for k,v in snap.items())
    groups,stats=lease_bound(ins,labels,ctx,closed,z.read(name+'/symbols.txt').decode(),3 if name in BOARDS[1:3] else 2)
    refined={**closed,key:cost,**groups}
    after=curve(refined)
    stop=[local_stop(ins,labels,ctx,c) for c in (closed,refined)]
    old,=[r['localPlusClosedCalleeCycles'] for r in base['rows']
          if r['entryI'] and 'Printer::stopForForegroundFault(' in r['function']]
    assert stop[0]==old and stop[1]==after[0] and all(x<y for x,y in zip(after,before))
    assert base['maskedCalleesAllClosed'] and base['unresolvedContexts']==base['changedReturnIContexts']==0
    assert snap['initialStickyArbitrary'] and snap['maxNewWraps']==1

    # As in irq_pending.py: 5 cycles for PC save, 3 for JMP, 2 extra.
    # first_read already charges 8. Count two foreground boundary credits
    # plus one per intervening vector, even if selected before RXC.
    entry=10
    assert serial['rx'] and all(s['first_read']==[33] and s['reads']==1 for s in serial['rx'])
    rx=33-8+entry
    def carry(v):
        q=vectors[v]
        assert not q['interruptOpenSites'] and not q['unresolvedOwnCpuCycles']
        assert q['ownCpuBodyCycles']==a['interrupts'][v]['acyclicAdmissionMaskedBodyCycles']
        return entry+q['ownCpuBodyCycles']
    tx,t3=carry('26'),carry('32')
    cover={'idle':after[2]+rx,'TX':after[3]+tx+rx,'Timer3':after[3]+t3+rx}
    assert max(cover.values())<2*frame
    assert name not in BOARDS[1:3] or before[3]+tx+rx==1324
    print(json.dumps(dict(board=name,checkCycles=stats,stop=stop,
        closedCalls={labels[k[0]]:[closed[k],v] for k,v in groups.items()},
        snapshot=[closed[key],cost],foregroundBefore=before,foregroundAfter=after,
        oldTX=before[3]+tx+rx,firstRead=cover,minMargin=2*frame-max(cover.values()),
        releaseProof=False),sort_keys=True),flush=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Python assertions required')
    source,tools=map(Path,sys.argv[1:3])
    sys.path.insert(0,str(tools.resolve()))
    fg=module('foreground-stack-depth')
    irq=module('irq-mask-cfg')
    mask=module('foreground-irq-masks')
    assert sha256(source.read_bytes()).hexdigest()==ZIP
    with ZipFile(source) as z:
        a=json.loads(z.read('a73-linked.json'))
        v=json.loads(z.read('task0032/irq-cpu.json'))
        s=json.loads(z.read('task0032/linked-transport.json'))
        assert a['merge']==v['testedMerge']==s['candidate_sha']==SHA and not a['archiveFailures']
        assert s['clock_hz']==16000000 and s['uart_baud']==250000 and s['character_cycles']==640
        for board in (sys.argv[3:] or BOARDS):
            assert board in BOARDS
            test(z,board,a['boards'][board],v['boards'][board],s['boards'][board],s['character_cycles'])

