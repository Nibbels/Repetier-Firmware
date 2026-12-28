"""X44 #2995, TX at Timer1 entry, serial reset exits and Z queue wait.

Same nonterminal scope as solo_tx_dms_zstage. Auxiliary entry hypotheses
are evaluated separately, never applied to the unrestricted case.
"""
from collections import Counter
from contextlib import contextmanager
from functools import cache, partial
import json
from pathlib import Path
import runpy
from struct import unpack_from
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_auto_cost as scan
import solo_m400_timing as m
import solo_pair_audit_admission as admission
import solo_tx_cmp_wait as wait
import solo_tx_dms_zstage as prior
import solo_tx_prices as prices

dms, chain, clock = prior.dms, prior.chain, prior.clock
RESET = {0x70a0, 0x70a2, 0x33532, 0x33534}


def reject_changes(check, ins, changes):
    for pc,operand in changes.items():
        width,opcode,_ = ins[pc]
        try:
            check(ins | {pc:(width,opcode,operand)})
        except AssertionError:
            continue
        raise AssertionError(('accepted operand',hex(pc)))


def z_anchors(ins, irq):
    # wait.bounds pins the full arithmetic, the unchanged inputs and
    # the argument at 31060. Check both branch conditions independently.
    op = partial(dms.axes.op, ins)
    for p, code, dst in ((0xec8a, 'breq', 0xecc4), (0xecc0, 'brlt', 0xecc4),
                         (0xecc2, 'rjmp', 0xebec), (0x2842e, 'brcc', 0x28440)):
        assert ins[p][1] == code and irq['target'](ins[p][2]) == dst
    assert [op(p) for p in (0xec48, 0xec88, 0xec96, 0xec9a, 0x3105c, 0x3105e)] == [
        ('lds','r18, 0x0488'), ('and','r18, r18'), ('lds','r24, 0x0484'),
        ('lds','r25, 0x0485'), ('movw','r24, r6'), ('movw','r22, r4')]
    assert [op(p) for p in range(0xecb4,0xecc0,2)] == [
        ('ldi','r27, 0x00'), ('ldi','r26, 0x00'), ('cp','r24, r12'),
        ('cpc','r25, r13'), ('cpc','r26, r14'), ('cpc','r27, r15')]
    assert [op(p) for p in range(0x28416,0x2842e,2)] == [
        ('movw','r12, r22'), ('movw','r14, r24'), ('ldi','r18, 0x0f'),
        ('add','r12, r18'), ('adc','r13, r1'), ('adc','r14, r1'), ('adc','r15, r1'),
        ('ldi','r31, 0x1f'), ('cp','r12, r31'), ('cpc','r13, r1'),
        ('cpc','r14, r1'), ('cpc','r15, r1')]
    # This identifies direct writers, without assuming that every
    # calibration leaves the ELF initializer in force.
    writes = {p for p in ins if ins[p][1]=='sts' and
              int(op(p)[1].split(',')[0],16) in (0x484,0x485)}
    assert writes == {0x272a4,0x272a8}
    assert [op(p) for p in range(0x27232,0x27242,4)] == [
        ('lds',f'r{i+4}, 0x{0x491+i:04x}') for i in range(4)]
    assert [op(p) for p in (0x27278,0x2727a,0x2727c)] == [
        ('movw','r24, r6'), ('movw','r22, r4'), ('call','0x3be38')]
    assert [op(p) for p in range(0x27280,0x2728c,2)] == [
        ('lsr','r23'), ('ror','r22')]*2 + [('in','r24, 0x3f'), ('cli','')]
    assert [op(p) for p in (0x272a4,0x272a8,0x272ac)] == [
        ('sts','0x0485, r23'), ('sts','0x0484, r22'), ('out','0x3f, r24')]


