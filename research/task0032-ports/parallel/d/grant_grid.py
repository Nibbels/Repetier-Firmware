"""Work before the heater cut with an unbroken Timer0 compare-B grid."""
import json
from parallel.d.grant_wire import MIN


def earliest(base):
    """Minimum s with s >= base + work for every B strictly before s."""
    if type(base) is not int or base<1:
        raise ValueError('positive CPU time required')
    s = base
    while True:
        t = base+MIN['pwm']*((s-1)//4096)
        if t==s:
            return s
        s = t


def bound(n,remain,*,regular=0,idle=0,clear=True,fg=6698,rx=82):
    args = (n,remain,regular,idle,fg,rx)
    if (any(type(v) is not int or v<0 for v in args)
            or not 1<=remain<=n or type(clear) is not bool):
        raise ValueError('bad cut')
    base = fg+regular*MIN['regular']+idle*MIN['idle']+MIN['prefix']
    options = []
    for k in range(n-remain+1):
        # kth completion >= 1+(k-1)*640. Any earlier B wins over RX.
        paid = max(0,(k-1)*640//4096)
        direct = base+k*rx
        s = direct+paid*MIN['pwm']
        if clear:
            s = max(s,earliest(direct))
        options.append((s-k*640,k,s))
    through,k,work = min(options)
    return dict(through=through,k=k,work=work)


def check():
    if not __debug__:
        raise ValueError('assertions required')
    rows = [bound(16,3,regular=r,idle=i) for r,i in
            ((0,0),(1,0),(0,1),(2,0),(1,1),(0,2))]
    assert [r['through'] for r in rows]==[127,412,524,697,809,921]
    assert all(r['k']==13 for r in rows)
    more = bound(17,3,idle=2,clear=False)
    assert more==dict(k=14,through=363,work=9323)
    return dict(clearThreeOfSixteen=rows,threeOfSeventeen=more,
                conditional=True,runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(),sort_keys=True))
