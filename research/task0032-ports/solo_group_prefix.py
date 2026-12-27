"""Linked lower bounds only, for the four RF2000-X44 group prefix probes.

Supply avr-objdump and the group 1, 2, 3, 4 output directories, in that order.
To reproduce a separate inventory failure use --inventory and one folder.
Assume intact stack, normal MMIO ownership, no spurious control transfers.
This graph makes no statement about interrupt masks, response or WCET.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
from subprocess import check_output
import sys

from edge_floor import clocks, distances

# Pin the linked code, not temporary DWARF source paths.
TEXT = {
    1: (247382, 'fba7e122b3ebc3283b40c801be5c72b7d6b2dcf78f01b9c4f487106cda206e1f'),
    2: (247916, 'dc862f43f2fd3aa96ad59aef44e2dc475dd472c3111bde681460c0c3e2c93760'),
    3: (247730, '9fd638519cdff474f1aac89f7250ae8b6ad6f00f561360c8eac6e8837557c01d'),
    4: (247730, 'f2e6748789e7931652d1dc675aa9e612fdbd7c67bab0349478387ca65f3bed4d'),
}
SKIP = ('cpse','sbrc','sbrs','sbic','sbis')


def read(objdump, folder, count):
    stats = json.loads((folder/'stats.json').read_text())
    path = folder/'RF2000-X44/build/Repetier.ino.elf'
    elf = path.read_bytes()
    assert sha256(elf).hexdigest()==stats['elf_sha256']
    size, digest = TEXT[count]
    code = elf[148:148+size]
    assert stats['sections']['.text']==size and sha256(code).hexdigest()==digest
    text = check_output([objdump,'-d','-z','-C','-j','.text',path]).decode()
    ins = {}
    pattern = re.compile(r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$')
    for line in text.splitlines():
        m = pattern.match(line)
        if m:
            pc = int(m[1],16)
            raw = bytes.fromhex(m[2])
            assert pc not in ins and code[pc:pc+len(raw)]==raw
            ins[pc] = (len(raw),m[3],m[4])
    return ins


def target(arg):
    return int(re.search(r';\s*0x([0-9a-f]+)\s*<',arg)[1],16)


def explore(ins):
    # PC and full return context only. Both branches of every condition
    # are possible, even following an unknown saved-SREG restore.
    assert ins[68][1]=='jmp'
    start = (target(ins[68][2]),())
    todo, adj = [start], {}
    while todo:
        node = todo.pop()
        if node in adj:
            continue
        pc, ret = node
        width, op, arg = ins[pc]
        fall = pc+width
        assert width in (2,4) and len(ret)<100 and len(adj)<500000
        if op in ('jmp','rjmp'):
            nxt = [(target(arg),ret)]
        elif op in ('call','rcall'):
            dest = target(arg)
            assert fall not in ret
            nxt = [(dest,ret if op=='rcall' and dest==fall else ret+(fall,))]
        elif op=='ret':
            assert ret
            nxt = [(ret[-1],ret[:-1])]
        elif op=='reti':
            assert not ret
            nxt = []
        else:
            assert op not in ('ijmp','eijmp','icall','eicall','break')
            nxt = [(fall,ret)]
            if op in SKIP:
                nxt.append((fall+ins[fall][0],ret))
            elif op.startswith('br'):
                nxt.append((target(arg),ret))
        for following in nxt:
            assert clocks(ins,pc,following[0])>0
        adj[node] = nxt
        todo.extend(nxt)
    return start, adj


def inspect(ins,count):
    root, adj = explore(ins)
    reached = {n[0] for n in adj}
    def op(pc):
        return ins.get(pc,(0,None,''))[1]
    def args(pc):
        return ins[pc][2].split(';')[0].strip().lower()
    # PORTF bit 0 is shared by the direct and queued step code here.
    rises = sorted(pc for pc in reached if op(pc)=='sbi' and args(pc)=='0x11, 0')
    assert len(rises)==2
    for pc in reached:
        if op(pc) in ('sts','out','sbi'):
            addr = int(args(pc).split(',')[0],0) + (0 if op(pc)=='sts' else 32)
            assert addr!=0x2f and (addr!=0x31 or op(pc)=='sbi')
    waits = [pc for pc in reached if op(pc)=='lds' and args(pc).endswith(', 0x0084')
             and [op(pc+i) for i in (-10,-8,-6,-4,-2)]==['sei','nop','nop','nop','cli']]
    gates = sorted(pc for pc in reached if op(pc)=='sei' and
                   [op(pc+i) for i in (2,4,6,8)]==['nop','nop','nop','cli'])
    def minima(starts):
        d = distances(adj,ins,starts,{})
        return {hex(p):min(t for n,t in d.items() if n[0]==p)
                for p in rises if any(n[0]==p for n in d)}
    outer = minima([root])
    after = [dest for n in adj if n[0] in rises for dest in adj[n]]
    if count==1:
        assert not waits and len(gates)==2
        assert not any(n[0] in rises for n in distances(adj,ins,after,{}))
        return dict(states=len(adj),root=hex(root[0]),wait=None,
                    gates=list(map(hex,gates)),outer=outer,inner={})
    wait, = waits
    assert len(gates)==3 and wait-10 in gates
    assert op(wait+4)=='lds'
    assert [args(wait+i) for i in (0,4,8,10)]==[
        'r24, 0x0084','r25, 0x0085','r24, r16','r25, r17']
    for previous,offset in ((-2,0),(0,4),(4,8),(8,10),(10,12)):
        assert {u[0] for u in adj for v in adj[u] if v[0]==wait+offset}=={wait+previous}
    assert [op(wait+i) for i in (8,10,12)]==['cp','cpc','brcc']
    inner = minima([n for n in adj if n[0]==wait+8])
    # A second X within this invocation must go through the checked
    # read pair. No communication with the next IRQ after RETI.
    assert any(n[0] in rises for n in distances(adj,ins,after,{}))
    # If the unsigned comparison never succeeds, even a repeated wait
    # or exhausted loop cannot reach either X set in this invocation.
    paths = distances(adj,ins,after,{wait+12:wait+14})
    assert not any(n[0] in rises for n in paths)
    return dict(states=len(adj),root=hex(root[0]),wait=hex(wait),
                gates=list(map(hex,gates)),outer=outer,inner=inner)


def inventory(folder):
    # Reproduce the separate failures without weakening any assertion.
    tools = folder/'source/tools'
    sys.path[:0] = [str(tools/name) for name in ('task0034','task0032')]
    irq = runpy.run_path(str(tools/'task0034/irq-mask-cfg.py'))
    class Build:
        def read(self,name):
            return (folder/name).read_bytes()
    audit = irq['inventory'](Build(),'RF2000-X44',constant_pwm=True,timer1_budget=True)
    print('Inventory OK',audit[17]['states'],'Timer1 states', 'releaseProof=False')


if __name__=='__main__':
    if __debug__ and len(sys.argv)==3 and sys.argv[1]=='--inventory':
        inventory(Path(sys.argv[2]).resolve())
        raise SystemExit(0)
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    objdump,*folders = (Path(s).resolve() for s in sys.argv[1:])
    for g,folder in enumerate(folders,1):
        result = inspect(read(objdump,folder,g),g)
        print(g, result, 'releaseProof=False',flush=True)
        assert min(result['outer'].values())>=320 and (g==1 or min(result['inner'].values())>=200)
