"""X44 #2995, one more motor handover after an early queued retry."""
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_phase as phase
import solo_tx_retry as retry
from joint import fgwait_motors as motors

PAIR = (0xe7a8,0xa710)
PAIRS = motors.PAIRS|{PAIR}


def linked(g,start,ins,irq,*args):
    table = retry.slots.bounds(g,start,ins,irq,unrestricted=True)
    assert not table['no_retry'][retry.FIRST][1]
    assert (retry.FIRST,retry.STEP)==(0xe7a8,0x2d216)
    prices,_ = retry.bounds(g,start,ins,irq)
    assert prices['settled']==(337,337,332) and prices['sticky']==(386,386,381)
    return max(prices['settled'])


def check(archive,root):
    result = motors.check(archive,root)
    assert result['retire']=={'0x28454':414,'0x31464':290}
    assert (result['scanCLI'],result['scanA'],result['scanReject'])==(183,162,61)
    proofs = []
    def record(*args):
        proofs.append(linked(*args))
    with redirect_stdout(None):
        phase.run(Path(root).resolve(),Path(archive).resolve(),follow=record)
    limit, = proofs
    return dict(**result,retry=limit)


class Proof(motors.Proof):
    def timelines(self,case,key,split):
        if key!=PAIR:
            yield from super().timelines(case,key,split)
            return
        pc,p = key
        assert p not in case[5] and case[4][p][0]==214
        assert case[10][pc]=={1:561,2:563} and case[11][pc]==(175,177)
        # 7ece leaves both correction words zero. No 30fb0 suffix.
        # Pay back the four-clock retry transition of the base proof.
        tails = {j:t+337+4 for j,t in enumerate(case[11][pc],1)}
        before = (*case[:10],case[10]|{pc:tails},*case[11:])
        yield from super().timelines(before,key,split)
        # Both scans retain even the unconstrained queued prefix. As
        # in the WAIT proof, a rejection need not disable the timer.
        for cli,cap in ((183,162),(61,231)):
            row = (cli,*case[4][p][1:]) if cli==183 else (61,)*7
            branch = (*case[:4],case[4]|{p:row},*case[5:])
            for b,t,w,slots,a,o in super().timelines(branch,key,split):
                yield b,t,w,slots,min(a,cap),o


if __name__=='__main__':
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    print(json.dumps(check(archive,root),sort_keys=True))
