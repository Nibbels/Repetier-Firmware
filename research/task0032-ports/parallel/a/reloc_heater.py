"""X44 pilot. Independent check of D's X cut and a common TOV3 window.

python3 -B reloc_heater.py CHECKOUT D_91227fea 3002.zip X44_DIR avr-objdump
"""
from hashlib import sha256
import inspect
import json
from pathlib import Path
import re
import sys
import types
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
import pilot_timer as pilot
from reloc_17_profiles import ELF
import reloc_coreless as core

SCRIPTS='arm_current current first_e first_e_arm x_gap x_heater x_memory x_services x_stores x_topology x_work'
D='85c3d2918f1e6a317e186b55e9d9b66cf5957cfd5909f9d8de151c0c170f25fb'
BOARD='RF2000-X44'


def memory_image(memory,ref,z,mapping):
    # No CI manifest exists for the pilot. Replace only the manifest lookup
    # for that object with the independently pinned ELF check.
    factory=memory.Image
    text=inspect.getsource(factory)
    guard="        assert self.digest == json.loads(z.read('summary.json'))['targets'][BOARD]['elf_sha256']"
    assert text.count(guard)==1 and type(z) is pilot.Pilot
    scope=dict(vars(memory))
    exec(text.replace(guard,f'        assert self.digest == {ELF!r}'),scope)
    def load(archive):
        assert archive is ref or archive is z
        return factory(ref) if archive is ref else scope['Image'](z)
    with patch.object(memory,'Image',load):
        result=memory.check(ref,z,mapping.__getitem__,mapping)
    assert result['candidate']==ELF and result['checked']==8032
    assert (result['ram'][0xa35],result['ram'][0x7ec])==(0xa3d,0x7f4)
    assert result['sites'][0xe438]==0x2bcb0
    return result


def gates(stores,flash,graph):
    # Use D's graph verifier in the candidate coordinate system, including
    # the three negative cases and the explicit requestedDuty pointer.
    code=inspect.getsource(stores).split('def run(')[0]
    code=re.sub(r'0x[0-9a-f]{4,}',lambda m:hex(flash[int(m[0],16)]),code)
    for old,new in (('0xa35','0xa3d'),('0xa45','0xa4d'),('r30, 0xec','r30, 0xf4')):
        assert code.count(old)==1
        code=code.replace(old,new)
    scope={}
    exec(code,scope)
    return {k:v['slots'] for k,v in scope['inspect'](*graph).items()}


def tail(arm,graph,pc):
    g,blocked,price,ins=graph
    assert ins[pc][1]=='cli'
    counts=[]
    for u in g:
        if u[0]!=pc or u in blocked:
            continue
        view=g.subgraph(nx.descendants(g,u)|{u})
        assert set(view)-blocked=={u}
        end,=(v for v in view if not view[v])
        assert ins[end[0]][1]=='reti'
        counts.append((len(view),arm.ends(view,u,price)[end]+5))
    assert sorted(counts)==[(386,501),(483,501)]
    return max(t for n,t in counts)


def by_sync(graph,irq):
    g,blocked,price,ins=graph
    root=next(iter(g))
    paths={root:{'':8}}
    complete={}
    sync,clear=0x2a9b6,0x2aa72
    for u in nx.topological_sort(g):
        for prefix,t in paths.pop(u).items():
            word=prefix+{sync:'S',clear:'W'}.get(u[0],'')
            if not g[u]:
                assert ins[u[0]][1]=='reti'
                complete[word]=max(complete.get(word,0),t+irq['cost']('reti'))
            for v in g[u]:
                labels=paths.setdefault(v,{})
                labels[word]=max(labels.get(word,0),t+price(u,v))
    assert set(complete)=={'SW'*i for i in range(4)}
    return [complete['SW'*i] for i in range(4)]