def z_prices(ins, irq, price, pos, homed):
    z_anchors(ins, irq)
    reject_changes(partial(z_anchors,irq=irq),ins,{
        0xec96:'r24, 0x0485',0x2841a:'r18, 0x0e',0x28424:'r31, 0x20',0x27284:'r22'})
    # The unsigned addition by 15 modulo 2**32 is bijective. Enumerate
    # its entire preimage of [0,31) (fall-through of 2842e). There is no
    # INT_MIN issue in this set. Even the smallest proposed threshold
    # rules out the signed BRLT at ecc0 on the enabled wait path.
    inverse = [((y-15+2**31) % 2**32)-2**31 for y in range(31)]
    assert inverse == list(range(-15,16))
    assert not any(15 < abs(p) for p in inverse) and any(14 < abs(p) for p in inverse)
    rates = {}
    for kind, choices in (('pos', pos), ('homed', homed)):
        rates[False,kind] = price(choices | {0xec8a:0xecc4})
        rates[True,kind] = price(choices | {0xec8a:0xec8c,0x2842e:0x28440})
    assert rates == {(False,'pos'):603, (True,'pos'):617,
                     (False,'homed'):598, (True,'homed'):618}
    assert max(409,522,592,*rates.values()) == 618
    return rates


def uart_anchors(code, sites):
    tracked = {0x66a,0x66b,0x628,0x629}
    assert not any(tracked & targets for targets in admission.mask.objects.expected().values())
    word = admission.irq.word
    stores = {(v,p,word(code,p+2)) for v,pcs in sites.items() for p in pcs
              if word(code,p) & 0xfe0f == 0x9200 and word(code,p+2) in tracked}
    assert stores == {(26,0x29f44,0x66b),(26,0x29f5e,0x629),(25,0x29f90,0x629)}
    # Empty clears UDRIE0. Otherwise write UDR0, increment tail mod 64
    # and compare the new tail with the marker only if bit 7 was set.
    assert code[0x29f06:0x29f1c].hex() == '80916b0690916a06891310c08091c1008f7d8093c100'
    assert code[0x29f32:0x29f64].hex() == (
        'e82ff0e0e65df94f90819093c6008f5f8f7380936b069091290697ffe6cf'
        '909128068913e2cf809129068f7780932906dccf')
    # Both RX writes preserve bit 7, OR-ing UCSR0A & 0x1c or 1.
    assert code[0x29f84:0x29f94].hex() == '909129068c71892b79f0981380932906'
    assert code[0x29fbc:0x29fc4].hex() == '809129068160e6cf'
    assert 74 + (2-1-2) + 2+1+2 == 78  # SBRS skip, LDS, CPSE, RJMP
    assert 78 + (2-1-2) + 2+1+2+2 == 84


def tx_bound(enabled, head, tail, marker):
    """Cap any nested UDRE from this snapshot. None means bit 7 clear."""
    assert 0 <= head < 64 and 0 <= tail < 64
    assert marker is None or 0 <= marker < 64
    if not enabled:
        return 0
    count = (head-tail) & 63
    if not count:
        return 61
    if marker is None:
        return 74
    distance = (marker-tail) & 63
    return 84 if 0 < distance <= count else 78


def ring():
    # Quotient by translation on Z/64Z. No assumption that the marker
    # refers to a fully published prefix. Take any earlier UDRE count.
    totals = Counter()
    for head in range(64):
        for marker in (None,*range(64)):
            cap = tx_bound(True,head,0,marker)
            assert not tx_bound(False,head,0,marker)
            tails = []
            flag = marker is not None
            for tail in range(1,head+1):
                hit = flag and tail == marker
                tails.append(84 if hit else 78 if flag else 74)
                flag &= not hit
            assert cap == max([61] + tails)
            totals[cap] += 1
    assert totals == {61:65,74:63,78:2016,84:2016}
    return totals


