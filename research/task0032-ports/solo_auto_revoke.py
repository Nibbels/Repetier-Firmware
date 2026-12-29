"""X44 #2995, one observation and one matching sample across both revocations.

Apply after solo_auto_ticket and solo_auto_scanentry. The broad mode keeps a
possible lease failure on either channel. Only recent excludes 0xdc16.
"""
from functools import cache,partial
from solo_auto_uart import dms,reject_changes
import solo_auto_ticket as ticket

STARTS = {0xdc9c:0xdcae,0xf08c:0xf0a2,0x2b4f8:0x2b50e}


def anchors(ins):
    op = partial(dms.axes.op,ins)
    assert [op(p) for p in (0x2b444,0x2b44a,0x2b44e,0xdc9e,0xdca0,0xdca4,0xdca6)]==[
        ('call','0x1ebce'),('call','0x1ec84'),('jmp','0xdc98'),('ldi','r24, 0x00'),
        ('call','0xdc1e'),('ldi','r24, 0x01'),('call','0xdc1e')]
    assert [op(p) for p in (0xdc42,0xdc44,0xdc46,0xdc48,0xdc4a,0xdc4c,0xdc4e,0xdc50,
                             0xdc5a,0xdc5c,0xdc7c)]==[
        ('mov','r24, r29'),('ldi','r25, 0x00'),('movw','r30, r24'),
        ('subi','r30, 0x74'),('sbci','r31, 0xf7'),('ld','r18, z'),('sbrs','r18, 4'),
        ('rjmp','.+6'),('andi','r18, 0xa7'),('st','z, r18'),('st','z, r1')]
    assert [op(p) for p in (0xdc26,0xdc30,0xdc76,0xdc78,0xdc7a,0xdc82)]==[
        ('mov','r29, r24'),('cpi','r24, 0x01'),('subi','r24, 0x14'),
        ('sbci','r25, 0xf8'),('movw','r30, r24'),('cpi','r29, 0x01')]
    assert [op(p) for p in (0xdb50,0xdbc2,0xdbc6,0xdbd2,0xdc16,0xdcaa,0xdcac)]==[
        ('sts','0x0809, r24'),('lds','r25, 0x0809'),('cpse','r25, r1'),
        ('lds','r25, 0x07ec'),('call','0xdb4e'),('out','0x3f, r28'),('pop','r28')]
    # All three prefixes use at most two clocks to the first
    # selection and three to the second. The short branches bypass
    # CLI and reach seven selections in at most 13 clocks.
    assert [op(p) for p in (0xdc98,0xdc9a,0xf086,0xf088,0x2b4f4)]==[
        ('push','r28'),('in','r28, 0x3f'),('sbrc','r24, 1'),('rjmp','.+28'),('breq','.+24')]
    # Both enabled callers of revokeAllHeaters (solo_tx_heat_off).
    for p in (0x277e4,0x27de6):
        assert [op(p+d) for d in (0,4,6,8,10)]==[
            ('call','0xdc98'),('ldi','r22, 0x00'),('ldi','r23, 0x00'),
            ('movw','r24, r22'),('call','0xabde')]
    assert op(0xabde)==('push','r12')
    for p,r in ((0xf08c,29),(0x2b4f8,14)):
        assert [op(p+d) for d in (-2,0,12,16,18)]==[
            ('in',f'r{r}, 0x3f'),('cli',''),('call','0x2b444'),
            ('out',f'0x3f, r{r}'),('call','0x2b4ca')]
    assert [op(p) for p in (0x2b4ca,0x2b4cc,0x2b4ce,0x2b314,0x2b316,0x2b318)]==[
        ('ldi','r24, 0xbe'),('ldi','r25, 0x02'),('call','0x2b314'),
        ('push','r28'),('push','r29'),('movw','r28, r24')]


def solve(ins,irq,g,c,start,*,tight,recent):
    from pwm_sample_state import edge_cycles
    stop = STARTS[start]
    def price(clear,skip,allowed):
        @cache
        def visit(p,channel=0):
            if p==stop:
                return 0
            if not g[p]:
                assert ins[p][1]=='ret'
                return irq['cost']('ret')
            choices = {}
            if tight:
                # The two immediate arguments, the zero from the first
                # revoke and the failure latch as in solo_tx_fg_lease.
                if channel==1:
                    choices.update({0xdc2c:0xdc36,0xdc80:0xdc90})
                if channel==2:
                    choices.update({0xdc2c:0xdc2e,0xdc32:0xdc34,0xdc80:0xdc82,
                                    0xdc84:0xdc94,0xdbd8:0xdbf4})
                    if allowed==1:
                        choices[0xdbc6]=0xdbc8
                if clear==channel or (start in (0xdc9c,0xf08c) and channel):
                    choices[0xdc4e]=0xdc50
                choices.update(skip)
            if p==0xdc16 and (recent or tight and channel!=allowed):
                return None
            body = 0
            if p in c and p not in (0x2b50a,0xf09e):
                body = visit(c[p],{0xdca0:1,0xdca6:2}.get(p,channel))
                assert body is not None
            tails = [edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))+t
                     for q in g[p] if q==choices.get(p,q) and (t:=visit(q,channel)) is not None]
            return body+max(tails) if tails else None
        return visit(start)
    return max(price(n,s,a) for n in (1,2) for s in ({0x1ebd4:0x1ebdc},{0x1ebf2:0x1ebfa})
               for a in ((0,) if recent else (1,2)))