def run(root,partner,old,folder,objdump):
    assert core.aggregate([partner/(k+'.py') for k in SCRIPTS.split()])==D
    package=types.ModuleType('parallel.d')
    package.__path__=[str(partner)]
    sys.modules['parallel.d']=package
    from parallel.d import current,arm_current,x_heater,x_memory,x_services,x_stores,x_topology
    core.source(root,core.LAYERS)
    pilot.verify(old,current.PINS[0])
    pilot.verify(objdump,'13c4ffa412cee486da9b4a55293e5db5800f1f3984b277165de98e3120b977a2')
    pilot.verify(folder/'build/Repetier.ino.elf',ELF)
    pilot.verify(folder/'symbols.txt','221f02707319e2eda4f0524628153114d81cc4d1a9d6b4a45d5512d7301ab095')
    sys.path.insert(0,str(root/'tools/task0034'))
    original=x_topology.tools(root)
    irq=pilot.pilot_graph(root)
    z=pilot.Pilot(root,folder,objdump)
    with ZipFile(old) as ref:
        assert json.loads(ref.read('summary.json'))['sha']==current.CURRENT
        before,_=x_topology.capture(original,ref)
        # One traversal with constant propagation for the B graph.
        fn=irq['inventory']
        assert fn.__defaults__==(False,)*5
        with patch.object(fn,'__defaults__',(True,False,False,False,False)):
            candidate,q=x_topology.capture(irq,z)
        flash,states=x_topology.match(before,candidate)
        assert len(flash)==7849
        memory_image(x_memory,ref,z,flash)
    times={}
    for v in x_services.SERVICES:
        times.update(x_services.measure(*candidate[v],irq))
    slots=gates(x_stores,flash,candidate[17])
    previous=tail(arm_current,candidate[17],flash[0xe802])
    assert times['rx']==(82,33) and times['tx']==84 and times['ovf']==85
    assert times['compa']['tails']==[47,48,48]
    gap=37*64+1-max(times['compa']['tails'])
    assert gap==2321 and q[21]['ownCpuBodyCycles']+10==262
    g,_,_,ins=candidate[22]
    assert q[22]['constantTracking'] and not q[22]['timer3WrapTracking']
    pwm=x_heater.pwm(g,next(iter(g)),ins,irq['cost'],irq['target'])
    assert pwm==dict(states=17013,minimum=232,maximum=1402)
    listing=z.read(pilot.P+'disassembly.txt').decode()
    labels={m[2]:int(m[1],16) for m in re.finditer(r'^([0-9a-f]+) <(.*)>:$',listing,re.M)}
    heat=x_heater.grant(ins,labels,irq)
    assert (heat['cli'],heat['restore'],heat['opening'])==(0x2bcb0,0x2bccc,0x2bc8c)
    assert heat['bySync']==[442,582,722,862] and heat['contexts']==651
    prices=by_sync(candidate[22],irq)
    assert prices==[1031,1171,1311,1402]
    # First close the unrestricted window. If the preceding B grid is
    # certified, a single TOV3 acknowledgement can be shared by G and B.
    def bound(slot,g,b):
        return x_heater.window(slot,g,b,after=gap,tail=previous)
    out={}
    for key in ('wide','line','noZStep'):
        slot=slots[key]
        full=bound(slot,heat['grant'],pwm['maximum'])
        assert full['reti'][1]<=4084 and 64*4096+full['reti'][1]<65536*256
        cases=[bound(slot,heat['bySync'][k],prices[1-k]) for k in (0,1)]
        assert cases[0]['reti']==cases[1]['reti']
        out[key]=dict(full=full,shared=cases[0])
    try:
        bound(slots['wide'],heat['grant'],q[22]['ownCpuBodyCycles']+10)
    except ValueError as ex:
        assert str(ex)=='second autonomous A not excluded'
    else:
        raise AssertionError('wide coarse price accepted')
    return dict(pilot=ELF,topology=len(flash),addresses=heat['addresses'],g=heat['bySync'],
                b=prices,slots=slots,limits=out,conditional=True,releaseProof=False)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