def reset_anchors(ins, target):
    op = partial(dms.axes.op,ins)
    assert [op(p) for p in (0x70a0,0x70a2,0x70a4,0x70a8,0x70aa,0x70ce,0x70d0)] == [
        ('in','r25, 0x3f'), ('cli',''), ('lds','r24, 0x0aa2'), ('subi','r24, 0x01'),
        ('cpi','r24, 0x06'), ('out','0x3f, r25'), ('ret','')]
    assert [op(p) for p in (0x33532,0x33534,0x3353e,0x33542)] == [
        ('in','r28, 0x3f'), ('cli',''), ('call','0x70a0'), ('out','0x3f, r28')]
    for p, code, dst in ((0x70ac,'brcs',0x70ce), (0x70ba,'call',0x36e7e),
                         (0x70c4,'rjmp',0x70c4), (0x70cc,'rjmp',0x70cc)):
        assert ins[p][1] == code and target(ins[p][2]) == dst
    assert [op(p) for p in (0x36e7e,0x36e82,0x70ca)] == [
        ('sts','0x006f, r1'), ('sts','0x006e, r1'), ('eicall','')]


def reset_curves(ins, labels, contexts, closed, sites, cost, target, cumulative):
    from pwm_sample_state import edge_cycles
    reset_anchors(ins,target)
    reject_changes(partial(reset_anchors,target=target),ins,{
        0x70aa:'r24, 0x05',0x3353e:'0x70a2',0x36e7e:'0x006e, r1',0x36e82:'0x006f, r1'})
    # The upstream terminal_reset_proof has classified the two endpoints
    # after checking the whole machine cut in every entering context.
    # Require the only alternatives after 70ae to be those endpoints.
    pc = lambda u:u[0][0]
    masked = (0x70a0,0)
    assert masked in closed
    touched = set()
    for c in contexts.values():
        g = c['graph']
        for u in g:
            if pc(u) != 0x70ac:
                continue
            assert not u[1] and {pc(v) for v in g[u]} == {0x70ae,0x70ce}
            todo = [v for v in g[u] if pc(v)==0x70ae]
            seen = set()
            while todo:
                v = todo.pop()
                assert not v[1] and (v not in c['calls'] or c['calls'][v] in closed)
                if v not in seen:
                    seen.add(v)
                    todo.extend(g[v])
            assert {pc(v) for v in seen if not g[v]} == {0x70c4,0x70ca}
            touched.add(pc(u))
    assert touched == {0x70ac}
    # Count the actual returning branch in the masked serial caller.
    h = contexts[masked]['graph']
    u = contexts[masked]['entry']
    returning = 0
    for p in (0x70a0,0x70a2,0x70a4,0x70a8,0x70aa,0x70ac,0x70ce):
        assert pc(u)==p and p not in sites and u not in contexts[masked]['calls']
        v, = (v for v in h[u] if pc(v)!=0x70ae)
        returning += edge_cycles(ins,cost,target,u[0],v[0])
        u = v
    assert pc(u)==0x70d0 and not h[u]
    returning += cost('ret')
    assert returning==14
    nodes = [(pc(u), c['calls'].get(u), u[1]) for c in contexts.values() for u in c['graph']]
    result = {}
    def collect(edges, blocked, charge, limit):
        assert len(edges) == len(nodes) == 107545 and limit==7
        assert {k for p,k,on in nodes if p==0x3353e}=={masked}
        @cache
        def walk(i,k):
            if k==0 and not blocked[i]:
                return 0
            p,child,_ = nodes[i]
            body = returning if p==0x3353e else closed.get(child,0)
            assert edges[i]
            tails = []
            for j in edges[i]:
                q = nodes[j][0]
                if p == 0x70ac and q == 0x70ae:
                    continue
                tails.append(edge_cycles(ins,cost,target,(p,),(q,))+walk(j,k-int(not blocked[i])))
            return body + 4*(p in sites) + max(tails)
        for p in RESET:
            starts = [i for i,(q,_,on) in enumerate(nodes) if q==p and on]
            assert starts and all(not blocked[i] for i in starts)
            result[p] = tuple(max(walk(i,n) for i in starts) for n in range(1,8))
        return []
    with patch.dict(cumulative.__globals__,bounds=collect):
        cumulative(ins,contexts,cost,closed,limit=7)
    return result


