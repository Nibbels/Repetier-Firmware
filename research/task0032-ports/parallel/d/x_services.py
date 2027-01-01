"""Completed X44 services for the productive-X proof.

Use result.update(measure(g,blocked,price,ins,irq)) for vectors 21,22,23,25,26
in the arm_current.linked callback. The caller binds both images, checks
their reached instructions and supplies exact edge prices. Normal COMPA
requires a valid lease, 1..254 tick waits and an uninterrupted E clock.
"""
from functools import partial
import networkx as nx

ENTRY = 8  # Same admission convention as arm_current, including JMP.
SERVICES = (21,22,23,25,26)


def args(ins,pc):
    return tuple(s.strip().lower() for s in ins[pc][2].split(';')[0].split(','))


def paths(g,root,end,price,choices=None,extra=None):
    """Enumerate whole paths, charging each source on the actual outgoing edge."""
    choices,extra = choices or {},extra or {}
    todo = [(root,ENTRY,{})]
    reached = set()
    while todo:
        u,t,trace = todo.pop()
        pc = u[0]
        if pc in trace:
            raise ValueError('unpriced interrupt loop')
        trace = {**trace,pc:t}
        reached.add(pc)
        if u==end:
            assert not g[u]
            yield trace,t+5
            continue
        links = [v for v in g[u] if choices.get(pc,v[0])==v[0]]
        if not links:
            raise ValueError('incomplete interrupt path')
        for v in links:
            todo.append((v,t+price(u,v)+extra.get(pc,0),trace))
    assert choices.keys()<=reached and extra.keys()<=reached


def compa(g,root,end,price,ins,irq):
    by_pc = {u[0]:u for u in g}
    op = lambda pc:ins[pc][1] if pc in by_pc else None
    operands = partial(args,ins)

    def sites(name):
        return [p for p in by_pc if op(p)==name]

    def sequence(pc,names):
        for name in names.split():
            if op(pc)!=name:
                return False
            pc += ins[pc][0]
        return True

    def target(pc):
        dest = irq['target'](ins[pc][2])
        assert by_pc[dest] in g[by_pc[pc]]
        return dest

    # Eight iterations, a single entrance, no hidden extra branch to DEC.
    dec, = (p for p in sites('dec') if sequence(p-2,'ldi dec brne') and
            operands(p-2)==(operands(p)[0],'0x08') and target(p+2)==p)
    back = dec+2
    assert {u[0] for u in g.pred[by_pc[dec]]}=={dec-2,back}
    assert set(g.pred[by_pc[back]])=={by_pc[dec]}
    assert {v[0] for v in g[by_pc[back]]}=={dec,back+2}
    assert price(by_pc[back],by_pc[dec])==2 and price(by_pc[dec],by_pc[back])==1
    assert all(len(g[u])==2 for u in g if op(u[0]).startswith('br'))

    # Successful lease check, nonzero step interval and both positive
    # sub-255 chunk paths. PCs are found in the linked image, not shifted.
    lease, = (p for p in sites('breq') if sequence(p-10,'in lds and andi breq')
              and operands(p-10)[1]=='0x18' and operands(p-8)[1]=='0x0071'
              and operands(p-2)[1]=='0x06')
    nonzero, = (p for p in sites('brne') if sequence(p-8,'cp cpc cpc cpc brne'))
    chunks = [p for p in sites('brcs') if sequence(p-8,'cpi cpc cpc cpc brcs')
              and operands(p-8)[1]=='0xff']
    assert len(chunks)==2
    for p in chunks:
        assert sequence(target(p),'sub sbc sbc sbc sts sts sts sts')
    assert sequence(target(nonzero),'movw movw cpi cpc cpc cpc brcs')
    assert target(nonzero)+12 in chunks
    choices = {pc:target(pc) for pc in (lease,nonzero,*chunks)}
    choices[back]=back+2

    # Empty debt jumps to the direct stop, with no pending direction change.
    empty, = (p for p in sites('rjmp') if sequence(p-4,'sbiw brne rjmp')
              and sequence(target(p),'lds andi sts rjmp')
              and operands(target(p))[1]=='0x006e'
              and operands(target(p)+4)[1]=='0xfd'
              and operands(target(p)+6)[0]=='0x006e')
    assert sequence(empty-12,'lds lds sbiw brne rjmp')
    reads = {p for p in sites('in') if operands(p)[1]=='0x26'}
    assert len(reads)==3
    wait, = (p for p in reads if sequence(p,'in subi add out') and operands(p+2)[1]=='0xff')
    step, = (p for p in reads if sequence(p,'in add rjmp'))
    turn, = (p for p in reads if sequence(p,'in subi rjmp') and operands(p+2)[1]=='0xd7')
    write, = (p for p in sites('out') if operands(p)[0]=='0x27')
    assert wait+6==target(step+4)==target(turn+4)==write
    assert sequence(write,'out ldi out rjmp') and operands(write+4)[0]=='0x15'
    assert operands(write+2)[1]=='0x02'
    high, = (p for p in sites('sbi') if operands(p)==('0x02','4'))
    low, = (p for p in sites('cbi') if operands(p)==('0x02','4'))

    totals = {key:[] for key in ('wait','pulse','turn','empty','stop')}
    sample = {pc:[] for pc in reads}
    tails = {pc:set() for pc in reads}
    for trace,finish in paths(g,root,end,price,choices,{dec:7*(1+2)}):
        probes = reads.intersection(trace)
        assert len(probes)==int(write in trace)
        assert (high in trace)==(low in trace)==(dec in trace)==(step in trace)
        if step in trace:
            assert trace[high]<trace[dec]<trace[low]<trace[step]
        if probes:
            probe, = probes
            assert empty not in trace and trace[probe]<trace[write]<trace[write+4]
            assert trace[write+4]+1-trace[probe]<64
            sample[probe].append(trace[probe]-ENTRY)
            tails[probe].add(finish-trace[probe])
            label = {wait:'wait',step:'pulse',turn:'turn'}[probe]
        else:
            label = 'empty' if empty in trace else 'stop'
        totals[label].append(finish)
    assert all(totals.values()) and all(len(v)==1 for v in tails.values())
    order = wait,step,turn
    ages = [min(sample[p]) for p in order]
    spacing = [a+64*(period+1)+1 for a,period in zip(ages,(36,36,40),strict=True)]
    return dict(sample=ages,spacing=spacing,empty=max(totals['empty']),pulse=max(totals['pulse']),
                tails=[next(iter(tails[p])) for p in order],
                maxima={k:max(v) for k,v in totals.items()},
                completed={k:len(v) for k,v in totals.items()},
                sites={k:hex(p) for k,p in dict(wait=wait,step=step,turn=turn,empty=empty,
                                                write=write,dec=dec,lease=lease).items()})


