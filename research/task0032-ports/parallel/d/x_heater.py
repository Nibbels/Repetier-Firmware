"""X44. Bound the complete heater CLI, all COMPB paths and the first RX pair.

python3 -B -m parallel.d.x_heater SOURCE 3002.zip 1438.zip 3005.zip 1441.zip
"""
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import struct
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import x_gap

BOARD = 'RF2000-X44'
# The CLI region is deliberately limited to the inspected AVR instruction set.
OPS = set(('adiw and andi brcc brcs breq brne call cbi cli cp cpc cpi cpse '
           'eor in inc ld ldd ldi lds lsr mov movw or ori out pop push ret '
           'rjmp sbc sbci sbic sbis sbiw sbrs st std sts sub subi').split())


def grant(ins,labels,irq,used=None):
    """Retain every branch. Separate paths only by the number of sync calls."""
    from pwm_sample_state import edge_cycles
    target,cost = irq['target'],irq['cost']
    def op(pc):
        return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()
    def unique(part):
        pc, = (pc for name,pc in labels.items() if part in name)
        return pc
    base = unique('HAL::setHeaterDuty(')
    sync = unique('synchronizeHeaterSamples(')
    end = min(pc for pc in labels.values() if pc>base)
    cli, = (pc for pc in ins if base<pc<end and ins[pc][1]=='cli'
            and op(pc-2)==('in','r10, 0x3f'))
    assert cli-base==0x5a
    visited,restores = set(),set()
    assert cost('out')==1 and cost('rjmp')==cost('pop')==2

    @cache
    def walk(pc,stack):
        visited.add(pc)
        w,name,arg = ins[pc]
        q = pc+w
        assert name in OPS and w in (2,4)
        if op(pc)==('out','0x3f, r10'):
            assert not stack and op(q)[0]=='rjmp'
            opening = target(ins[q][2])
            assert all(op(opening+2*i)[0]=='pop' for i in range(6))
            restores.add((pc,opening))
            return {0:3}  # OUT plus the delayed instruction
        assert not re.search(r'\br10\b',op(pc)[1])
        if name in ('out','sts'):
            addr = int(arg.split(',')[0],0)+(32 if name=='out' else 0)
            assert addr not in (0x35,0x44,0x45,0x46,0x47,0x48,0x5f,0x6e)
        if name=='call':
            children = [(target(arg),stack+(q,))]
        elif name=='ret':
            children = [(stack[-1],stack[:-1])]
        elif name=='rjmp':
            children = [(target(arg),stack)]
        else:
            children = [(q,stack)]
            if name.startswith('br'):
                children.append((target(arg),stack))
            elif name in irq['SKIP']:
                children.append((q+ins[q][0],stack))
        by_sync = {}
        for dest,context in children:
            edge = edge_cycles(ins,cost,target,(pc,),(dest,))
            for count,t in walk(dest,context).items():
                n = count+int(pc==sync)
                by_sync[n] = max(by_sync.get(n,0),t+edge)
        return by_sync

    paths = walk(cli,())
    (restore,opening), = restores
    assert sorted(paths)==list(range(4))
    if used is not None:
        used.update(visited|{cli-2,restore+2,*range(opening,opening+12,2)})
    return dict(base=base,cli=cli,restore=restore,opening=opening,
                addresses=len(visited),contexts=walk.cache_info().currsize,
                bySync=[paths[i] for i in sorted(paths)],grant=max(paths.values()))


def pwm(g,root,ins,cost,target):
    """Unrestricted constant-tracking COMPB, eight awake clocks to first opcode."""
    from pwm_sample_state import edge_cycles
    end, = (u for u in g if not g[u])
    assert ins[end[0]][1]=='reti' and cost('reti')==5
    low,high = {root:8},{root:8}
    for u in nx.topological_sort(g):
        for v in g[u]:
            d = edge_cycles(ins,cost,target,u,v)
            width,name,_ = ins[u[0]]
            short = 1 if name.startswith('br') and v[0]==u[0]+width else d
            low[v] = min(low.get(v,low[u]+short),low[u]+short)
            high[v] = max(high.get(v,0),high[u]+d)
    return dict(states=len(g),minimum=low[end]+5,maximum=high[end]+5)


