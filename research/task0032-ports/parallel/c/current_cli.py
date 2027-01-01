"""X44 f37aed6b. First choice after IN, before the second CLI. #3006.zip #1442.zip."""
from hashlib import file_digest
from heapq import heappop, heappush
from pathlib import Path
import sys
from unittest.mock import patch

from . import current_guard as guard, current_floor as ack, current_cut as cut
from edge_floor import clocks

CLI = guard.SECOND-2
PLAN, TX, SPAN = 2132, 74, 115
PUB59 = 18709  # current_floor.check, successful first attempt


def planner(img):
    """Minimum to IN inclusive. Follow both outcomes and match helper returns."""
    code = {pc:row[:3] for pc,row in img.code.items()}
    todo,seen = [(0,guard.ENTRY,(),'')],set()
    costs = []
    while todo:
        t,pc,stack,saved = heappop(todo)
        key = pc,stack,saved
        if key in seen:
            continue
        seen.add(key)
        assert len(stack)<16
        size,op,args = code[pc]
        nxt = pc+size
        if pc==CLI-2:
            assert not saved and not stack and (op,args)==('in',('r25','0x3f'))
            costs.append(t+1)
            continue
        # I starts enabled. Track all SREG saves until their matching OUT.
        assert op not in ('sei','reti','ijmp','eijmp','icall','eicall','bset','bclr')
        assert op!='sts' or int(args[0],0)!=0x5f
        if op=='in' and args[1]=='0x3f':
            assert not saved and code[nxt][1]=='cli'
            saved = args[0]
        elif op=='cli':
            assert saved in ('r0','r14')
        elif op=='out' and args[0]=='0x3f':
            assert args[1]==saved
            saved = ''
        elif saved:
            assert saved not in args and (saved!='r0' or op=='out')
        if op=='ret':
            if not stack:
                assert not saved
                continue
            edges,stack = [stack[-1]],stack[:-1]
        elif op in ('call','jmp','rcall','rjmp'):
            target = nxt+int(args[0][1:]) if args[0].startswith('.') else int(args[0],0)
            # RCALL .+0 allocates three stack bytes in linked_motion.
            if op=='call' or (op=='rcall' and target!=nxt):
                stack += (nxt,)
            edges = [target]
        elif op.startswith('br'):
            edges = [nxt,nxt+int(args[0][1:])]
        elif op in ('sbrc','sbrs','cpse','sbic','sbis'):
            edges = [nxt,nxt+code[nxt][0]]
        else:
            edges = [nxt]
        for to in edges:
            assert to!=CLI
            price = 1 if op in ('clt','set','sec','clc') else clocks(code,pc,to)
            heappush(todo,(t+price,to,stack,saved))
    own, = costs
    return own+clocks(code,0x294c6,guard.ENTRY)


def transmit(img):
    for tail in range(64):
        cpu = ack.First(img)
        cpu.put(0x632+tail,ord('o'))
        cpu.put(0x672,(tail+63)%64)
        cpu.put(0x673,tail)
        cpu.cy = 5
        cpu.run(26*4)
        assert cpu.first==42 and cpu.cy==TX and cpu.get(0x673)==(tail+1)%64
        # Successful tryWriteSpan, immediately before loading tail.
        r = ack.Reply(img)
        r.samples = []
        r.sreg = 128
        head = (tail-8)%64
        r.put(0x672,head)
        r.put(0x673,tail)
        r.setpair(30,0x2100)
        r.mem[0x2100:0x2107] = cut.ACK59
        r.r[22],r.r[25] = 7,head
        try:
            r.run(0x33a12)
        except ack.p.Stop:
            pass
        assert r.samples==[(0x673,0x33a16),(0x672,0x33a38)]
        assert r.pc==0x33a58 and r.cy==SPAN and r.get(0x672)==(head+7)%64
        assert bytes(r.get(0x632+(head+j)%64) for j in range(7))==cut.ACK59


def bounds(status):
    proof = cut.bounds(status)
    if status==66:
        origin,total = proof['rx'],PUB59+PLAN
    else:
        assert status==84 and proof['retired']==35
        origin,total = proof['tx'],proof['tx']+TX+SPAN+PLAN
    # Charge only RX services wholly after origin. At a foreground
    # boundary there is no partially served ISR. Allow both HW slots.
    data = cut.profile()
    end = sum(len(data[i]) for i in range(58,63))*cut.F
    def paid(until):
        assert origin<until<=end
        return max(0,(until-1)//cut.F-origin//cut.F-2)
    a = total
    while a<total+cut.RX*paid(a):
        a = total+cut.RX*paid(a)
    assert a==total+cut.RX*paid(a) and a-1<total+cut.RX*paid(a-1)
    assert cut.FLAG-a+cut.F>cut.PREVIOUS
    return dict(status=status,base=total,baseFrom=cut.FLAG-total,extraRX=paid(a),
                firstChoice=a,excludedFrom=cut.FLAG-a)


def check(path,pin):
    with path.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==pin
    img = guard.linked.Image(path,'RF2000-X44')
    assert guard.minimum(img)['between']==584
    with patch.object(guard.old,'COUNT',guard.COUNT):
        for resume in (True,False):
            assert guard.probe(img,CLI-2,1,resume)==('second',CLI)
    cost = planner(img)
    print(path.name,cost,flush=True)
    transmit(img)
    return cost


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    a,b = (check(Path(path),pin) for path,pin in zip(sys.argv[1:],ack.PINS,strict=True))
    assert a==b==PLAN
    rows = [bounds(n) for n in (66,84)]
    assert [row['excludedFrom'] for row in rows]==[144092746,144083724]
    print(rows,'conditional=True releaseProof=False')
