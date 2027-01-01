"""X44. Lower bounds at the idle Timer1 cut in the hot grant.

Run in CPython with assertions and networkx 3.4.2. The CLI accepts the
firmware source tree, paired trace folder (aligned and aligned.open)
and either --pilot RF2000-X44 avr-objdump or --pair build A_SHA N_SHA A_ZIP N_ZIP.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
import grant_bound as tx
import grant_prefix
import pilot_timer
from reloc_bound import normalize
from reloc_tail import B, PILOT

BASE = B+'/'
CUT=0x2c49e
LEVEL=0x1a5a0
FRAME=640


def graph(z,irq):
    from pwm_sample_state import edge_cycles
    saved=irq['admission_blocked_states']
    result={}
    def inspect(g,ins):
        root=next(iter(g))
        i,=(v for v in irq['VECTORS'] if irq['target'](ins[v*4][2])==root[0])
        assert ins[i*4][1]=='jmp'
        def price(u,v,_):
            w,op,arg=ins[u[0]]
            if op.startswith('br') and v[0]==u[0]+w:
                return 1
            return edge_cycles(ins,irq['cost'],irq['target'],u,v)
        def distance(u,v):
            return nx.shortest_path_length(g,u,v,weight=price)
        end,=(u for u in g if not g[u])
        assert ins[end[0]][1]=='reti'
        result[i]=8+distance(root,end)+5
        if i==17:
            def at(pc):
                site,=(u for u in g if u[0]==pc)
                return site
            gate,cut=at(0x2c020),at(CUT)
            assert ins[CUT][1]=='cli' and cut not in saved(g,ins)
            assert ins[LEVEL][1]=='call' and irq['target'](ins[LEVEL][2])==0x31e10
            result['regular']=8+distance(root,gate)+distance(gate,end)+5
            result['prefix']=8+distance(root,cut)
            result['idle']=result['prefix']+distance(cut,end)+5
            # At the slower Z service: charge only paths that both call
            # CmpCadence::level and reach this cut in the same vector.
            fwd=nx.single_source_dijkstra_path_length(g,root,weight=price)
            back=nx.single_source_dijkstra_path_length(g.reverse(copy=False),cut,
                            weight=lambda v,u,_:price(u,v,None))
            result['cmp']=8+min(fwd[u]+back[u] for u in g
                              if u[0]==LEVEL and u in fwd and u in back)
            result['cmpIdle']=result['cmp']+distance(cut,end)+5
        if i==26:
            assert ins[0x33966][1]=='sts' and '0x00C6' in ins[0x33966][2]
            store,=(u for u in g if u[0]==0x33966)
            result['tx']=8+distance(root,store)+distance(store,end)+5
        if i==25:
            assert ins[0x339aa][1]=='lds' and '0x00C6' in ins[0x339aa][2]
            assert ins[0x339f4][1]=='st' and 'Z, r18' in ins[0x339f4][2]
            assert ins[0x339f6][1]=='sts' and '0x062E' in ins[0x339f6][2]
            assert nx.is_directed_acyclic_graph(g)
            paths=[]
            for trail in nx.all_simple_paths(g,root,end):
                sites=[u[0] for u in trail]
                assert (0x339f4 in sites)==(0x339f6 in sites)
                t=8
                for u,v in zip(trail,trail[1:]):
                    t+=price(u,v,None)
                    if u[0]==0x339aa:assert t==33
                assert sites.count(0x339aa)==1
                if 0x339f4 in sites:paths.append(t+5)
            assert paths==[82] and result[i]<82
            result['rx']=82
        return saved(g,ins)
    with patch.dict(irq['inventory'].__globals__,admission_blocked_states=inspect):
        irq['inventory'](z,B)
    return result


def controlled(root,folder,objdump):
    sys.path.insert(0,str(root/'tools/task0034'))
    z=pilot_timer.Pilot(root,folder,objdump)
    assert sha256(z.read(BASE+'build/Repetier.ino.elf')).hexdigest()==PILOT
    reference(z)
    return graph(z,pilot_timer.pilot_graph(root))

OBS={'aligned':'dabff0d53ae325bb89757b5f7936e829ea8ee6ac896eea7248d1e39fa7beef2f',
     'aligned.open':'121545b1432437749edd821f8635778ca7f20147fa4a41b4300372d09f5c2a4c',
     'pause':'f92c2428b50053275592e996ae1afbd8b71dd67b5f135fcd82313975307d79a3'}


def limits(cost,work,minimum_tx,through,*,cmp,ordinary,previous_cmp):
    # All previous vectors have finished. Interrupt entry, JMP and
    # RETI are counted once. Never add the missed-slot alternative.
    fixed=(work+minimum_tx*cost['tx']+ordinary*cost['idle']+
           previous_cmp*cost['cmpIdle']+cost['cmp' if cmp else 'prefix'])
    rows=[]
    for k in range(through):
        # kth accepted byte ended no earlier than 1+(k-1)*640.
        # A previous B flag wins over that RX before it can return.
        paid=max(0,(k-1)*FRAME//4096)
        floor=fixed+k*cost['rx']+paid*cost[22]
        rows.append((floor-k*FRAME,k,paid,floor))
    return min(rows)


def review(cost,folder):
    def read(name):
        data=(folder/name).read_bytes()
        assert sha256(data).hexdigest()==OBS[name]
        return json.loads(data)
    m=normalize(read('aligned'))
    n=normalize(read('pause'))
    before=[grant_prefix.before(data) for data in (m,n)]
    assert [r['nearest'] for r in before]==[103,103]
    assert all(not r['matches'] and not r['warmPhase'] for r in before)
    # This excludes the translation of the earlier prepared case only.
    observed=tx.measure(m,read('aligned.open'))
    assert grant_prefix.after(n) is None
    facts=grant_prefix.after(m)
    work=observed['own']
    assert work==facts['foreground']==6704
    assert facts['remaining']==4 and facts['last']==1959 and facts['excess']==4745
    assert observed['n']==15 and observed['open']==4163
    assert (facts['entry'],facts['hot'])==(156066079,156077443)
    gap=observed['actual']['byWrites']
    assert gap[9:11]==[140,0] and min(gap[:10])==140
    assert min(cost[v] for v in (17,21,22,23,25,26,32))==61
    # Even if 9 blocked boundaries coincide with 9 TX selections,
    # 131 other selections cannot fit before the sixteenth byte.
    few=work+(min(gap[:10])-9)*61
    assert few>16*FRAME
    results={}
    for tag,values in [('idle',(10,False,2,0)),('level',(10,True,2,0)),
                       ('noTX',(0,True,0,3)),('oneLess',(9,True,2,0))]:
        minimum_tx,cmp,prior,prior_cmp=values
        result=limits(cost,work,minimum_tx,16,cmp=cmp,ordinary=prior,previous_cmp=prior_cmp)
        assert result[1:3]==(15,2)
        results[tag]=result
    assert results['level']==(671,15,2,10271)
    assert results['noTX']==(688,15,2,10288)
    assert results['idle'][0]==551 and results['oneLess'][0]==597
    # Independent grid check: count mandatory earlier B individually,
    # use each possible first phase and all numbers of served RX.
    for key,prior in [('level',2*397+10*74),('noTX',3*517)]:
        x,k,_,end=results[key]
        assert x>FRAME
        floors=[6704+prior+339+82*j+232*sum(t<1+640*(j-1) for t in (4096,8192))
                for j in range(16)]
        assert all(first+640*j<=floor for first in range(1,FRAME+1)
                   for j,floor in enumerate(floors))
        assert x+640*k==floors[k]==end < (x+1)+640*k
    return dict(measured=facts,previousCall=before,missed=few,conditional=results,
                releaseProof=False)


def reference(z):
    # The uninterrupted entry from checkForPeriodicalActions takes 18 cycles.
    elf=z.read(BASE+'build/Repetier.ino.elf')
    import struct
    offset=struct.unpack_from('<I',elf,28)[0]
    kind,start,va,pa,size=struct.unpack_from('<5I',elf,offset)
    assert (kind,va,pa,size)==(1,0,0,247704)
    code=elf[start:start+size]
    assert code[0x1139c:0x113a0]==bytes.fromhex('0e94 1374')
    assert code[0xe826:0xe838]==bytes.fromhex('cf93 c091 d804 cc23 21f0 1092 d804 0f94 b5a8')
    assert code[CUT:CUT+2]==code[0x2bcb0:0x2bcb2]==bytes.fromhex('f894')
    assert grant_prefix.ENTRY==5+2+2+1+1+2+5


def pair(root,spec):
    build,left,right,a,n=spec
    assert left!=right
    path=root/'tools/task0034/irq-mask-cfg.py'
    pilot_timer.verify(path,pilot_timer.IRQ)
    results=[]
    for filename,pin in ((a,left),(n,right)):
        pilot_timer.verify(Path(filename),pin)
        with ZipFile(filename) as z:
            assert len(z.namelist())==len(set(z.namelist()))
            summary=json.loads(z.read('summary.json'))
            assert summary['sha']==build and not summary['failures']
            elf=z.read(BASE+'build/Repetier.ino.elf')
            assert sha256(elf).hexdigest()==summary['targets'][B]['elf_sha256']
            if pin==right:
                assert json.loads(z.read('build-comparison.json'))['arduinoSha256']==left
            reference(z)
            results.append(graph(z,runpy.run_path(str(path))))
    assert results[0]==results[1]
    return results[0]


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('traces',type=Path)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--pilot',nargs=2,type=Path)
    mode.add_argument('--pair',nargs=5)
    args=parser.parse_args()
    if not __debug__:raise SystemExit('Assertions required')
    source=args.source.resolve()
    sys.path.insert(0,str(source/'tools/task0034'))
    tx.controls()
    grant_prefix.controls()
    cost=controlled(source,*args.pilot) if args.pilot else pair(source,args.pair)
    print(json.dumps(cost),flush=True)
    print(json.dumps(review(cost,args.traces),sort_keys=True))
