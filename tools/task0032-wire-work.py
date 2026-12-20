"""Charge the actual heated V2 burst in one shared dispatch window.
Keep X service tagged by generation separate. Check signed E demand
against real simulated edges, including approach and final drain.
All costs are observations except the labelled CFG path floor.
"""
from pathlib import Path
import json
import runpy
import sys
from unittest.mock import patch

ROOT = Path(__file__).parent
DETAIL = runpy.run_path(str(ROOT/'task0032-v1-detail.py'))
XEF = runpy.run_path(str(ROOT/'task0032-xef-window.py'))
BALANCE = runpy.run_path(str(ROOT/'task0032-v1-balance.py'))['balance']
BURST = runpy.run_path(str(ROOT/'task0032-xef-burst.py'))
ELF = {
    "RF1000": "cb89ab98005a640dd4d8d9ce4453a6b67d2af5572bd303b5fc32364823b6cfe3",
    "RF2000": "a26112be286d934242459657791721ec9109398a82efc7b2e632e4413cea774e",
    "RF2000v2": "13fb91cf5e02b2982e87ddc58eb628227c7f4faa585c30f5204004ff76c81708",
    "RF2000-X44": "8bbb55ed6b1e0de7de58c66327dcf148246fd87b327bb3be8fcc40c6950b9e5f"
}


def measure(row, mode):
    assert row['board'] in ELF and mode in ('v2-75','v2-100','v2-20k')
    ledger = XEF['measure'](row,mode)
    a,b = ledger['start'],ledger['end']
    costs = row['commandExecutionCosts'][64:192]
    assert [r['line'] for r in costs]==list(range(79,207))
    calls = row['actualPlanner']['completedCalls']
    own,counts = DETAIL['g1_split'](costs,calls)
    assert sum(own.values())==ledger['g1']
    check = DETAIL['irq_split'](row,a,b,sum(ledger['irq'].values()))
    assert {v:data['own'] for v,data in check.items()}==ledger['irq']
    wait = [r for r in calls if r['kind']=='PrintLine::waitForFreeLine(' and 79<=r['line']<=206]
    assert len(wait)==128
    blocked = sum(r['countAtEntry']==40 for r in wait)
    poll = sum(r['ownBodyCycles'] for r in wait)
    assert poll==own['PrintLine::waitForFreeLine']
    # Exclude every wait body, even the non-blocked fast path.
    # This sensitivity is not a prediction of a different binary.
    assert ledger['elapsed']==sum(ledger['irq'].values())+ledger['foregroundOther']+sum(own.values())
    balance = BALANCE(row['extrusion'])
    return dict(ledger,blocked=blocked,exclusiveG1=own,g1LessWait=ledger['g1']-poll,
                balance=balance,wire=row['inputFrameSha256'],txOrder=row['actualTx'].get('emptyCompletionStore'))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    from hashlib import sha256
    evidence, archive, board, mode = sys.argv[1:]
    image = Path(evidence)/board/'build/Repetier.ino.elf'
    assert sha256(image.read_bytes()).hexdigest()==ELF[board]
    DETAIL['check_g1_split']()
    DETAIL['check_irq_split']()
    DETAIL['controls']()
    results=[]
    def capture(row):
        observed=BURST['verify'](row)
        results.append(measure(row,mode))
        return observed
    run=BURST['run']
    with patch.dict(run.__globals__,verify=capture):
        run()
    assert len(results) in (1,2)
    for result in results:
        print('WORK',json.dumps(result,sort_keys=True),flush=True)
