#!/usr/bin/env python3
"""RF2000-X44 only. Offline E handoff on the standard #2994 image.

Run python3 -B solo_handoff.py FW_SOURCE INPUT.zip, with cold_boot.py in this folder
and the pinned interpreter in ../../tools/avr-motion-diagnostics.
"""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import cold_boot

BOARD = 'RF2000-X44'
DIGEST = '3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4'
ELF = '044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0'
E = 0xa35
ARM = 0x181d6
DRAIN = 0x182da
WAIT = 0x24b74
SITES = {0xe8b4:0xe888, WAIT:0x24b0c, 0x2c6d0:0x2c672, 0x2d4e4:0x2d478, 0x34138:0x34134}
RETURN = 0x3fffe


class Exit(Exception):
    pass


class Cpu(cold_boot.boot_cpu()):
    def __init__(self, img, q=-1, lead=0, direction=1, delta=255, armed=False):
        super().__init__(img)
        self.put(E, q+lead, 2)
        self.put(E+2, lead, 2)
        self.put(E+5, 36, 4)
        self.put(E+13, direction)
        self.mem[E+15] = 1
        self.mem[0x22] = 64 if direction > 0 else 0
        self.mem[0x6e] = 5 | (2 if armed else 0)
        self.mem[0x6f] = 2
        self.mem[0x46], self.mem[0x47] = 158, (158+delta)%256
        self.mem[0x20e] = 255
        self.mem[0x487] = 1
        self.put(0x47e, 256000, 4)
        self.put(0x482, 1664, 2)
        self.put(0x45e, 1000, 4)

    def boundary(self, pc):
        self.trace.append((pc, self.cy, self.flag(7)))
        if pc in self.stop or (self.fragment and self.flag(7) and self.cy > 1):
            raise Exit

    def write(self, a, v):
        if a in (0x22, 0x47, 0x35, 0x6e) or E <= a < E+17:
            self.events.append((self.pc,a,v,self.cy))
        if a in (0x35,0x36,0x38):
            v = self.mem[a] & ~v
        super().write(a,v)

    def read(self, a):
        if a == 0x46:
            self.samples.append(self.cy)
        return super().read(a)

    def execute(self, pc, *, irq=False, masked=False, fragment=False, stop=()):
        self.trace, self.events, self.samples = [], [], []
        self.calls.clear()
        self.fragment = fragment
        self.stop = set(stop) | {RETURN}
        self.cy = 7 if irq else 0
        self.setflag(7, not (irq or masked))
        if not fragment:
            self.pushreturn(RETURN)
        try:
            self.run(pc, 6000)
        except Exit:
            pass
        return self

    def vector(self, number):
        sp, stack = self.sp, list(self.return_stack)
        if number == 21:
            assert self.mem[0x6e] & 2
            self.mem[0x46] = self.mem[0x47]
            self.mem[0x35] &= ~2
        self.execute(number*4, irq=True)
        assert self.sp == sp and self.flag(7) and self.return_stack == stack
        return self

    def state(self):
        return (self.get(E,2,True), self.get(E+2,2), self.get(E+4), self.get(E+9,4),
                self.get(E+13,1,True), self.get(E+14), self.mem[0x6e])

    def command(self, m):
        self.setpair(24, 0x2000)
        self.put(0x2006, m, 2)
        return self.execute(0x5d60, stop=(0x24b3a,))


def callers(img):
    from bisect import bisect_right
    labels = sorted(img.labels)
    def incoming(dest):
        for pc, (size, op, args, _) in img.code.items():
            if op not in ('jmp', 'call', 'rjmp', 'rcall'):
                continue
            target = pc+size+int(args[0][1:]) if op.startswith('r') else int(args[0],0)
            if target == dest:
                assert op == 'call'
                yield pc
    assert img.addr('Printer::extrusionOutput') == E and img.sizes['Printer::extrusionOutput'] == 17
    assert img.find('ExtrusionOutput::startTimer(') == ARM
    assert img.find('ExtrusionOutput::drain(') == DRAIN
    assert set(incoming(DRAIN)) == set(SITES)
    waits = {0: [], 1: []}
    for pc in incoming(img.find('Commands::waitForMotion(')):
        # Both bytes of MotionWait are loaded immediately before every call.
        pair = [img.code[pc+i][1:3] for i in (-4,-2)]
        assert all(op=='ldi' for op, args in pair)
        regs = dict(args for op,args in pair)
        assert regs['r25'] == '0x00'
        waits[int(regs['r24'],0)].append(hex(pc))
    assert list(map(len, waits.values())) == [8,13] and '0x6136' in waits[1]
    return dict(drain={hex(p): img.labels[labels[bisect_right(labels,p)-1]] for p in SITES},
                queueAndZ=waits[0], allOutputs=waits[1])


