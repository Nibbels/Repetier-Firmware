"""One exact instruction path around the queued executor. No transferred timing certificate."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from itertools import product
import sys
from unittest.mock import patch
from solo_rate_check import EXTRA, cfg

PINS={
    'triple': EXTRA['triple'],
    'frame': ('5ab2190d7da5b2e519b471b5b7462ce35add598df9df32976e1f603815cee4a5', 247366, '64a80eac59f08ab7de7492d379d6b4de52ca0a272c17c2e55e26b82c205fb56d'),
    'framefast': ('2ce2581e21601ea35fb63273c766f7d29de36d0a07c6bbe38c1bfba3d6968be4', 247398, 'e2375b7e38ac3539274e47b781951ffb262f1f27a734909581adfca6332537ab')
}


EXPECTED={
    'triple': (28,313,105,418,92),
    'frame': (22,300,92,392,80),
    'framefast': (25,291,99,390,86),
}


def ownership():
    # Boolean model only. Idle CMP may change the observed flags.
    mutants=0
    count=0
    for fault,stop,direct,advance,moving,idle,wait,lines,after_stop,after_advance in product((False,True),repeat=10):
        count+=1
        if not idle:
            after_stop,after_advance=stop,advance
        def choose(brake,queue):
            if brake:
                return 'brake'
            if direct:
                return 'direct'
            if idle and wait:
                return 'cmp'
            return 'queue' if lines and queue else 'suspend'
        old=choose(not fault and (stop or direct or not advance) and moving,
                   not after_stop and after_advance)
        may=not stop and not direct and advance
        brake=not fault and not may and moving
        assert choose(brake,(not after_stop and after_advance) if idle else may)==old
        if choose(brake,may)!=old:
            assert idle
            mutants+=1
    assert count==1024 and mutants
    print('ownership',count,'stale-idle differences',mutants)


def dispatch(name,ins):
    # No expiry or fault, positive nonsaturated physical clock. No remainder,
    # no sticky compare, no pending E, active nonempty queue, no stop/pause
    # or direct owner. Delay <3000, TCNT+160 below requested TOP.
    enter='breq+ brcc+ breq+ brne+ brlt+ brne- breq+ sbis- sbrs- brne-'
    if name=='framefast':
        select='brcs- brcs- cpse+ cpse+ cpse+ breq+ cpse- brne- breq- cpse- brne+ cpse-'
    else:
        pause='brne-' if name=='triple' else 'breq+'
        select='breq+ brcs- brcs- cpse+ cpse+ '+pause+' breq- cpse- brcs- brcs- cpse+ cpse+'
    ready='breq- brge- brne+ brne+ brne-'
    leave=('brcc-' if name=='frame' else 'brcs+')+' brcc- sbis- sbis-'
    choices=iter(' '.join([enter,select,ready,leave]).split())
    pc=cfg.target(ins[68][2])
    stack=[]
    path=[]
    calls=Counter()
    dt=8
    split=None
    for _ in range(500):
        width,op,arg=ins[pc]
        fall=pc+width
        nxt=fall
        if op in cfg.SKIP or op.startswith('br'):
            pick=next(choices)
            assert op==pick[:-1],(name,hex(pc),op,pick)
            if pick[-1]=='+':
                nxt=fall+ins[fall][0] if op in cfg.SKIP else cfg.target(arg)
        elif op in ('jmp','rjmp','call'):
            nxt=cfg.target(arg)
            if op=='call':
                what=arg.split('<')[1].split('(')[0]
                assert what in ('PrintJob::stopBraking','StepExecutor::performQueueMove')
                calls[what]+=1
                stack.append(fall)
        elif op=='ret':
            nxt=stack.pop()
        path.append((pc,dt,op,arg))
        dt+=cfg.clocks(ins,pc,nxt)
        if op=='jmp' and 'long StepExecutor::performMove<(unsigned char)1>' in arg:
            assert len(stack)==1 and split is None
            split=dt
            nxt=stack.pop()  # Omit executor through its RET.
        if op=='reti':
            break
        pc=nxt
    assert path[-1][2]=='reti' and split and not stack and not list(choices)
    assert calls['StepExecutor::performQueueMove']==1
    assert calls['PrintJob::stopBraking']==(1 if name=='framefast' else 2)
    ops=[op for p,t,op,a in path]
    assert ops.count('push')==ops.count('pop')
    assert [op for op in ops if op in ('cli','sei')]==['sei','cli','cli']
    timing=[t for pc,t,op,arg in path if op=='lds' and ', 0x0084' in arg]
    assert len(timing)==1
    gate=ops.index('sei')
    assert ops[gate:gate+5]==['sei']+['nop']*3+['cli'],path[gate:gate+5]
    irq=[t for pc,t,op,arg in path if op in ('sei','cli')]
    def stores(address):
        return [t for pc,t,op,arg in path if op=='sts' and arg.upper().startswith(address)]
    mask,enable=stores('0X006F')
    hi_temp,hi=stores('0X0089')
    lo_temp,lo=stores('0X0088')
    assert mask<hi_temp<lo_temp<irq[0]<irq[1]<split<irq[2]<timing[0]<hi<lo<enable
    assert not any(t>=timing[0] and op in ('call','rcall','icall','eicall') for pc,t,op,arg in path)
    saved=ops[:ops.index('call')].count('push')
    assert ops.count('push')==saved+2
    return (saved,split,dt-split,dt,dt-timing[0])


def measure(objdump,folder,name):
    digest,size,text=PINS[name]
    assert sha256((folder/'RF2000-X44/build/Repetier.ino.hex').read_bytes()).hexdigest()==digest
    with patch.dict(cfg.TEXT,{1:(size,text)}):
        ins=cfg.read(objdump,folder,1)
    result=dispatch(name,ins)
    assert result==EXPECTED[name],(name,result)
    print(name,result,flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply OBJDUMP triple-dir frame-dir framefast-dir')
    objdump,*folders=(Path(x).resolve() for x in sys.argv[1:])
    ownership()
    for name,folder in zip(PINS,folders,strict=True):
        measure(objdump,folder,name)
