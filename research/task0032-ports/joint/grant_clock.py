"""X44 #2995, one live ADC reservation at the positive heater grant.

Use after pwmprice.check and the checked foreground / Timer3 replay.
"""
from functools import cache, partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import late, window

PRE,CLI = window.PRE,window.CLI
# Snapshot with no sync, first sync or second sync, respectively.
SNAPS = ({0xde54:0xde5a,0xde66:0xde6a},
         {0xde54:0xde56,0xde66:0xde6a},
         {0xde54:0xde5a,0xde66:0xde68,0xde72:0xde74,0xde84:0xde86})
DUTIES = ({0xdbd8:0xdbf4,0xd15e:0xd180},
          {0xdbd8:0xdbda,0xd15e:0xd160,0xd164:0xd168,0xd17a:0xd17c,0xd17c:0xd17e})
FREE = ({0xd206:0xd208,0xd226:0xd228},{0xd216:0xd218,0xd226:0xd228})
LIMITS = [392,501,516]


def price(ins,irq,gates):
    from pwm_sample_state import edge_cycles
    target = irq['target']
    @cache
    def walk(pc,stack,stale=False):
        if pc==0xdc16:
            return None  # Existing recent class only.
        if pc==0xe414:
            assert not stack
            return 0
        width,name,args = ins[pc]
        assert name not in ('sei','icall','eicall','ijmp','eijmp','reti')
        assert name!='out' or pc in (0xe52c,0xe454,0xd1fa)
        q = pc+width
        if name=='call':
            choices = [(target(args),stack+(q,))]
        elif name=='ret':
            choices = [(stack[-1],stack[:-1])]
        elif name in ('jmp','rjmp'):
            choices = [(target(args),stack)]
        else:
            choices = [(q,stack)]
            if name.startswith('br'):
                choices.append((target(args),stack))
            elif name in irq['SKIP']:
                choices.append((q+ins[q][0],stack))
        # A failed age test clears r13 until the branch after consumption.
        fixed = 0xe454 if pc==0xe4c4 and stale else gates.get(pc)
        assert fixed is None or any(p==fixed for p,_ in choices)
        return max((edge_cycles(ins,irq['cost'],target,(pc,),(p,))+n
                    for p,s in choices if fixed in (None,p)
                    and (n:=walk(p,s,stale or pc==0xe510)) is not None),default=None)
    return walk(CLI,())


def linked(ins,irq):
    op = partial(late.op,ins)
    target = irq['target']
    assert window.horizon(ins,irq)==179
    assert [op(p) for p in (PRE,CLI,0xe454,0xe510,0xe4c2)]==[
        ('in','r10, 0x3f'),('cli',''),('out','0x3f, r10'),('mov','r13, r1'),('and','r13, r13')]
    assert all('r13' not in op(p)[1] and op(p)[0] not in ('call','rcall')
               for p in range(0xe4a6,0xe4c2,2))
    assert irq['cost']('in')==1 and irq['cost']('pop')==2
    assert all(op(p)[0]=='pop' for p in range(0xe414,0xe420,2))
    for p,name,dest in ((0xe456,'rjmp',0xe414),(0xe512,'rjmp',0xe4a6),
                        (0xe4c4,'breq',0xe454),(0xdbd8,'breq',0xdbf4),
                        (0xd15e,'breq',0xd180),(0xd17a,'brcc',0xd180),
                        (0xd258,'brne',0xd288),(0xde74,'call',0xd13e)):
        assert op(p)[0]==name and target(ins[p][2])==dest
    assert [op(p) for p in (0xdbd2,0xdbd6,0xd158,0xd15c,0xd164,0xd17c,0xd256)]==[
        ('lds','r25, 0x07ec'),('and','r25, r25'),('lds','r24, 0x07ec'),('and','r24, r24'),
        ('sbrs','r24, 1'),('sbis','0x18, 1'),('cpi','r24, 0x01')]
    assert all(op(p)==('sbrs','r24, 3') for p in (0xd206,0xd216,0xd226))
    def matrix(free):
        return [[price(ins,irq,d|s|free|{0xd258:0xd25a,0xd1ec:0xd1f0})
                 for s in SNAPS] for d in DUTIES]
    assert matrix({})==[[380,499,514],[392,505,520]]
    rows = [matrix(free) for free in FREE]
    assert rows==[[[380,495,510],LIMITS]]*2
    # Without the current hotend comparison condition an initially
    # successful check can be followed by the longer second-channel path.
    for free in FREE:
        gates = SNAPS[2]|free|{0xd258:0xd25a,0xd1ec:0xd1f0,0xd17c:0xd17e}
        assert price(ins,irq,gates)==537
    return list(map(max,zip(*[r for pair in rows for r in pair],strict=True)))


def restrict(case):
    if case[0]=='broad':
        return case
    assert case[0]=='recent' and case[5].keys().isdisjoint({PRE,CLI})
    row = tuple(max(LIMITS)+2*i for i in range(7))
    limits = {PRE:(1,)+tuple(x+1 for x in row[:-1]),CLI:row}
    table = case[4].copy()
    for p in table.keys() & limits.keys():
        table[p] = tuple(min(t,u) for t,u in zip(table[p],limits[p],strict=True))
    return (*case[:4],table,*case[5:])


def crosscheck(root,archive):
    """Independent contextual traversal with the previous foreground solver."""
    from unittest.mock import patch
    import solo_auto_sample as sample
    import solo_tx_grants as grants
    import solo_tx_heater as heater
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    sample.ownership(archive)
    results = []
    def evaluate(ins,sites,cost,target,solve,snapshots,duties):
        assert tuple(snapshots)==SNAPS and tuple(duties)==DUTIES
        for free in FREE:
            rows = [[solve(s|d|free|{0xd258:0xd25a,0xd1ec:0xd1f0,0x9fea:0x9fec}) for s in snapshots]
                    for d in duties]
            assert [[r[CLI][0] for r in group] for group in rows]==[[380,495,510],LIMITS]
            for group in rows:
                for r in group:
                    assert r[CLI]==tuple(r[CLI][0]+2*i for i in range(7))
                    assert r[PRE]==(1,)+tuple(x+1 for x in r[CLI][:-1])
            results.append([r[CLI][0] for r in rows[1]])
    def observe(ins,labels,*args):
        heater.rows(ins,*args,warm=0xe0c8,split=True)
    with patch.object(sample.queue,'fresh',lambda *args:None),patch.object(grants,'evaluate',evaluate), \
         patch.object(sample.queue,'refine',observe):
        sample.queue.run(root,archive)
    assert results==[LIMITS,LIMITS]
    return results[0]


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('grant_clock.py SOURCE 2995.zip')
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    prices = []
    def inspect(g,start,ins,irq,*_):
        prices.append(linked(ins,irq))
    late.ready.phase.run(root,archive,follow=inspect)
    assert prices==[crosscheck(root,archive)]
    print('GRANT_CLOCK',prices[0],'releaseProof=False')