def idle_witness(img):
    # A finite prefix of the E/CMP projection, starting with known forward
    # direction and the queue's last lead of one. No new line or fault.
    c = Cpu(img, q=0)
    c.mem[E+4] = 70
    c.setpair(24, 1)
    c.execute(img.find('ExtrusionOutput::setLeadSteps('), masked=True)
    assert c.state() == (1,1,70,0,1,0,7)
    c.vector(21)
    assert c.state() == (0,1,70,0,1,0,7)
    assert [(v,t) for _,a,v,t in c.events if a==0x22] == [(80,117),(64,148)]
    c.vector(21)
    assert c.state() == (0,1,70,0,1,0,5)
    for remaining in reversed(range(70)):
        c.vector(17)
        assert c.state() == (0,1,remaining,0,1,0,5)
    c.vector(17)
    assert ARM in {pc for pc,_,_ in c.trace}
    held = (-1,0,0,0,1,0,5)
    assert c.state() == held
    for _ in range(128):
        c.vector(17)
        assert c.state() == held and not c.events
        assert {0x99b4,0x9ab6,0x9ac0,0x9a96} <= {pc for pc,_,_ in c.trace}
    # QueueAndZ succeeds and returns without consuming the reversal.
    c.r[22:26] = bytes(4)
    c.execute(img.find('Commands::waitForMotion('))
    assert c.trace[-1][0] == RETURN and c.r[24] == 1 and c.state() == held
    c.command(400)
    assert c.state() == (-1,0,0,0,1,1,7)
    pulse(c)
    return dict(releaseAtIdleVisit=71, additionalIdleVisits=128, queueAndZReturnedTrue=True,
                heldBeforeM400=list(held), afterReversal=list(c.state()))


def pulse(c):
    # Advance only at compare events. Service latency is charged separately.
    c.vector(21)
    assert c.samples == [141] and c.cy == 188
    assert c.state()[:2] == (-1,0) and c.mem[E+13] == 255
    assert [(v,t) for _,a,v,t in c.events if a==0x22] == [(0,128)]
    assert (c.mem[0x47]-c.mem[0x46])%256 == 41
    c.vector(21)
    assert [(v,t) for _,a,v,t in c.events if a==0x22] == [(16,117),(0,148)]
    assert not c.get(E,4) and c.cy == 233 and c.samples == [186]
    assert (c.mem[0x47]-c.mem[0x46])%256 == 37


def enter(img, site, delta, special=False):
    c = Cpu(img,delta=delta)
    c.r[14] = 1
    if site == 0x2c6d0:
        c.mem[0xa9d] = 7
        if special:
            c.put(0x168b,0x1000,2)
            c.mem[0x78b] = 1  # stopped queue owner
    if site == WAIT and special:
        c.put(0x46a,-1,4)
        c.put(0x45e,-1664,4)
    return c.execute(SITES[site],fragment=True)


def fragments(img):
    times = {}
    count = 0
    for site in SITES:
        for special in range(2 if site in (WAIT,0x2c6d0) else 1):
            values = []
            for delta in range(256):
                c = enter(img, site, delta, special)
                assert [pc for pc,_,_ in c.trace if pc in SITES] == [site]
                assert c.state() == (-1,0,0,0,1,1,7)
                assert img.code[c.trace[1][0]][1] == 'cli'
                assert all(not flag for _,_,flag in c.trace[2:-1])
                assert len(c.samples) == 1 and c.mem[0x47] == (158+min(delta,2))%256
                values.append(c.cy-1)  # start at CLI, never silently skip IRQ after IN
                pulse(c)
                # Additional no-writer continuation through final cooldown.
                c.vector(21)
                assert c.state() == (0,0,0,0,-1,1,5) and c.cy == 147
                assert all(a!=0x22 for _,a,_,_ in c.events)
                count += 1
            times[hex(site)+('-alternative' if special else '')] = max(values)
    return times, count


