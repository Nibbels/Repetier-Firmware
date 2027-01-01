"""When ACK59 precedes M105, slide the end bound and the next ACK by one."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from parallel.d import credit_x, credit_tx, seam_irq, x_required

PINS={
    'credit_pre.py':'a3320482823c5b3857f1a03bbba5da4a30dacac2b046d140ea66e43f4e7899a3',
    'credit_pre.md':'c2e2bc3ccce12bc12b20b0a1311d980ec2d0a4803b75e7f0057cd940cb50e9f9',
    'current_reg.md':'0471fbbfbb92eea24b7edb00566549b0e2bf4b9d45c7a5f0e869b386fc17366f',
    'current_reg.py':'2a40c25a4901cca0d391589846a2a8d3c588eec6f84eb6b5d727306143300cfe',
    'current_seam.md':seam_irq.PINS['current_seam.md']}
F=640


def limit(g):
    if type(g) is not int or not 65<=g<=70:
        raise ValueError('unsupported age')
    # Include the 80-frame case even when an earlier credit set the start.
    return max(credit_x.deadline(g,d=2069-1900),(80-g)*F)


def pause(p):
    """Only for the published LF59 and N63 timing. All credit by R."""
    entry=30519+67*F
    if type(p) is not int or not 0<=p<=entry-65280:
        raise ValueError('need N64 start by earliest possible R')
    return credit_x.budget(77440+p-entry)


def threshold(work):
    if type(work) is not int or work<pause(0)[0]:
        raise ValueError('not enough foreground work')
    lo,hi=0,8120
    while lo+1<hi:
        mid=(lo+hi)//2
        if pause(mid)[0]<=work:
            lo=mid
        else:
            hi=mid
    return lo


def observations():
    rows=[(144798601,144873649,11,12268,25679,45599,875),
          (144806601,144879607,13,14314,25903,47699,1023),
          (144812601,144886004,13,14647,25830,47965,1023)]
    post=[]
    for start,r,ring,h1,h2,next_start,tx in rows:
        g=84-ring-2
        assert g>=69 and 6714+tx<=h1<h2
        assert credit_x.budget(credit_x.deadline(g if g<=70 else 70))[0]<=6714
        assert next_start+F>h2+4084
        post.append([start,r,g,next_start+F-h2])
    h1,h2=15572,28799
    assert 6702+5628+1968+1194+80==h1
    assert (h1//F,h2//F)==(24,44)
    assert h2+1==(7+2*19)*F
    assert 390+33==423 and 390+82==472 and 641-472==169
    assert h2+641<38558
    assert 65280+19*F==77440 and 88759+F==89399
    assert (77440-73525+F-1)//F==7
    return dict(after=post,early=144860601,firstGap=169,earlyAck=144024319)


def run(c,prior,pair):
    if not __debug__:
        raise ValueError('enable assertions')
    for path,pin in {**{c/name:pin for name,pin in PINS.items()},
                     prior:credit_x.PRIOR,pair:x_required.PAIRS['3006']}.items():
        if sha256(path.read_bytes()).hexdigest()!=pin:
            raise ValueError('wrong input '+str(path))
    old=json.loads(prior.read_bytes())
    data=json.loads(pair.read_bytes())
    assert old['sha']==data['sha'] and data['services']['rx']==[82,33]
    cut=credit_tx.timing(3001,3001,old['regular'],old['masked'],82)
    assert credit_x.earliest(169)==2315
    assert limit(67)==11083 and credit_x.budget(limit(67))==(7208,18,203)
    minimum=7208-2*old['regular']
    assert minimum==6638 and minimum>max(cut['second'],credit_x.budget(16*F)[0])
    cap=limit(67)+67*F
    gap=(84+7+2)*F-cap
    assert cap==53963 and gap==5557
    assert (81+7+2)*F-cap+641>4084
    waits={f:threshold(f) for f in (6529,6585,6638,6704,7208)}
    assert list(waits.values())==[6281,6337,6390,6456,7042]
    return dict(sha=data['sha'],credit=seam_irq.REV,fg=minimum,nextGap=gap,pauses=waits,
                samples=observations(),conditional=True,releaseProof=False,runHistory=False)


if __name__=='__main__':
    if len(sys.argv)!=4:
        raise SystemExit('C_PARALLEL_C prior.json 3006.json')
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
