"""X44 interim images. Last release -> old A at a vacant-queue grant."""
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import arm_current as arm, current, first_e, follow_arm, phase

# Reapply the routing assumptions of joint/wait_vacant after relocation.
IDLE = {0xebf0:0xebf4,0xebea:0xec0e,0x30e1a:0x30e46,
        0x30ec0:0x30ee4,0xed04:0xecda,0x30f28:0x30f4a,0xe816:0xe822}
ENABLED = {0xec84:0xec88,0xec8a:0xec8c}
SMALL = ENABLED | {0xec92:0xec96,0xecc0:0xecc2}
ROUTES = [ENABLED|{0xec92:0xec94}, SMALL|{0xeca2:0xeca4}, SMALL|{0xeca2:0xeca6}]
FUTURE = arm.CLEAR | {0xec3c:0xec3e,0x30fec:0x30ff6,0x31010:0x31012,0x31026:0x31028}


def idle(g,blocked,cost):
    start, = (u for u in g if u[0]==0xec26)
    def tail(gates):
        view = arm.select(g,gates)
        sub = view.subgraph(nx.descendants(view,start)|{start})
        end, = (u for u in sub if not sub[u])
        assert end[0]==0xe6a2 and set(sub)-blocked=={start}
        assert {0xebf4,0xecda,0xe854} <= {u[0] for u in sub}
        return arm.ends(sub,start,cost)[end]+5
    totals = [[tail(IDLE|r|gate) for r in ROUTES] for gate in ({},FUTURE)]
    assert totals==[[587,604,610],[572,589,595]],totals
    return totals


def credit(i):
    if i not in range(36,41):
        raise ValueError('only I=36..40')
    response = 3963+262+9
    cycle = (i+2)*64+response
    turn = 42*64+response
    first = 159+response
    return dict(response=response,direction=turn,step=cycle,
                fromBooking=1378+128+response+2*turn+1,
                onePulse=first,oneOff=first+cycle,
                twoFirst=first+turn,twoSecond=first+turn+cycle,
                twoOff=first+turn+2*cycle)


def grant(a,grant=392,tx=84):
    base = tx+595+grant
    if a not in (0,145,231):
        raise ValueError('use a reviewed COMPA price')
    # One contender. Earliest read sees its whole price unless
    # a lower bound strictly excludes A at the first selection.
    picks = [base+(a+2 if a else 0)+84*k for k in range(3)]
    assert picks[-1]<1532 and picks[-1]+82<3*640
    assert phase.required(picks,1532)==max(1,picks[0]+33-1279)
    return dict(first=base,charged=picks[0]+33,strictFrom=phase.required(picks,1532),
                modelFrom=phase.required(picks,1532,32),third=picks[2]+82,
                afterDIR=2744-1-base,afterPulse=2544-1-base,
                tc=2996-picks[2]-1,zTc=5998-picks[2]-1)


def check(source,*archives):
    current.bind(archives)
    with ZipFile(archives[0]) as z:
        cpu = json.loads(z.read('task0032/irq-cpu.json'))
        assert cpu['testedMerge']==current.CURRENT
        t1 = cpu['boards'][first_e.BOARD]['17']
        assert t1['unresolvedAdmissionMaskedCycles']==0
        assert t1['acyclicAdmissionMaskedBodyCycles']==1378
    costs = []
    saved = follow_arm.widths
    def inspect(*args):
        costs.append(idle(*args))
        return saved(*args)
    with patch.object(follow_arm,'widths',inspect):
        follow_arm.run(source,*archives)
    assert costs[0]==costs[1]
    return dict(sha=current.CURRENT, idle=costs[0], deadlines=[credit(i) for i in range(36,41)],
                booking=[grant(a) for a in (0,145,231)],
                conditional=True,runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
