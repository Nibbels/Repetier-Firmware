"""X44 #2995, sufficient Timer3 state at TX for the nine planar grants."""
from functools import cache
from pathlib import Path
import json
import re
import runpy
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import recheck, timer

CLI, PRE, LAST = 0xe438,0xe436,0xde66
OLD = {0xe7f4:(1,231),0xe7f6:(0,230),0xe802:(0,224),0xe8f6:(1,226),
       0x28454:(0,281),0x2ca4e:(1,286)}


def horizon(ins,irq):
    from pwm_sample_state import edge_cycles
    target = irq['target']
    def op(pc):
        return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()
    assert op(PRE)==('in','r10, 0x3f') and op(CLI)==('cli','')
    assert op(0xde54)==op(LAST)==('sbic','0x18, 0')
    assert op(0xe450)==('call','0xdb4e') and 0xe450+ins[0xe450][0]==0xe454
    assert op(0xe454)==('out','0x3f, r10')
    # The fail-off call returns directly to OUT and never samples TOV3.
    p = 0xdb4e
    while p<0xdb68:
        assert op(p)[0] in ('ldi','sts','st','std','cbi')
        p += ins[p][0]
    assert p==0xdb68 and op(p)==('ret','')
    assert op(0xde68)[0]=='rjmp' and target(ins[0xde68][2])==0xde72
    assert op(0xde6a)==('ldi','r24, 0x01')
    assert op(0xe478)==('call','0xde4e') and op(0xde56)==('call','0xd13e')
    seen = set()
    @cache
    def trace(p,stack):
        if p in (0xe450,0xe454,0xdc16):
            # The first two lead to the end of the critical section
            # without a sample. The last is excluded by recent.
            return None
        seen.add(p)
        w,code,arg = ins[p]
        assert code not in ('sei','eicall','icall','eijmp','ijmp','reti','out')
        q = p+w
        if p==LAST:
            assert stack==(0xe47c,)
            return 3  # include the complete last test even on a skip
        if code=='call':
            edges = [(target(arg),stack+(q,))]
        elif code=='ret':
            edges = [(stack[-1],stack[:-1])]
        elif code in ('rjmp','jmp'):
            edges = [(target(arg),stack)]
        elif p==0xde54:
            assert q+ins[q][0]==0xde5a
            edges = [(0xde5a,stack)]
        else:
            edges = [(q,stack)]
            if code.startswith('br'):
                edges.append((target(arg),stack))
            elif code in irq['SKIP']:
                edges.append((q+ins[q][0],stack))
        return max((edge_cycles(ins,irq['cost'],target,(p,),(n,))+t
                    for n,st in edges if (t:=trace(n,st)) is not None),default=None)
    high = trace(CLI,())
    assert high==179 and len(seen)==113
    assert {p for p in seen if op(p)[0]=='call'}=={0xe43a,0xe448,0xe45c,0xe478,0x7154}
    return high


def early_entry():
    # The pending-flag case must not rely on the 13-clock separation.
    # An immediate T1 after IN with positive remainder has seven
    # opportunities of its own. Its history never reaches the CLI.
    pending = (204,205,206,224,225,226,227)
    full = (1,521,523,525,527,529,531)
    quiet = recheck.joint.base.heat.PROOF['heat'][0][PRE]
    assert quiet==(1,393,395,397,399,401,403)
    for row in (full,quiet):
        histories = recheck.joint.front.profiles(row,(172,173,174,375,1188,1199,1201),
                    ((4,742),(5,744)),pending,13,None)
        assert [seq for seq,i in histories if i==0]==[tuple(1+x for x in pending)]


def latest(ticks):
    # A wrap can be one clock away at 65535.
    return 65535-(ticks+255)//256


def deadlines(report,high):
    early_entry()
    results = []
    for model in report['models']:
        name,tx,first = model['model']
        if name!='recent' or first!=1:
            continue
        profiles = model['regular']['conditionalPlanar']
        assert profiles['both']['open']==[0,0]
        rows = profiles['withCapacity']['byPair']
        assert {(int(p,16),int(q,16)) for p,q,_,_ in rows} == (
            {(p,CLI) for p in OLD}|{(p,PRE) for p,(j,_) in OLD.items() if not j})
        limits = []
        for pc,fg,_,_ in rows:
            j,old = OLD[int(pc,16)]
            before = int(int(fg,16)==PRE)
            # The old Timer1 cannot re-enter itself. After RETI, CLI is
            # immediate or follows a single IN. The first zero-remainder
            # Timer1 is at least 128 - 115 clocks after RETI. A positive
            # immediate T1 is covered separately in early_entry().
            # A service selected after IN must resume at CLI.
            assert j+before<=1 and before<128-115
            through = tx+old+before+(j+before)*233+high
            assert through<1532
            limit = latest(through)
            assert all((65535-limit)*256+edge>through for edge in range(1,257))
            assert (65534-limit)*256+1<=through
            limits.append((pc,fg,through,limit))
        assert max(t for _,_,t,_ in limits)==tx+286+233+179
        results.append(dict(tx=tx,through=max(t for _,_,t,_ in limits),
                            maxTCNT3=min(v for _,_,_,v in limits),pairs=limits))
    assert len(results)==2 and all(r['maxTCNT3']==65531 for r in results)
    return results


def check(root,archive,report):
    if not __debug__:
        raise RuntimeError('Assertions required')
    build = timer.builds.inspect(archive)
    assert build.info['archiveSha256']==timer.m.ARCHIVE
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=root,text=True).strip()
    assert git('rev-parse','HEAD')==recheck.cache.SOURCE
    assert not git('status','--porcelain','--untracked-files=all','--','tools','Repetier')
    src = Path(root).resolve()/'tools/task0034'
    sys.path.insert(0,str(src))
    irq = runpy.run_path(str(src/'irq-mask-cfg.py'))
    pattern = r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$'
    ins = {int(hit[1],16):(len(bytes.fromhex(hit[2])),hit[3],hit[4])
           for line in build.listing.decode().splitlines() if (hit:=re.match(pattern,line))}
    high = horizon(ins,irq)
    return dict(conditional=True,releaseProof=False,requireTOV3Clear=True,
                oldGrantPrefix=high,results=deadlines(report,high))


if __name__=='__main__':
    source,image,report = (Path(s).resolve() for s in sys.argv[1:])
    data = recheck.verify(report.read_bytes(),recheck.joint.sources())
    print(json.dumps(check(source,image,data),sort_keys=True))