def window(slots,grant,b,*,after=2321,tx=84,tail=501,a=262,ovf=85,rx=82,read=33):
    """Use only the first outstanding pair. No phase relation assumed for B/O."""
    if (len(slots)!=5 or list(slots)!=sorted(slots) or grant<2 or read>rx or
            any(type(n) is not int or n<0 for n in (grant,b,after,tx,tail,a,ovf,rx,read,*slots))):
        raise ValueError('bad prices')
    # Remaining upper bound after one A has returned. Retain its slot
    # even when already inside Timer1, and overcharge all prior work.
    other = [b+ovf+i*rx+x_gap.openings(3+i,slots) for i in range(2)]
    if 2+other[-1]>=after:
        raise ValueError('second autonomous A not excluded')
    picks = [tx+tail+grant+a+t for t in other]
    if picks[-1]>=4096:
        raise ValueError('second B not excluded')
    return dict(select=picks,read=[p+read for p in picks],reti=[p+rx for p in picks],
                fromAReturn=2+other[-1],aMargin=after-2-other[-1],bMargin=4096-picks[-1])


def linked(z,irq):
    """Read an open X44 ZIP. Addresses and targets stay native to this image."""
    found,used = {},set()
    def capture(archive,p,g,root,ins,labels,cost,target):
        assert archive is z and p==BOARD+'/' and not found
        assert ins[4*22][1]=='jmp' and target(ins[4*22][2])==root[0]
        used.update({4*22}|{u[0] for u in g})
        found.update(heat=grant(ins,labels,irq,used),b=pwm(g,root,ins,cost,target))
        return {}
    with patch.dict(irq['inventory'].__globals__,event_costs=capture):
        vectors = irq['inventory'](z,BOARD,constant_pwm=True)
    q = vectors[22]
    assert q['constantTracking'] and not q['timer3WrapTracking'] and not q['pwmOwnedMemoryDiagnostic']
    assert not q['interruptOpenSites'] and q['states']==found['b']['states']
    found['b']['coarse'] = q['ownCpuBodyCycles']+10
    assert found['b']['maximum']<=found['b']['coarse']
    listing = z.read(BOARD+'/disassembly.txt').decode()
    code = z.read(BOARD+'/build/Repetier.ino.elf')
    kind,offset,virtual,physical,size,memsize,flags,align = struct.unpack_from('<8I',code,52)
    assert (kind,virtual,physical,flags,size)==(1,0,0,5,memsize)
    flash = code[offset:offset+size]
    for m in re.finditer(r'^[ \t]*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)',listing,re.M):
        pc = int(m[1],16)
        if pc in used:
            data = bytes.fromhex(m[2])
            assert flash[pc:pc+len(data)]==data
            used.remove(pc)
    assert not used
    return found


def run(source,*archives):
    from parallel.d import current, first_e_arm, revisions
    current.bind(archives[:2])
    sha,pins,_ = revisions.INPUTS['3005']
    for path,pin in zip(archives[2:],pins,strict=True):
        assert sha256(Path(path).read_bytes()).hexdigest()==pin
    tools = Path(source).resolve()/'tools/task0034'
    for name,pin in first_e_arm.TOOLS.items():
        assert sha256((tools/(name+'.py')).read_bytes()).hexdigest()==pin
    sys.path.insert(0,str(tools))
    irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
    rows = []
    for path,commit in zip(archives,[current.CURRENT]*2+[sha]*2,strict=True):
        with ZipFile(path) as z:
            assert json.loads(z.read('summary.json'))['sha']==commit
            rows.append(linked(z,irq))
    assert rows==[rows[0]]*4
    heat,prices = rows[0]['heat'],rows[0]['b']
    assert heat['bySync']==[442,582,722,862] and heat['addresses']==393
    assert prices['maximum']==1402 and prices['minimum']>=232
    return dict(sha=[current.CURRENT,sha],linked=rows[0],
                wide=window(x_gap.WIDE,heat['grant'],prices['maximum']),
                regular=window(x_gap.REGULAR,heat['grant'],prices['maximum']),
                regularCoarse=window(x_gap.REGULAR,heat['grant'],prices['coarse']),
                conditional=True,runHistory=False,releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
