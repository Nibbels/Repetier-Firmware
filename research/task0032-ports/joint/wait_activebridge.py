"""X44 #2995, from the end of stopForForegroundFault to the next handoff."""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeafter as after

fault = after.lease.fault
TAIL,HEAD = 0x9f8c,0x36304
PANEL = {0x9ede,0x9ef4}
SKIP = PANEL|{0x9e54,0x9ec0,0x9ecc,0x9f46,0x9f56,0x9f6e,0x36360,0x36386}
CALLS = SKIP|{0x9e04,HEAD,0x3634e,0x36410}
SAVES = {0x1e5c0:(0x1e5e2,25),0x22262:(0x22270,28)}
NEXT = {0x2b740,0x30728}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0x7118,'ldi r24, 0x00')
    row(0x27810,'in r28, 0x3f','cli ')
    row(0x2782e,'ldi r24, 0x03','sts 0x0aa2, r24')
    assert all('r28' not in op(p)[1] for p in ins if 0x27812<=p<0x27844)
    assert [op(p)[0] for p in range(0x9f7c,TAIL,2)]==['pop']*8
    row(0x711a,'call 0x2780a','lds r25, 0x0aa2','subi r25, 0x01','ldi r24, 0x01',
        'cpi r25, 0x06','brcs .+2','ldi r24, 0x00','pop r28','ret ')
    row(TAIL,'jmp 0x70ea')
    for p in SKIP:
        row(p+4,'cpse r24, r1')
    for p,name in ((0x9e08,'breq'),(0x3631a,'brne'),(0x36334,'breq'),
                   (0x36352,'breq'),(0x363dc,'breq'),(0x8ff2,'breq')):
        assert op(p)==('and','r24, r24') and op(p+2)[0]==name
    # Re-entry via 9df2 with terminal 3, 5 or 6. The transport tick
    # returns via f280 in both cases, regardless of transportFailed().
    row(0x70f0,'lds r24, 0x0aa2','cpi r24, 0x01','brne .+14')
    for p in (0x7106,0xf260,0x1e684):
        row(p,'lds r24, 0x0aa2','subi r24, 0x01','cpi r24, 0x06')
        assert op(p+8)[0]=='brcs'
    row(0x1e69c,'ldi r24, 0x01','ret ')
    row(0x36418,'call 0x1e684','mov r15, r24','cpse r24, r1')
    row(0x3645e,'cpse r15, r1')
    row(0x70d4,'lds r28, 0x04d0','and r28, r28','breq .+8')
    row(0x70e0,'call 0x2b740','mov r24, r28','pop r28','ret ')
    for p,(out,reg) in SAVES.items():
        row(p-2,f'in r{reg}, 0x3f','cli ')
        row(out,f'out 0x3f, r{reg}')


def destinations(g,c,ins,gates):
    """Match every RET to its continuation. JMP creates no return word."""
    seen = set()
    @cache
    def visit(p,stack,locked=0):
        assert len(stack)<12
        if p not in NEXT:
            seen.add(p)
        if p in NEXT or (not g[p] and not stack):
            assert not locked and (p in NEXT or ins[p][1]=='ret')
            return {(p,())}
        name = ins[p][1]
        if name=='cli':
            assert not locked and p in SAVES
            locked = p
        elif name=='out':
            assert locked and SAVES[locked][0]==p
            locked = 0
        if p in c:
            cont, = g[p]
            return visit(c[p],stack+(cont,),locked)
        if not g[p]:
            assert name=='ret'
            return visit(stack[-1],stack[:-1],locked)
        to = (gates[p],) if p in gates else g[p]
        assert set(to)<=g[p]
        choices = set().union(*(visit(q,stack,locked) for q in to))
        if name=='cli':
            return {(q,(p,*m)) for q,m in choices}
        return choices
    return {p:visit(0x711e,(p+4,) if p!=TAIL else ()) for p in CALLS|{TAIL}},seen


def linked(ins,irq,g,r,c):
    local = after.foreground(ins,irq,g,r,c)
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x7124:'r24, 0x00',TAIL:'0x70ec',0x1e5e2:'0x3f, r28',
                                     0x22270:'0x3f, r25',0x3645e:'r24, r1'})
    assert r[0x711a]=={0x7118} and r[0x27812]=={0x27810}
    assert g[0x711a]=={0x711e} and r[0x70ea]==CALLS|{TAIL}
    assert g[TAIL]=={0x70ea} and {p for p in c if c[p]==0x70ea}==CALLS
    assert all(g[p]=={p+4} for p in CALLS)
    assert len(r[0x9df2])==21 and all(c[p]==0x9df2 for p in r[0x9df2])
    gates = {p+4:p+6 for p in SKIP}
    gates.update({0x7128:0x712c,0x9e0a:0x9e0c,0x3631c:0x36320,0x36336:0x36338,
        0x36354:0x36356,0x363de:0x363e0,0x70f6:0x7106,0x710e:0x711e,0xf268:0xf280,
        0x1e68c:0x1e69c,0x3641e:0x36420,0x3645e:0x36460,0x8ff4:0x9014})
    exits,seen = destinations(g,c,ins,gates)
    from pwm_sample_state import edge_cycles
    op = partial(fault.dms.axes.op,ins)
    assert gates.keys()<=seen and not {0x70fa,0x711a,0x364c2,0x363fa}&seen
    assert max(edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
               for p in seen for q in g[p])<=5 and irq['cost']('ret')==5
    assert not {p for p in seen if ins[p][1] in ('sei','bset','bclr','reti','st','std','sbi','cbi')}
    assert all(int(op(p)[1].split(',')[0],16)>=0x200 and not op(p)[1].startswith('0x0aa2,')
               for p in seen if ins[p][1]=='sts')
    assert all(op(p)[1].split(',')[0]!='r15' for p in seen if 0xf3ec<=p<=0xf40a)
    # The saved status is not touched between IN and OUT. The only nested
    # call in either interval, stopDirectMove, uses r24/r25 only.
    for p,(out,reg) in SAVES.items():
        assert r[p]=={p-2} and g[out]=={out+2}
        masked = fault.ticket.reachable((None,g,r,c),p,{out})
        assert all(f'r{reg}' not in op(k)[1] for k in masked)
    assert {p for p in seen if ins[p][1]=='out'}=={0x1e5e2,0x22270}
    assert [op(p) for p in (0x1e5e4,0x22272)]==[('sts','0x0c25, r1'),('pop','r28')]
    assert exits[TAIL]=={(0x712e,())}
    for p in CALLS:
        assert exits[p]==({(0x9f1c,()),(0x9f1c,tuple(SAVES))} if p in PANEL
                           else {(q,()) for q in NEXT}),hex(p)
    charge,_ = after.lease.s.charges(ins,irq,g,r,c)
    masks = [charge(p,end=out+2) for p,(out,_) in SAVES.items()]
    assert masks==[20,38] and sum(k-5 for k in masks)<local['extra']==114
    return dict(addresses=len(seen),calls=len(CALLS),tail=hex(TAIL),periodicCallers=len(r[0x9df2]),
                panel=masks,extra=local['extra'],next=sorted(map(hex,NEXT)))


def run(root,archive):
    result = after.check()
    with patch.object(fault,'check_graph',linked):
        result['bridge'] = fault.prepare(archive,root)
    return result


if __name__=='__main__':
    print('WAIT_ACTIVEBRIDGE',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
