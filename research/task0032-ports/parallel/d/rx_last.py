"""Last visible RX after a finite host prefix on X44. Run with SOURCE 3002.zip 1438.zip."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from parallel.d import wrap18 as budget

# Ten entry clocks throughout. See wrap_current and wrap18 for the graph prices.
RX, OVF, GRID, WRAP = 86, 87, 4096, 16384
HEAVY, ORDINARY = 1402, 690


def window(proof,ticks,h,heavy,older):
    """Continuous demand from the first still pending B, overflow or RX."""
    if type(older) is not int or older not in (0,1) or not 1<=h<WRAP-64:
        raise ValueError('unsupported demand')
    fg,fragment,prefix,suffix = proof
    gap,after = budget.spacing(ticks,heavy)
    assert after>max(OVF,RX)+2 and heavy>=ORDINARY>budget.LOWER
    b = (h+GRID-1)//GRID
    rivals = b+1+older
    if rivals//2>2:
        raise ValueError('third passage not priced')
    cases = []
    for carry in (False,True):
        # If A is already running, neither a lower service nor B can be running.
        a = 1+(h+(budget.w.A if carry else 0))//gap
        base = 6+OVF+older*RX+a*budget.SERVICE+heavy+(b-int(carry))*ORDINARY
        old = 1+a+1+rivals
        staying = base+fragment[old+1]
        rows = []
        for m in range(1+rivals//2):
            kt = 1+a+1+m+2+rivals
            kf = a+6+rivals-m
            if max(kt,kf)>budget.w.LIMIT:
                raise ValueError('too many open instructions')
            parts = budget.split(suffix,prefix,kt,old,m)
            end = base+parts+budget.GATE*m+fg[kf]+budget.FINAL
            rows.append(dict(m=m,kT=kt,kF=kf,kOld=old,parts=parts,fg=fg[kf],end=end))
        cases.append(dict(carry=carry,a=a,common=base,staying=staying,rows=rows,
                          bound=max(staying,*(v['end'] for v in rows))))
    bound = max(c['bound'] for c in cases)
    if bound>=h:
        raise ValueError('selection horizon open')
    return dict(h=h,b=b,older=older,details=cases,selection=bound,reti=bound+RX)


def bounds(proof):
    assert sha256(json.dumps(proof).encode()).hexdigest()==budget.CURVES
    rows = {name:window(proof,*args) for name,args in (
        ('fixed36',(36,12288,HEAVY,0)),('fixed36Pair',(36,12288,HEAVY,1)),
        ('min30',(30,14000,HEAVY,0)),('min18',(18,15500,1132,0)))}
    assert [row['selection'] for row in rows.values()]==[12160,12251,13666,15000]
    return rows


def run(source,arduino,native):
    original = budget.w.compose
    record = {}
    def inspect(advance,stats,fg,q,costs,curves):
        report = original(advance,stats,fg,q,costs,curves)
        assert [q[i]['ownCpuBodyCycles']+budget.w.ENTRY for i in (23,25)]==[OVF,RX]
        assert report['prices'][:2]==[HEAVY,ORDINARY]
        assert report['fixed36']['direct']==3708 and report['direct']==3946
        record.update(proof=(fg,*curves))
        return report
    with patch.object(budget.w,'compose',inspect):
        base = budget.run(source,arduino,native)
    assert base['originalBody']+budget.w.ENTRY==1132
    assert (budget.w.GRID,budget.w.WRAP)==(GRID,WRAP)
    return dict(sha=base['sha'],conditional=True,releaseProof=False,
                regularOnly=True,windows=bounds(record['proof']))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
