"""X44 #2995. First non-stepping Timer1 admission of N15 after E0 has settled."""
from functools import partial
from itertools import product
from math import isqrt
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwakepath as z, wait_rxwakeup as origin, wait_fresh as f

w = z.w
B = origin.SLOT
SLOT=bytes.fromhex(
    '8d00009e7a0500000000000000000000040000005a13c4425a13c4c200000000'
    '00000000e7df1b3e851e273cff351341da7c03005b3a0000000003007a05000000')

RESTORE = {0x8b68:(0x8b54,18,False),0x30cbe:(0x30cb0,17,True),
           0x313c4:(0x313aa,25,True),0x2c87a:(0x2c7dc,17,True)}
# Keep every tested exit rate and both admission outcomes for the successor.
RULES = z.COMMON|{
    0x31422:0x31424,0x31478:0x3147a,0xe8f4:0xe8f6,0xe816:0xe822,0xe82c:0xe83a,
    0x20a44:0x20a46,0x2c80c:0x2c85c,0x1ee36:0x1edf6,0x2ee86:0x2eeae,
    0x31580:0x31582,0x315de:0x315e2,0x315e2:0x315e6,0x315fa:0x315fe,
    0x2cf06:0x2cf22,0x2cf26:0x2cf28,0x2cf44:0x2cf46,0x2cfa0:0x2cfa2,
    0x2ccb2:0x2ccd8,0x2cd66:0x2cd8e,0x2cd96:0x2cd9a,0x2cdca:0x2cdce,
    0x2cdde:0x2cde2,0x2ce02:0x2ce08,0x2ce20:0x2ce84,0x2ce8c:0x2ce8e,
    0x2ce9a:0x2ce9c,0x2ce38:0x2ce3a,0x2ce46:0x2ce4a,
    0x2ca5a:0x2ca5c,0x2cac4:0x2cac8,0x2caca:0x2cacc}
FIRST = z.HOST|{0x313a4:0x313a6,0x313a8:0x313aa,0x313b4:0x313ba,
                0x30ce6:0x30d38,0x30d46:0x30d48,0x30d68:0x30d6a,0x30d76:0x30d7a}
NEXT = {0x30cd8:0x30cda,0x30cba:0x30cd0,0x313b4:0x313ba}


def checked_sample(check,meta,mem,regs):
    original = check(meta,mem,regs)
    if mem[B:B+65]!=SLOT:
        raise ValueError('Different initial N15')
    return dict(**original,slotBytes=SLOT.hex())


def replay(*args):
    with patch.object(origin,'sample',side_effect=partial(checked_sample,origin.sample)):
        return origin.replay(*args)


def period(slot=SLOT):
    if len(slot)!=65 or slot[0] not in (0x8d,0x8f) or slot[1:56]!=SLOT[1:56] or slot[58:]!=SLOT[58:]:
        raise ValueError('Expected the N15 geometry')
    def word(pos,n):
        return int.from_bytes(slot[pos:pos+n],'little')
    n,a,maximum = word(60,4),word(48,4),word(52,2)
    if word(56,2)>maximum:
        raise ValueError('Exit faster than vMax')
    assert (n,a,maximum)==(1402,228570,14939) and word(4,4)==n and word(54,2)==0
    drop = 2*a
    horizon = 1+(maximum**2-1)//drop
    assert horizon==489<n
    assert min(maximum*1024//s for s in range(1024,20481))==746
    assert 746**2>drop and isqrt(drop)==676
    top = (32000000-1)//isqrt(drop)+1
    assert top==f.a.owners.first_period(a)==47338
    return top


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0x31480,'movw r24, r28','call 0x2c7cc','movw r24, r28','pop r29','pop r28','jmp 0x30c8a')
    row(0x30c8a,*(f'sts 0x{0x6a3+i:04x}, r1' for i in range(4)),
        'ldi r23, 0x00','ldi r22, 0x00','jmp 0x2ceb2')
    row(0x20a42,'ld r24, z','sbrs r24, 5','rjmp .+28')
    row(0x20a64,'ldi r24, 0x00','ret ')
    row(0x2ee78,'lds r18, 0x0a37','lds r19, 0x0a38','movw r20, r24',
        'sub r20, r18','sbc r21, r19','breq .+38')
    row(0x31570,'ldd r24, y+1','andi r24, 0x60','mov r11, r24',
        'ldd r14, y+56','ldd r15, y+57','ldi r18, 0x20','mov r4, r18','cp r24, r4','breq .+50')
    row(0x315c4,'ld r16, y','andi r16, 0x40','call 0x30e54')
    row(0x315f2,'call 0x31354','and r24, r24','breq .-114','cpse r16, r1','rjmp .+284')
    row(0x2ca54,'cp r24, r1','ldi r18, 0x20','cpc r25, r18','brcc .+2','rjmp .+96')
    row(0x2cabe,'cp r24, r1','ldi r20, 0x02','cpc r25, r20','brcc .+2',
        'rjmp .+222','cpi r25, 0x04','brcc .+80')
    row(0x30d68,'brcs .+4','sts 0x0673, r18')
    row(0x1ede6,'push r16','push r17','push r28','push r29')
    row(0x1ee40,'pop r29','pop r28','pop r17','pop r16','ret ')
    row(0xe824,'cp r22, r1','cpc r23, r1','cpc r24, r1','cpc r25, r1','breq .+12')


