"""Probe downward adaptation after slow admissions; temporary source copies only."""
import argparse
from pathlib import Path
import sys
from unittest.mock import patch
import solo_recovery as prior

previous=prior.variant
reserve=prior.reserve
replace=prior.replace
POLICIES=('reference','warm','slow','urgent')

def variant(text,policy):
    if policy in ('reference','warm'):
        return previous(text,policy)
    if policy not in POLICIES and policy!='direct':
        raise ValueError(policy)
    if policy=='slow':
        text=previous(text,'warm')
    else:
        text=replace(previous(text,'budget'),prior.SIG,prior.WARM_SIG)
        text=replace(text,'(!queued || (queued==1 && intervals==1))',
                     '(restarted || !queued || (queued==1 && intervals==1))')
    text=replace(text,'        // Keep only windows that can take another 64 steps.', '''        const bool slowWindow=elapsed*(F_CPU/1000UL)>=2UL*LOW_TICKS_PER_MOVE*intervals;
        // Keep only windows that can take another 64 steps.''')
    if policy in ('urgent','direct'):
        text=replace(text,'            if (!seed) {','''            const bool drained=(queued<=1 || restarted) && slowWindow;
            if (!seed && !drained) {''')
    text=replace(text,'        supply.rate=supply.nextRate(sample,queued,move.stepProfile.vMax);','''        if (slowWindow && queued<ShortRun::reserveDepth && sample && sample<supply.rate)
            supply.rate=sample;
        else
            supply.rate=supply.nextRate(sample,queued,move.stepProfile.vMax);''')
    if policy=='direct':
        text=replace(text,'            uint16_t rise=(sample-rate)/8;', '''            if (count==8 && queued>=4 && queued<reserveDepth)
                return rate+(sample-rate)/2;
            uint16_t rise=(sample-rate)/8;''')
    return text

def replay(root,p,is_solo):
    # All trial branches take the producer's actual warmup argument.
    with patch.object(prior,'variant',lambda s,k: variant(s,p)):
        # Use the warm fixture to pass the real producer's restart bit.
        # Label its instrumentation with the actual policy under test.
        from contextlib import redirect_stdout
        from io import StringIO
        log=StringIO()
        with redirect_stdout(log):
            result=prior.replay(root,'reference' if p=='reference' else 'warm',is_solo,True)
        print(log.getvalue().replace('window warm ',f'window {p} '),end='')
        return result

def compare(ref,trial,is_solo):
    assert list(ref)==list(trial)
    assert all(trial[k][1:3]==ref[k][1:3] for k in ref)
    for k in reserve.ANCHORS:
        print('anchor',*k,*trial[k][3:])
    for k,caps in reserve.solo.MIXED:
        print('mixed',k[0],*trial[k][3:])
        if not is_solo:
            assert all(v<=cap for v,cap in zip(trial[k][3:],caps[2:],strict=True))
    if not is_solo:return
    for name,cases in [('grid',reserve.GRID),('phase',reserve.PHASES)]:
        for i,label in enumerate(reserve.LABELS,3):
            values=[trial[k][i]-ref[k][i] for k in cases]
            print(name,label,sum(v>0 for v in values),sum(v<0 for v in values),sum(values))
        worst=max(cases,key=lambda k:trial[k][-1]/ref[k][-1])
        print(name,'ratio',*worst,ref[worst][-1],trial[worst][-1])
        for k in cases:
            if trial[k][4]>ref[k][4]:
                print(name,'extra',*k,ref[k][4],trial[k][4])

if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout',type=Path)
    parser.add_argument('archive',type=Path)
    args=parser.parse_args()
    root=args.checkout.resolve()
    reserve.solo.verify(root,args.archive)
    sys.path.insert(0,str(root/'research/task0044-lookahead'))
    rejected=replay(root,'direct',False)
    failures=[]
    for k,caps in reserve.solo.MIXED:
        for label,actual,bound in zip(reserve.LABELS,rejected[k][3:],caps[2:],strict=True):
            if actual>bound:
                failures.append((k[0],label,actual,bound))
    assert failures==[('alternating','reverse',32,29),('short','gap',1744338,1571000)]
    print('REJECTED direct',failures)
    for solo in (False,True):
        ref=replay(root,'reference',solo)
        for policy in POLICIES[1:]:
            print('trial',policy,solo,flush=True)
            compare(ref,replay(root,policy,solo),solo)