def terminal_profiles(row,active,returns,pending,gap,*,first_zero_gap=None):
    """No selection after CLI on a reset path. Keep the whole old cap.

    A fresh Timer1 can still preempt at the preceding IN's successor.
    Under the existing null-slot bound it cannot return by selection 7.
    """
    assert not returns and first_zero_gap is None
    yield row
    if row[0]==1:
        yield tuple(1+x for x in active)
        yield tuple(1+x for x in pending)


def settle(curves,case):
    name,tx,first,pairs,table,adjusted,short,fresh,rows,fees,costs,inside,gap,pending = case
    group = {k:b for k,b in pairs.items() if k[0] in clock.WAIT and k[1] in RESET}
    assert clock.WAIT <= dms.NULL and not RESET & adjusted.keys()
    if not group:
        return dict(pairs)
    for _,p in group:
        assert (table[p][0]==1)==(p in (0x70a0,0x33532))
    def evaluate(tab):
        return chain.check(group,rows,fees,tab,short,{},costs,gap,pending,
                           allowed=partial(prices.allowed,tx=tx,earliest=first),prefixes=inside)
    normal = evaluate(curves)
    with patch.object(chain,'walks',terminal_profiles):
        terminal = evaluate(table)
    rest = dict(pairs)
    for k,b in group.items():
        left = b & (normal.get(k,0) | terminal.get(k,0))
        if left:
            rest[k] = left
        else:
            del rest[k]
    return rest


def conditional_tx(case,cap):
    _,tx,first,pairs,*_ = case
    assert cap in (0,61,74,78,84) and cap<=tx
    if not cap:
        return {}
    if cap==tx:
        return pairs
    def allowed(times,b):
        # Both solvers in prices.allowed use only tx + times[j]. Keep
        # their absolute tick identical without introducing new TX modes.
        assert all(t+cap>0 for t in times)
        adjusted = tuple(t+cap-84 for t in times)
        result = prices.allowed(adjusted,b,tx=84,earliest=first)
        if cap==74:
            assert result == prices.allowed(times,b,tx=74,earliest=first)
        return result
    return {k:v for k in pairs if (v:=scan.windows(case,k,allow=allowed)(0))}


def conditional_z(case,bound):
    name,tx,first,pairs,table,adjusted,short,fresh,rows,fees,costs,inside,gap,pending = case
    assert bound==618
    expected = {0xec24:{1:bound+1},0xec26:{0:bound}}
    group = {k:b for k,b in pairs.items() if k[0] in expected}
    # Reprice from scratch. In particular do not add an earlier 1-clock
    # reentry discount proved only for the old 625 clock envelope.
    out = chain.check(group,rows,fees,table|adjusted,short,{},expected,gap,pending,
                      allowed=partial(prices.allowed,tx=tx,earliest=first),prefixes=inside)
    return {k:v for k,b in pairs.items() if (v:=b & out.get(k,0) if k in group else b)}


def counts(pairs):
    return [len(pairs),sum(b.bit_count() for b in pairs.values())]