def minimum(g,root,end,price,ins):
    """Unrestricted shortest path. Coincident BR destinations cost at least one."""
    def low(u,v,_):
        size,op,_ = ins[u[0]]
        if op.startswith('br') and v[0]==u[0]+size:
            return 1
        return price(u,v)
    return ENTRY+nx.shortest_path_length(g,root,end,weight=low)+5


def receive(g,ins,routes,irq):
    status, = (u[0] for u in g if ins[u[0]][1]=='lds' and args(ins,u[0])[1]=='0x00c0')
    read, = (u[0] for u in g if ins[u[0]][1]=='lds' and args(ins,u[0])[1]=='0x00c6')
    store, = (u[0] for u in g if ins[u[0]][1]=='st' and
              args(ins,u[0])==('z',args(ins,read)[0]))
    publish = store+ins[store][0]
    assert ins[publish][1]=='sts'
    head = args(ins,publish)[0]
    load, = (u[0] for u in g if ins[u[0]][1]=='lds' and args(ins,u[0])[1]==head)
    assert irq['cost']('lds')==2
    assert all(len(g[u])==2 for u in g if ins[u[0]][1].startswith('br'))
    ok,other,reads = [],[],set()
    for t,finish in routes:
        assert status in t and read in t and t[status]<t[read]
        assert (store in t)==(publish in t)
        reads.add(t[read]+2)
        if publish in t:
            assert t[read]<t[load]<t[store]<t[publish]
            ok.append(finish)
        else:
            other.append(finish)
    assert ok and other and len(reads)==1
    return dict(rx=(max(ok+other),max(reads)),rxPublish=min(ok),otherRx=sorted(other))


def measure(g,blocked,price,ins,irq):
    """Return one arm_current-compatible result per actual linked service."""
    if not __debug__:
        raise ValueError('enable assertions')
    root, = (u for u in g if not g.in_degree(u))
    end, = (u for u in g if not g[u])
    assert set(g)==set(blocked)
    assert nx.descendants(g,root)|{root}==set(g)==nx.ancestors(g,end)|{end}
    assert ins[end[0]][1]=='reti' and irq['cost']('reti')==5
    vector, = (v for v in SERVICES if ins[4*v][1]=='jmp' and irq['target'](ins[4*v][2])==root[0])
    if vector==22:
        return dict(pwmMin=minimum(g,root,end,price,ins))
    assert len({u[0] for u in g})==len(g)
    if vector==21:
        result = compa(g,root,end,price,ins,irq)
        result['minimum'] = minimum(g,root,end,price,ins)
        return dict(compa=result)
    routes = list(paths(g,root,end,price))
    total = max(finish for _,finish in routes)
    if vector==25:
        return receive(g,ins,routes,irq)
    if vector==26:
        write, = (u[0] for u in g if ins[u[0]][1]=='sts' and args(ins,u[0])[0]=='0x00c6')
        assert {write in trace for trace,_ in routes}=={False,True}
        return dict(tx=total)
    assert vector==23
    return dict(ovf=total)