def live(graph):
    starts = [(p+4,ends) for p,(_,_,ends) in ticket.STOPS.items()]
    starts += [(0x1f548,set()), (0xdcb0,{0xdcc6}), (0x2b314,{0x2b31a}),
               (0x2aff0,{0x2b04c}), (0xe3de,{0xe40e}), (0xdc1e,{0xdc5c})]
    seen = set()
    for p,ends in starts:
        seen.update(ticket.reachable(graph,p,ends))
    return seen


def prepare(ins,irq,g,c):
    anchors(ins)
    reject_changes(anchors,ins,{0xdc9e:'r24, 0x01',0xdca4:'r24, 0x00',0xdc4e:'r18, 3',
        0xdc48:'r30, 0x73',0xdc5a:'r18, 0xff',0xdc7c:'z, r24',0xdb50:'0x0808, r24',
        0xdc26:'r29, r25',0xdc30:'r24, 0x02',0xdc76:'r24, 0x13',0xdc78:'r25, 0xf7',
        0xdc7a:'r30, r22',0xdc82:'r29, 0x02',0x277e4:'0xdc9c',0x27df0:'0xdc98',
        0x2b444:'0x1ebfc',0xf09e:'0x2b444',0x2b50a:'0x2b444'})
    assert g[0xf086]=={0xf088,0xf08a} and g[0xf088]=={0xf0a6}
    assert g[0x2b4f4]=={0x2b4f6,0x2b50e}
    from pwm_sample_state import edge_cycles
    def short(p,k):
        if not k:
            return 0
        assert ins[p][1] not in ('out','cli','sei','ret')
        if p in c:
            assert k==1
        return max(edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))+short(q,k-1)
                   for q in g[p])
    assert 3+short(0xf0a6,5)<=13 and 2+short(0x2b50e,6)<=13
    for x in range(256):
        # Match implies Reserved at every observed byte. Publication,
        # expiry, release, invalidation and consumption preserve it.
        def valid(b):
            return not b&16 or bool(b&8)
        if valid(x):
            assert all(valid(y) for y in (x&4,x&0x23,x&0xcc,x&0xa7,x&0x4c,
                                          x&0xfd,x|0x1c,x|64,x|32,x|3))
    # The direct CLI under an enabled caller cannot occur inside a
    # reservation. dc98 itself is reachable via a masked call in the
    # thermal confirmation. Keep one Match in that third context.
    seen = live((None,g,None,c))
    assert {0x2b4f8,0xdc98}<=seen
    assert not seen & {0xf086,0xf08a,0xf08c,0x277e4,0x27de6}
    result = {}
    for mode,recent in [('broad',False),('recent',True)]:
        raw,cap = [{p:solve(ins,irq,g,c,p,tight=tight,recent=recent)
                    for p in STARTS} for tight in (False,True)]
        assert list(raw.values())==([286,447,447] if recent else [340,501,501])
        assert list(cap.values())==([261,420,424] if recent else [288,447,451])
        result[mode]=cap
    return result


def restrict(proof,case):
    table = case[4].copy()
    for cli,cost in proof[case[0]].items():
        # Count the post-SREG instruction (POP or CALL) in solve. After
        # POP and RET both enabled callers share the same five costs.
        offsets = (0,5,6,7,8,13,15) if cli==0xdc9c else (0,1,2,7,9,11,12)
        for pc,prefix in ((cli,()),(cli-2,(1,)),(cli-(6 if cli==0xf08c else 4),(2,3))):
            if pc not in table:
                assert all(p!=pc for _,p in case[3])
                continue
            assert pc not in case[5]
            cap = prefix+tuple(max(prefix,default=0)+cost+d for d in offsets)
            table[pc]=tuple(min(a,b) for a,b in zip(table[pc],cap))+table[pc][len(cap):]
            assert len(table[pc])==7
    return (*case[:4],table,*case[5:])
