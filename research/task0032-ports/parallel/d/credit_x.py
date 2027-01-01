"""Combine C's N58 credit and ACK timing with D's X interrupt window.

Supply the text output of C's credit_bound with both archives, the 3006
x_pair JSON and x_prior JSON. See credit_x.md for time origins.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from parallel.d import x_required, x_pair

C_REV='6572c9a95fcb93bba5cb89c29f26a87e9952becd'
C_SHA='83c282ad0a043bcc6695db68c50d21cff84807434a0e19db2409d9b39531291a'
PRIOR='3b205fdee5819c4797cd4f4ada0a25a81c867c59e0aab08aeb98f7f7f95a9373'
FRAME=640


def earliest(d):
    """Least solution of t >= 1900+d+82*floor((t-1)/640)."""
    if type(d) is not int or d<0:
        raise ValueError('bad pre-ACK work')
    t=1900+d
    while True:
        u=1900+d+82*((t-1)//FRAME)
        if u==t:
            return t
        t=u


def deadline(g,d=0,idle=0):
    """Latest N63 end relative to R. A later binding credit has its own cap."""
    if type(g) is not int or not 65<=g<=70 or type(idle) is not int or idle<0:
        raise ValueError('outside C credit envelope')
    # Uninterrupted N59..N63, or a later binding credit with C_j <= 68.
    return max(0,(88-g)*FRAME-earliest(d)-42-idle,(68-g)*FRAME)


def budget(limit,left=2,work=901,rx=82,pwm=232):
    """Required separate execution F+W before TX; max over counts with their own phase."""
    if type(limit) is not int or not 0<=limit<=95*FRAME or left not in (0,1,2):
        raise ValueError('invalid horizon')
    cases=[]
    for n in range(left+1,(limit+FRAME-1)//FRAME+1):
        phase=min(FRAME,limit-(n-1)*FRAME)
        need=x_required.required(n,left,phase,work,rx,pwm)
        cases.append((need,n,phase))
    return max(cases,default=(0,0,0))


def threshold(g,available,before):
    """Extra pre-ACK work or extra occupied line time after the ACK store."""
    def enough(value):
        t=deadline(g,d=value) if before else deadline(g,idle=value)
        return budget(t)[0]<=available
    lo,hi=-1,95*FRAME
    if not enough(hi):
        raise ValueError('binding credit still open')
    while lo+1<hi:
        mid=(lo+hi)//2
        if enough(mid):
            hi=mid
        else:
            lo=mid
    return hi


def run(credit,paired,prior):
    if not __debug__:
        raise ValueError('enable assertions')
    if sha256(credit.read_bytes()).hexdigest()!=C_SHA:
        raise ValueError('need C credit_bound from both named archives')
    if sha256(paired.read_bytes()).hexdigest()!=x_required.PAIRS['3006']:
        raise ValueError('wrong paired input')
    if sha256(prior.read_bytes()).hexdigest()!=PRIOR:
        raise ValueError('wrong prior input')
    pair=json.loads(paired.read_bytes())
    pre=json.loads(prior.read_bytes())
    assert pair['sha']==pre['sha']==x_pair.INPUTS['3006'][0]
    c=json.loads(credit.read_bytes().splitlines()[-1])
    assert c['conditional'] and c['preTX']['67']=={'16':930,'17':372,'18':0}
    assert pair['services']['rxPublish']==82 and pair['services']['pwmMin']==232
    assert min(pair['work']['productive'].values())==901
    assert pre['regular']==285 and pre['masked']==1006
    assert pre['rows']['oneX']['extra']==pair['work']['withX']==680
    assert pre['rows']['oneX']['by']['one']==6703
    rows={}
    for g in range(65,71):
        limit=deadline(g)
        rows[g]=dict(last=limit,need=[budget(limit,r) for r in (2,1,0)])
    need,n,phase=rows[67]['need'][0]
    assert (need,n,phase)==(7377,18,372)
    assert 6704+680-need==7
    origins={}
    for extra in (0,285,285+121,2*285,680):
        origins[extra]=[threshold(67,6704+extra,before) for before in (True,False)]
    assert origins[0]==[673,755] and origins[680]==[0,0]
    return dict(sha=pair['sha'],credit=C_REV,conditional=True,releaseProof=False,
                runHistory=False,work=rows,extraAt6704=origins)


if __name__=='__main__':
    if len(sys.argv)!=4:
        raise SystemExit('credit_bound.txt 3006.json prior.json')
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
