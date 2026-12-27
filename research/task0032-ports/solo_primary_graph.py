"""Experimental, image-specific alternative Y work tag. No changes to the CI analyzer."""
from hashlib import sha256
from pathlib import Path
import sys
from types import ModuleType
from unittest.mock import patch
from solo_primary_run import IMAGES, cfg, group


def check(graph,ins,pc):
    # First Y direction-bit test, optional axis selector, load phase on
    # secondary only, and the two exits into pulse and post-Y code.
    secondary,skip={0x2d35c:(0x2d6c2,0x2d712),0x1d33a:(0x1d6b2,0x1d702)}[pc]
    def require(p,op,ops=None,successors=None):
        assert ins[p][1]==op,(hex(p),ins[p])
        if ops is not None:
            assert ins[p][2].split(';')[0].strip()==ops,(hex(p),ins[p])
        if successors is not None:
            edges=[{y[0] for y in graph.successors(x)} for x in graph if x[0]==p]
            assert edges and all(s==successors for s in edges),(hex(p),edges)
    require(pc,'ldd','r24, Y+3',{pc+2})
    require(pc+2,'sbrs','r24, 5',{pc+4,pc+6})
    require(pc+4,'rjmp',successors={skip})
    require(pc+6,'ldd','r24, Y+2',{pc+8})
    require(pc+8,'cpi','r24, 0x01',{pc+10})
    require(pc+10,'breq',successors={pc+12,pc+14})
    require(pc+12,'rjmp',successors={secondary})
    require(pc+14,'sei')
    assert '<StepExecutor::queuedPrimarySteps>' in ins[secondary][2]
    for i in range(4):
        require(secondary+4*i,'lds',f'r{i+20}, 0x{0x798+i:04X}',{secondary+4*i+4})
        require(secondary+16+4*i,'lds',f'r{i+24}, 0x{0x68c+i:04X}',{secondary+20+4*i})
    require(skip-4,'sbrc','r27, 7',{skip-2,skip})
    require(skip-2,'rjmp',successors={pc+14})
    require(skip,'ldd','r24, Y+3')


def classify(graph,ins,pc):
    check(graph,ins,pc)
    for p in (pc,pc+2,pc+4,pc+6,pc+8,pc+10,pc+12,pc+14):
        changed=ins.copy()
        changed[p]=(ins[p][0],'nop','')
        try:
            check(graph,changed,pc)
        except AssertionError:
            continue
        raise AssertionError(('accepted damaged instruction',p))
    print('Y',hex(pc),'controls',8,flush=True)


def audit(objdump,folder):
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(folder)
    with patch.dict(cfg.TEXT,{1:IMAGES[name][1:]}):
        result=cfg.inspect(cfg.read(objdump,folder,1),1)
    assert min(result['outer'].values())>=320
    source=folder/'source/tools/task0034/timer1_path_budget.py'
    raw=source.read_bytes()
    assert sha256(raw).hexdigest()=='8efaec77dd0156ac68938c08ae84f917738664304f9458093e43624de492940f'
    old='''        if ins[pc+4][1]!="rjmp" or ins[pc+6][1]!="lds" or "<StepExecutor::queuedPrimarySteps>" not in ins[pc+6][2]:
            continue'''
    s=raw.decode()
    assert s.count(old)==1
    module=ModuleType('timer1_path_budget')
    module.classify_y=classify
    # Change only the descriptive match in this process. Leave all CFG
    # construction, costs, state and admission checks in force.
    exec(compile(s.replace(old,'        classify_y(graph,ins,pc)'),str(source),'exec'),module.__dict__)
    with patch.dict(sys.modules,{module.__name__:module}):
        cfg.inventory(folder)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply OBJDUMP build-dir')
    audit(*(Path(x).resolve() for x in sys.argv[1:]))