class Audit:
    def __init__(self,archive,observer):
        self.archive,self.observer = archive,observer
        self.curves,self.z = None,None

    def _z(self,*args):
        self.z = z_prices(*args)
        if self.observer:
            self.observer(*args)

    def _fg(self,*args):
        self.curves = reset_curves(*args)
        assert self.curves == {0x70a0:(1,14,19,21,22,31,32),0x70a2:(13,18,20,21,30,31,33),
                               0x33532:(1,63,68,73,75,80,85),0x33534:(62,67,72,74,79,84,86)}

    @contextmanager
    def observe(self):
        """Share the two large CFGs of an in-progress complete verification."""
        original,fg = wait.bounds,dms.moving.foreground
        def timer(*args,observe=None):
            if hasattr(self.observer,'graph'):
                self.observer.graph(*args[:5])
            def both(*prices):
                self._z(*prices)
                if observe:
                    observe(*prices)
            return original(*args,observe=both)
        def foreground(curves,*args):
            self._fg(*args)
            return fg(curves,*args)
        with patch.object(wait,'bounds',timer),patch.object(dms.moving,'foreground',foreground):
            yield
        assert self.z and self.curves

    def inspect(self,root):
        """Rebuild the local proofs alone when the case inputs are cached."""
        import solo_adc_queue as queue
        fresh,refine = queue.fresh,queue.refine
        def timer(g,start,ins,cost,target):
            fresh(g,start,ins,cost,target)
            irq = runpy.run_path(str(root/'tools/task0034/irq-mask-cfg.py'))
            slots = dms.moving.slots.bounds(g,start,ins,irq)
            if hasattr(self.observer,'graph'):
                self.observer.graph(g,start,ins,irq,slots)
            wait.bounds(g,start,ins,irq,slots,self.archive,observe=self._z)
        def fg(*args):
            refine(*args)
            self._fg(*args)
        with patch.object(queue,'fresh',timer),patch.object(queue,'refine',fg):
            queue.run(root,self.archive)
        assert self.z and self.curves

    def refine(self,*case):
        assert self.z and self.curves
        name,tx,first,pairs,*args = case
        assert tx in (74,84)
        rest = settle(self.curves,case)
        current = (name,tx,first,rest,*args)
        variants = {}
        last = {}
        for cap in (0,61,74,78,84):
            if cap>tx:
                break
            result = conditional_tx(current,cap)
            assert all(b and not b & ~result.get(k,0) for k,b in last.items())
            variants[str(cap)] = counts(result)
            last = result
        z = conditional_z(current,max(self.z.values()))
        assert all(b and not b & ~pairs[k] for k,b in rest.items())
        report = dict(before=counts(pairs), after=counts(rest), conditionalTx=variants,
                      conditionalZ15=counts(z), releaseProof=False)
        return rest,report


def prepare(archive,root=None,*,observe=None):
    if not __debug__:
        raise RuntimeError('Assertions required')
    archive = Path(archive).resolve()
    # The earlier Arduino archive has the identical X44 ELF and HEX.
    assert admission.irq.PINS[0][1:] == (m.ELF,m.HEX)
    with patch.object(admission.irq,'REV',m.COMMIT):
        sites = admission.invariant(archive,(m.ARCHIVE,m.ELF,m.HEX))
    prices.linked(archive)
    with ZipFile(archive) as z:
        elf = z.read(admission.irq.BOARD+'/build/Repetier.ino.elf')
    code = elf[148:247464]
    uart_anchors(code,sites)
    for pc in (0x29f08,0x29f46,0x29f5c,0x29f88):
        changed = bytearray(code)
        changed[pc] ^= 1
        try:
            uart_anchors(changed,sites)
        except AssertionError:
            continue
        raise AssertionError(('accepted byte',hex(pc)))
    assert unpack_from('<H',elf,247464+0x484-0x200)==(320,)
    assert unpack_from('<f',elf,247464+0x491-0x200)==(1280.0,)
    ring()
    audit = Audit(archive,observe)
    if root is not None:
        audit.inspect(Path(root).resolve())
    return audit


if __name__=='__main__':
    if len(sys.argv)!=4:
        raise SystemExit('Use python3 -B solo_auto_uart.py source observer 2995.zip')
    root,observer,archive = (Path(s).resolve() for s in sys.argv[1:])
    audit = prepare(archive)
    def report(*case):
        rest,stats = audit.refine(*case)
        print('AUTO_UART',*case[:3],json.dumps(stats,sort_keys=True),flush=True)
    with audit.observe():
        prior.run(root,observer,archive,follow=report)
