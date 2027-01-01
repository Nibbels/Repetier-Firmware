"""Invert the productive X wire cut. Time zero is the controller entry."""
from hashlib import sha256
import json
from pathlib import Path
import sys

PAIRS={
    '3006':'2a20de40bd3f1e77e1eed90b8de0013fa89c2c0fce76467c9c4e38f15ffc116f',
    '3005':'b997fb39c2ecc98948ef816a22e2e83462f3dae2507c06e8c99c83c068ffd41b'}


def clock(last,pwm):
    """Minimum base work excluding every positive integer s strictly before last."""
    if type(last) is not int or last<1 or type(pwm) is not int or not 0<=pwm<4096:
        raise ValueError('bad time or B price')
    if last==1:
        return 0
    q=(last-2)//4096
    end=last-1-q*pwm
    previous=q*4096-(q-1)*pwm if q else 0
    return 1+max(previous,end)


def required(n,left,phase,work,rx,pwm):
    """Ensure at most left ends still follow TX; phase includes wire stalls."""
    if (any(type(x) is not int for x in (n,left,phase,work,rx,pwm)) or
            not 0<=left<n<=255 or phase<1 or work<1 or not 0<rx<640 or
            not 0<=pwm<4096):
        raise ValueError('unsupported X request')
    return max(0,max(clock(phase+640*k,pwm)-work-k*rx for k in range(n-left)))


def derive(raw,number):
    if sha256(raw).hexdigest()!=PAIRS[number]:
        raise ValueError('expected paired X result')
    data=json.loads(raw)
    w=data['work']
    price=min(w['productive'].values())
    rx,b=data['services']['rxPublish'],data['services']['pwmMin']
    rows={}
    for n in (10,16,17):
        for phase in (170,640,809):
            rows[f'{n}/{phase}']=[required(n,left,phase,price,rx,b) for left in (2,1,0)]
    each={k:required(16,2,640,v,rx,b) for k,v in w['productive'].items()}
    assert max(each.values())==rows['16/640'][0]
    return dict(sha=data['sha'],conditional=True,releaseProof=False,runHistory=False,
                work=price,rx=rx,pwm=b,perActivation=each,foreground=rows)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('supply push run number and matching x_pair JSON')
    print(json.dumps(derive(Path(sys.argv[2]).read_bytes(),sys.argv[1]),sort_keys=True))
