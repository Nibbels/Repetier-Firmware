"""X44 #2995. Mandatory IRQ work before a blocking TX timeout after G28."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeblock as block, wait_activereplay as replay
from joint import wait_rxenqueue as queue, wait_rxfront as front, wait_rxphase as phase

p,t = queue.p,queue.origin.t
PROBES = (0x2a07e,0x2b09e)


def initial(mem):
    seed = queue.stop.snapshot(bytes(mem))
    clear = {block.FAIL,replay.PHASE,replay.ACTIVE,replay.ACK,p.MODE,p.ADMIT,p.COUNT,
             p.TERM,p.WAIT+1,p.loss.LOSS,*range(p.F,p.F+5)}
    if any(mem[k] for k in clear) or mem[p.WAIT]!=255:
        raise ValueError('Earlier transport or reader state')
    assert mem[0x66a]==mem[0x66b]==24 and mem[0x626]==mem[0x627]==4
    return dict(at=seed['at'],memory=seed['memory'],zero=sorted(clear),wait=mem[p.WAIT],
                tx=mem[0x66a],rx=mem[0x626])


def capture(*args):
    original = queue.check
    rows = []
    def check(mem,sp):
        rows.append(initial(mem))
        return original(mem,sp)
    with patch.object(queue,'check',check):
        queue.replay(*args)
    seed, = rows
    return seed


def contexts_on(contexts):
    counts = []
    for pc in PROBES:
        probes = [u[1] for ctx in contexts.values() for u in ctx['graph'] if u[0][0]==pc]
        if set(probes)!={1}:
            raise ValueError('Missing I-bit proof at '+hex(pc))
        counts.append(len(probes))
    return counts


def linked(root,archive):
    def observe(ins,labels,contexts,closed,sites,cost,target,cumulative):
        for pc in PROBES:
            assert front.fault.dms.axes.op(ins,pc)==('in','r0, 0x3f')
        return contexts_on(contexts)
    with patch.object(front,'collect',observe):
        count,contexts = front.linked(root,archive)
    assert count==39736
    with patch.object(block.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = block.fault.prepare(archive,root)
    img = block.boot.linked.Image(archive,block.x.BOARD)
    block.linked(img,ins,irq,g,r,c)
    block.controls(img,ins,irq)
    return contexts


def time(timer,rx):
    if (timer,rx)!=(499,82):
        raise ValueError('Changed minimum service')
    assert t.START==-12 and t.PERIOD==3001 and t.LIMIT==1279
    assert phase.shift.START-phase.shift.MARK==10000
    assert block.LIMIT==4096 and t.wall()['reti']==2667
    end = phase.END+10000
    byte,line = [(block.LIMIT-1)*width for width in (11,32)]
    flags = [10000+t.START+k*t.PERIOD for k in range(6)]
    assert 0<min(flags) and max(flags)+2667<byte
    # Charge strictly completed earlier reads only. A successful store
    # is required before the RX can be counted at its full cost.
    earlier = [i for i in range(64) if 10000+640*i+t.LIMIT+rx-t.READ<byte]
    assert earlier==list(range(53))
    earliest = byte+len(flags)*timer+len(earlier)*rx
    assert (end,byte,earliest,line)==(51599,45045,52385,131040)
    ms = p.age.millis(end)
    assert ms==6 and end<min(earliest,line) and ms<201<2000
    return dict(window=end,byteOwn=byte,lineOwn=line,priorRx=len(earlier),idle=len(flags),
                byteByWork=earliest,ms=ms)


def run(root,archive):
    if not __debug__:
        raise ValueError('Active assertions required')
    with redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()):
        counts = linked(root,archive)
    return dict(build=2995,contexts=counts,timing=time(499,82),requiresPrefix=True,
                conditional=True,releaseProof=False,physicalAcceptance=False,serverProof=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Active assertions required')
    mode = sys.argv[1:2]==['replay']
    args = sys.argv[2:] if mode else sys.argv[1:]
    print('WAIT_RXTX',json.dumps((capture if mode else run)(*map(Path,args)),sort_keys=True))
