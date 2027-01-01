"""Minimum work to leave m or more completions strictly after the cut."""
import json

MIN = dict(prefix=219,regular=285,idle=397,pwm=232)


def bound(n,remain,*,regular=0,idle=0,fg=6698,rx=82,price=None):
    """Last safe first phase plus total extra wire gaps before the cut."""
    if not 1<=remain<=n or min(regular,idle,fg,rx)<0:
        raise ValueError('bad cut')
    c = MIN if price is None else price
    base = fg+regular*c['regular']+idle*c['idle']+c['prefix']
    # After k complete, read and returned RXs the next end needs t > s.
    # B1 due <=4096, hence serviced before RX8. No coalescing or masks.
    options = [(base+k*rx+(k>=8)*c['pwm']-640*k,k) for k in range(n-remain+1)]
    through,k = min(options)
    return dict(through=through,k=k,work=through+640*k)


def check():
    if not __debug__:
        raise ValueError('assertions required')
    rows = [bound(16,3,regular=r,idle=i) for r,i in
            ((0,0),(1,0),(0,1),(2,0),(1,1),(0,2))]
    assert [r['through'] for r in rows]==[-105,180,292,465,577,689]
    assert all(r['k']==13 for r in rows)
    return dict(threeOfSixteen=rows,fourOfSixteen=bound(16,4),
                threeOfSeventeen=bound(17,3,idle=2),
                conditional=True,runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(),sort_keys=True))