def restrict(h):
    def keep(u,v):
        labels = {p[0] for p in u[1]}
        more = FIRST if 0x31478 in labels else NEXT if 0x315f6 in labels else {}
        return RULES.get(u[0],v[0])==more.get(u[0],v[0])==v[0]
    view = nx.subgraph_view(h,filter_edge=keep)
    g = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in g if not g[u]}=={w.END}
    assert not {0x31426,0x31464,0x2ee72,0x2d65e,0x246cc,0x2cbaa,0x2aad0,
                0x311e8,0x3127a,0x2c84c,0x2c954}&{u[0] for u in g}
    for pc in (0x31480,0x30d6a,0x30c8a,0x2ceb2,0x3154e,0x2cc84,0x2cea0,0x2ce3a,0xe802,0xe83c):
        node, = (u for u in g if u[0]==pc)
        assert w.END not in nx.descendants(nx.restricted_view(g,[node],[]),w.START)
    return g


def unfold(g,cuts):
    """Expand each single-backedge arithmetic loop independently of the others."""
    groups = {}
    seen = []
    for part in nx.strongly_connected_components(g):
        if len(part)<2:
            continue
        edge, = ((u,v) for u in part for v in g[u] if (u[0],v[0]) in cuts)
        a,b = edge
        n = cuts[a[0],b[0]]['backedgeBudget']
        seen.append((a[0],n))
        for u in part:
            groups[u] = (edge,n)
    assert sorted(seen)==[(0xddf8,14),(0x2cd1c,9),(0x3c2a8,32),(0x3c2a8,32)]
    def label(u,i):
        return (u[0],u[1],i) if i else u
    h = nx.DiGraph()
    for u,v in g.edges:
        edge,n = groups.get(u,(None,0))
        for i in range(n+1):
            j = i+int(edge==(u,v)) if edge and groups.get(v)==groups[u] else 0
            if j<=n:
                h.add_edge(label(u,i),label(v,j))
    keep = (nx.descendants(h,w.START)|{w.START})&(nx.ancestors(h,w.END)|{w.END})
    out = h.subgraph(keep).copy()
    assert nx.is_directed_acyclic_graph(out) and len(out)==3267
    return out