def idle_budget(cfgdir, z, timer):
    import networkx as nx
    import runpy
    from unittest.mock import patch

    # Observe the actual Timer1 graph. Pass every call and result unchanged.
    cfg = runpy.run_path(str(cfgdir/'irq-mask-cfg.py'))
    original = cfg['admission_blocked_states']
    result = {}

    def observe(g, ins):
        if not result and next(iter(g))[0] == 0x9376:
            assert len(g) == timer['states'] == 38254
            idle, = [v for v in g if v[0] == 0x99b4]
            t = g.subgraph(nx.ancestors(g,idle) | nx.descendants(g,idle) | {idle})
            assert {v[0] for v in t if not t.in_degree(v)} == {0x9376}
            assert {v[0] for v in t if not t.out_degree(v)} == {0x945e}
            assert ins[0x945e][1] == 'reti' and len(t) == 1519
            costs, opens = {}, {}
            for v in nx.topological_sort(t):
                pred = list(t.predecessors(v))
                costs[v] = cfg['cost'](ins[v[0]][1]) + max((costs[p] for p in pred), default=0)
                # Possible nested IRQ before this instruction. Only discount
                # the mandatory instruction immediately following every SEI.
                delayed = bool(pred) and all(ins[p[0]][1]=='sei' for p in pred)
                opens[v] = int(v[-1] and not delayed) + max((opens[p] for p in pred), default=0)
            result.update(states=len(t), ownWithEntry=10+max(costs.values()),
                          nestedOpportunities=max(opens.values()))
        return original(g, ins)

    with patch.dict(original.__globals__, admission_blocked_states=observe):
        fresh = cfg['inventory'](z, BOARD, constant_pwm=True)
    for k in ('selfMask','states','acyclicAdmissionMaskedBodyCycles'):
        assert fresh[17][k] == timer[k], k
    assert result == dict(states=1519, ownWithEntry=2165, nestedOpportunities=11)
    return result


def pricing(source, z):
    cfg = source/'tools/task0034'
    service = source/'tools/task0032'
    assert hashlib.sha256(b''.join(p.name.encode()+bytes(1)+hashlib.sha256(p.read_bytes()).digest()
                                   for p in sorted(cfg.glob("*.py")))).hexdigest() == (
        '51f78cca77d70ab3104e75bf91e96f40e9532a3599cf2909e1db2932b7356e3d')
    assert hashlib.sha256((service/'advance_service.py').read_bytes()).hexdigest() == (
        'd4abc50f7bc01019a879058ab3dd2d260e0a3faa27882d62f567ded1a2e0de0f')
    sys.path[:0] = [str(cfg),str(service)]
    import advance_service
    def load(name):
        return json.loads(z.read(name+'.json'))['boards'][BOARD]
    irq = load('task0032/irq-cpu')
    fore = load('a73-linked')['foregroundMask']
    e = load('task0032/advance-service')
    assert e['elfSha256'] == ELF
    a = advance_service.pending_admission_upper(irq,fore)
    assert json.loads(json.dumps(a)) == e['pendingAdmission']
    assert a['pendingToSelectionUpperCycles'] == 3960
    assert fore['continuousForegroundHeaterResponseCycles'] == 999
    # Carry forward the independent +3 EEPROM allowance of joint_eservice.
    a = advance_service.pending_admission_upper(irq, {**fore, 'continuousForegroundHeaterResponseCycles':1002})
    assert a['pendingToSelectionUpperCycles'] == 3963
    assert irq['21']['ownCpuBodyCycles'] + 10 == e['ownInvocationUpperCycles'] == 262
    assert max(r['readThroughClearUpperCycles'] for r in e['linkedComparePaths']) == 47 < 64
    kept, = [r['retainedTarget'] for r in e['linkedComparePaths'] if 'retainedTarget' in r]
    assert kept['readThroughEnableUpperCycles'] == 9 and kept['oldDistanceTicks'] == [0,1]
    idle = idle_budget(cfg,z,irq['17'])
    lower = max(a['nonTimer1InvocationUpperCycles'].values())
    assert lower == 1567 and set(irq) == {'17','21','22','23','25','26','32'}
    idle.update(nonNestedMax=lower, oneChain=idle['ownWithEntry']+idle['nestedOpportunities']*lower)
    return a, idle


