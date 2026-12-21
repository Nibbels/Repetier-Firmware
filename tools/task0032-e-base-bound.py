"""Conditional positive nominal E residual and direction cost for H1.

Arguments are production checkout, diagnosis checkout, #2977 Canonical ZIP.
Project only. The firmware in #2977 still uses two units in both directions.
No revised image response, slot, mechanical, or release claim.
"""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
import hashlib
from itertools import product
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

if not __debug__ or len(sys.argv)!=4:
    raise SystemExit('Pass production, diagnostic and Canonical #2977 ZIP with assertions enabled')
main,probe,path = (Path(arg).resolve() for arg in sys.argv[1:])
sys.path.insert(0,str(probe/'tools/task0032-point5'))
import queue_e_bounds as h1
arrival = runpy.run_path(str(main/'tools/task0032/advance_arrival.py'))


def direction(d,base):
    """Charge every alignment after the first to a disjoint interval.

    Negative alignments still need signed excursions of at least two. The
    same holds for positive alignments except +1 with zero lead. Since the
    preceding negative alignment, q=pending-lead started negative. A reverse
    physical pulse cannot take q above zero and a lead change preserves q.
    Hence every weak positive interval contains a positive base/ECMP step.

    With v total positive additions, b absolute base additions, p ordinary
    positive excursions and m negative excursions, the strong count s<=p
    and weak count w<=b satisfy 2*s+w<=v. The old positive variation upper
    still covers actual increases. A rounded-up fractional release cannot
    raise lead above its previous value. Keep the two boundary vectors.
    """
    v = d['positiveAdditionsUpper']
    p,m = d['positiveExcursionsUpper'],d['negativeExcursionsUpper']
    possible = min(v,p+base,(v+base)//2)
    return min(possible+m+3,2*min(possible,m)+4)


@lru_cache(None)
def service(balance,old,lead):
    options = {(balance,old,0)}
    sign = 1 if balance>0 else -1
    if not balance or (old!=sign and (balance==-1 or balance==1 and lead)):
        return options
    for delivered in range(abs(balance)+1):
        options.add((balance-sign*delivered,sign,int(old!=sign)))
    return options


def advance(states,inc,lead):
    after = {}
    for (p,old),n in states.items():
        for pending,orientation,added in service(p+inc,old,lead):
            key = pending,orientation
            after[key] = max(after.get(key,0),n+added)
    return after


def envelope(events):
    w = arrival['signed_excursion_weights']([[(n,False)] for n in events])
    return arrival['signed_excursion_window']([100]*len(events),w,10000)


def explore():
    states = {(0,0):0}
    witness = (-2,1)*3
    for step in witness:
        states=advance(states,step,0)
    old = envelope(witness)
    assert states[0,1]==6 and old['directionServicesUpper']==4 and direction(old,3)==9
    print('three -2/+1 cycles: actual 6, old 4, candidate 9 incl. two boundary vectors')
    checked = 0

    def visit(prefix,lead,states,positive):
        nonlocal checked
        if len(prefix)==5:
            return
        actions = [(n,lead,int(max(n,0))) for n in range(-2,3)]
        actions += [(v-lead,v,0) for v in range(3) if v!=lead]
        for inc,target,base in actions:
            events = prefix+(inc,)
            post = advance(states,inc,target)
            upper = direction(envelope(events),positive+base)
            assert max(post.values())<=upper-2
            checked += 1
            visit(events,target,post,positive+base)
    for lead in range(3):
        seed=advance({(p,d):0 for p,d in product(range(-5,6),range(-1,2))},0,lead)
        visit((),lead,seed,0)
    assert checked==3*sum(7**i for i in range(1,6))
    print('direction prefixes',checked,'with 33 states per initial lead PASS')


def compare(board,rows):
    counts=Counter()
    for case in rows:
        for record in case['windows']:
            old=record['independentFixedProfileECompareUpper']
            if old is None:
                continue
            env=record['independentPreparedChainEnvelope']
            d=env['fixedProfileDirectionEnvelope']
            bound=direction(d,env['absoluteBaseAdditionsUpper'])
            counts['windows']+=1
            def budget(limit):
                mutations=env['atomicAdditionsUpper']
                return arrival['window_service_budget'](
                    record['windowCycles'],d['carryPendingUpper'],env['absoluteAdditionsUpper'],
                    mutations,old['calibratedDetails']['intervalTicks'],
                    cold_starts=mutations+1,direction_services=limit,guard_arms=mutations+1)
            assert budget(d['directionServicesUpper'])==old
            counts['direction increases']+=int(bound>d['directionServicesUpper'])
            counts['compare increases']+=int(budget(bound)['upperServices']>old['upperServices'])
    print(board,dict(counts))


def check():
    assert hashlib.sha256(path.read_bytes()).hexdigest()=='2ea7914b817afb25c22cbf0f65a5710eb5c69aea96fc82b444815b492f253c44'
    with ZipFile(path) as z:
        def load(name):
            result=json.loads(z.read('task0032/'+name+'.json'))
            assert result['testedMerge']=='f3eb2e0e0b90f65de5eb040e3f81317a1f583374'
            return result['boards']
        timers=load('advance-service')
        steps=load('e-service-admission')
        reports=load('joint-chain-window')
        for board in h1.BOARDS:
            service=timers[board]
            assert service['elfSha256']==hashlib.sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()
            slot=h1.slot_floor(z,board)
            response=service['pendingAdmission']['pendingToSelectionUpperCycles']+service['ownInvocationUpperCycles']
            interval=steps[board]['periodTicks']
            block,setup=h1.service(interval,response)
            for ratio,den in ((h1.FIVE,15),(h1.UNIT,27)):
                result=h1.bound(slot,block,setup,F(1,den),ratio,23)
                # If q>0 remains, p=q+lead stays positive and eligible.
                # A q-positive epoch starts with q<=0, saving one unit
                # vs. the previous p>=2 epoch. Only base/ECMP or physical
                # delivery changes q. Keep the negative count unchanged.
                positive=result['qMax']-1
                assert positive==4
                print(board,den,'slots',slot,'R',response,'B',block,'F',setup,
                      'q+',positive,'first',setup+block,'surviving FIFO',setup+positive*block)
            compare(board,reports[board]['cases'])


if __name__=='__main__':
    explore()
    check()