def windows(g,op):
    """SREG restoration opens the arithmetic and the calls into the next queue slot."""
    lower,upper,after = set(),set(),{}
    instr = {u:op(u[0]) for u in g}
    outputs = {u[0] for u,(n,s) in instr.items() if n=='out' and s.startswith('0x3f,')}
    assert outputs==set(RESTORE)|{0xe69c}
    order = list(nx.topological_sort(g))
    for u in order:
        prior = g.pred[u]
        states = {after[t] for t in prior} if prior else {False}
        enabled, = states
        if enabled and all(instr[t][0]!='sei' for t in prior):
            upper.add(u)
            if all(t[0] not in RESTORE for t in prior):
                lower.add(u)
        pc = u[0]
        name,arg = instr[u]
        if pc in RESTORE:
            addr,reg,val = RESTORE[pc]
            start = (addr,u[1])
            assert instr[start]==('in',f'r{reg}, 0x3f') and instr[u]==('out',f'0x3f, r{reg}')
            assert u not in nx.descendants(nx.restricted_view(g,[start],[]),w.START) and after[start]==val
            region = nx.ancestors(g,u)&nx.descendants(g,start)
            uses = {t[0] for t in region if f'r{reg}' in instr[t][1] or (
                instr[t][0]=='movw' and instr[t][1].startswith(f'r{reg&~1},'))}
            if pc==0x2c87a:
                # The nested call owns r17 only between its save and restore.
                assert uses=={0x1ede8,0x1edfe,0x1ee0c,0x1ee18,0x1ee26,0x1ee44}
                push, = (t for t in region if t[0]==0x1ede8)
                pop, = (t for t in region if t[0]==0x1ee44)
                assert u not in nx.descendants(nx.restricted_view(g,[push],[]),start)
                assert u not in nx.descendants(nx.restricted_view(g,[pop],[]),start)
                overlap = nx.descendants(g,push)&nx.ancestors(g,pop)
                assert {t[0] for t in overlap if instr[t][0] in ('push','pop')}=={
                    0x1edea,0x1edec,0x1ee40,0x1ee42}
                assert {t[0] for t in overlap if instr[t][0] in ('call','rcall','ret')}=={0x1ee30,0x20a66}
                assert all(t in overlap|{push,pop} for t in region if t[0] in uses)
            else:
                assert not uses
            enabled = val
        if pc==0xe69c or name=='cli':
            enabled = False
        if name=='sei':
            enabled = True
        after[u] = enabled
    assert w.guaranteed(g,order,op)<=lower
    return lower,upper


def measure(g,op,cost):
    low,up = windows(g,op)
    with patch.object(w,'guaranteed',return_value=low):
        curve = w.curves(g,op,cost)
    nx.set_edge_attributes(g,{(u,z):int(z in up) for u,z in g.edges},'admissions')
    slots = nx.dag_longest_path_length(g,weight='admissions')
    def prefix(pc):
        q, = (u for u in g if u[0]==pc)
        assert w.END not in nx.descendants(nx.restricted_view(g,[q],[]),w.START)
        return w.ADMIT+nx.dag_longest_path_length(g.subgraph(nx.ancestors(g,q)|{q}))
    assert (0xe802,()) in low and not nx.descendants(g,(0xe802,()))&up
    top = period()
    return dict(**curve,slots=slots,head=prefix(0xe792)+2,millis=prefix(0x8b58),
                last=prefix(0xe802),probe=prefix(0xe83c),write=prefix(0xe854)+2,top=top,period=top+1)


def trial(img,scale,end,minimum,flags=0):
    cpu=f.Fresh(img,q=0,direction=1)
    cpu.mem[B:B+65]=SLOT
    for addr,val,n in ((0x88,2000,2),(0x672,15,1),(0x673,7,1),(0x66e,0xfffffff0,4),
            (0x4a9,11,4),(0x89a,0x2a1,2),(0x2a1,0,1),(0x168d,20,1),(0x168e,22,1),
            (0x168f,2,1),(0x462,256,4),(0x45e,256,4),(0x484,320,2),(0x488,1,1),
            (0x428,minimum,4),(0x42c,1280,4),(0x356,scale,2),(0xa45,4,1),
            (B,0x8f if end else 0x8d,1),(B+56,end,2),(B+65,0x8f,1),(B+66,flags,1),
            (B+68,0x9f,1),(B+65+52,3037,2),(B+65+54,987,2),(B+65+60,31,4)):
        cpu.put(addr,val,n)
    cpu.vector(17)
    assert cpu.get(0x88,2)==47338 and cpu.get(0x168b,2)==B and cpu.get(0x168f)==2
    assert cpu.get(0x6a3,4)==457140 and cpu.get(0x6ab,2)==676 and cpu.get(0x78c,2)==0
    assert not cpu.get(0x4ff,4) and not cpu.edges and cpu.get(0x6e)==5
    assert cpu.get(B+60,4)==1402 and not cpu.get(0xa35,4)
    return cpu