def controls(img):
    from copy import copy
    held = (-1,0,0,0,1,0,5)
    controls = []
    for name,m,addr in [('M119',119,None),('queue',400,0x168f),('direct',400,0x856),
                        ('paused',400,0xa6a),('nested',400,0x4b8),('Zmovable',400,0x46a)]:
        c = Cpu(img)
        if addr:
            c.mem[addr] = 1
        if name == 'Zmovable':
            c.mem[0x100] = 255
        c.command(m)
        assert not any(pc==DRAIN for pc,_,_ in c.trace) and c.state()==held
        if name=='nested':
            assert c.trace[-1][0] == RETURN and not c.r[24]
        else:
            assert c.trace[-1][0]==0x24b3a
        controls.append(name)
    c = enter(img,WAIT,255)
    c.mem[0x856] = 1
    c.execute(SITES[WAIT], fragment=True)
    assert c.state()==(*held[:-1],7)
    c.vector(21)
    assert c.state()==held and all(a!=0x22 for _,a,_,_ in c.events)
    controls.append('directCancelsDrainBeforeDIR')
    c = enter(img,WAIT,255)
    c.mem[0x71] = c.mem[0x38] = 2
    c.vector(21)
    assert c.mem[0x809] and c.state()[:2]==(-1,0) and c.mem[0x6e]==5
    assert all(a!=0x22 for _,a,_,_ in c.events)
    controls.append('leaseExpiryBeforeDIR')
    # Deliberately corrupt only private copies of the decoded test view.
    for pc,old,new in [(0x6132,('r24','0x01'),('r24','0x00')),
                       (0x182f6,('0x0A43','r24'),('0x0A43','r1'))]:
        view = copy(img)
        view.code = img.code.copy()
        n,op,args,comment = view.code[pc]
        assert args == old
        view.code[pc] = (n,op,new,comment)
        c = Cpu(view).command(400)
        assert c.trace[-1][0]==0x24b3a and c.state()==held
        assert any(p==DRAIN for p,_,_ in c.trace)==(pc==0x182f6)
        controls.append('mutatedOperandAt'+hex(pc))
    return controls


def dispatch(img, chain, tail):
    c = Cpu(img).command(400)
    assert c.state()==(-1,0,0,0,1,1,7) and c.trace[-1][0]==0x24b3a
    pcs = [p for p,_,_ in c.trace]
    end = pcs.index(0x24b0e)
    assert (end,c.trace[end][1],c.cy)==(114,180,423)
    assert c.trace[end-1][0]==0x24b0c and c.trace[end][2] and c.trace[-1][2]
    assert all(not flag for _,_,flag in c.trace[end+1:-1])
    out = {}
    for start in [0x5d60,0x612e,0x6136,0x24abe,0x24b0c,0x24b0e]:
        # Execution of 'start' has begun. Include the admission point
        # immediately before CLI. RETI guarantees at least one resumed
        # instruction, so at most one top-level chain per boundary.
        idx = pcs.index(start)
        count = end-idx
        own = c.cy-c.trace[idx][1]
        out[hex(start)] = dict(throughRestoreOwn=own, preCliBoundaries=count,
                               throughRise=own+count*chain+tail)
    return out


def main(source, archive):
    if not __debug__:
        raise SystemExit('assertions required')
    with archive.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==DIGEST
    with ZipFile(archive) as z:
        info = json.loads(z.read('summary.json'))
        assert info['sha']=='92c853c816a87ebafe1fb12def40e025cdf3eb31'
        assert info['host_requested'] and not info['failures']
        assert hashlib.sha256(z.read(BOARD+'/build/Repetier.ino.elf')).hexdigest()==ELF
        img = cold_boot.linked.Image(archive,BOARD)
        sites, held, negatives = callers(img), idle_witness(img), controls(img)
        times, count = fragments(img)
        a,idle = pricing(source,z)
    # From the SREG restore: at most 2 ticks + visibility to the first
    # compare, 41 + visibility after the DIR sample. No new E writer.
    second = 3*64 + a['pendingToSelectionUpperCycles'] + 141 + 42*64 + a['pendingToSelectionUpperCycles']
    tail = second+117
    assert tail==11064 and times['0x24b74']==243 and count==1792
    print(json.dumps(dict(board=BOARD, build=2994, commit=info['sha'], archive=DIGEST, elf=ELF,
        conditional=True, releaseProof=False, sites=sites, fixture=held, controls=negatives,
        fragments=count, fromCliThroughRestore=times, fromRestoreToRise=tail,
        fromRestoreThroughStepReti=second+233,
        unchangedThroughFinalCooldownReti=second+186+38*64+a['pendingToSelectionUpperCycles']+147,
        fromCliToRise={k: v+tail for k,v in times.items()},
        selectionWithEeprom=a['pendingToSelectionUpperCycles'], premises=a['premises'],
        idleTimer1=idle, settledM400=dispatch(img,idle['oneChain'],tail),
        scope='Held reverse singleton, I=36, no cooldown, unchanged arm and ownership. '
              'Before CLI only the given M400 path with each Timer1 visiting onIdleTick. '
              'No bound on arrival of a handoff, completion of command, or arbitrary queue.'),
        indent=2,sort_keys=True))


if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