TRIALS = tuple(product((0,1024,20480),(0,987,14939),(-2147483648,256),(0,128)))


def validate(img,g,cost,curve):
    for case in TRIALS:
        cpu = trial(img,*case)
        here = w.START
        assert cpu.trace[1][:2]==(here[0],w.ADMIT)
        for (_,t,_),(pc,end,_) in zip(cpu.trace[1:],cpu.trace[2:]):
            if pc==f.a.hand.RETURN:
                assert here==w.END and end-t==w.RETI
            else:
                nxt, = (u for u in g[here] if u[0]==pc)
                assert end-t==cost(here,nxt)
                here = nxt
        assert cpu.cy<=curve['full']


def linked(root,archive,sources):
    if not __debug__:
        raise ValueError('Assertions required')
    files = w.job.sense.sources(sources)
    origin.profile(files)
    order = partial(w.job.mesh.ordered,files)
    order('StepExecutor.cpp','if (!grid) return uint32_t(exit)*exit;',
          'uint32_t StepExecutor::startQueuedEnergy(', 'return initializeQueuedEnergy(move,0);',
          'queuedOnRamp=false;', 'updateAdvanceSteps(move,entry);',
          'clock.steps=(ceiling-1)/(acceleration<<1)+1;',
          'queuedExitEnergy=reserveQueuedExit(move);','const uint32_t delay=armQueuedEnergy(move);',
          'queuedCadencePeriod=scale ? uint16_t(uint32_t(maximum)*1024UL/scale):maximum;',
          'const uint16_t targetRate=queuedBrakeRequested()?0:queuedCadencePeriod;',
          'uint32_t(move.stepsRemaining)>clock.steps','end=next<targetEnergy ? next : targetEnergy;',
          'queuedFloorRoot(end);','const uint32_t delay=denom?queuedEnergyPeriod(denom):')
    order('DigitCompensation.h','minimumIntervalScale = 1024;','maximumIntervalScale = 20480;')
    order('MoveQueue.cpp','a.dir!=b.dir','bool MoveQueue::sameGrid(',
          'if (a.dir!=b.dir && ((a.dir^b.dir)!=(16<<E_AXIS)','if (!sameGrid(slot(left),tail)) return;')
    order('SenseOffsetMinimum.h','FLAG_JOIN_FIRST_LAYER = 32;','move->joinFlags&FLAG_JOIN_FIRST_LAYER')
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    def cost(u,z):
        return edge_cycles(ins,irq['cost'],irq['target'],u[:2],z[:2])
    w.anchors(ins)
    w.batch.anchors(ins)
    z.anchors(ins)
    anchors(ins)
    w.fault.reject_changes(anchors,ins,{0x31572:'r24, 0x20',0x2ee86:'.+36',0x20a44:'r24, 6'})
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = w.batch.a.tx.w.cold_boot.linked.Image(archive,w.batch.a.tx.w.image.BOARD)
    w.wake(ins,img)
    assert w.batch.timer(code,ins,irq)['prefix']==1943
    graph,_ = w.work.phase.irq_graph(code,17)
    paths = unfold(restrict(graph),w.work.witnesses(archive))
    curve = measure(paths,op,cost)
    validate(img,paths,cost,curve)
    return curve


def run(root,archive,sources):
    return dict(build=2995,path=linked(root,archive,sources),cases=len(TRIALS),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    capture = sys.argv[1:2]==['replay']
    action = replay if capture else run
    args = sys.argv[2:] if capture else sys.argv[1:]
    print('WAIT_RXWAKESUCCESS',json.dumps(action(*(Path(s).resolve() for s in args)),sort_keys=True))
