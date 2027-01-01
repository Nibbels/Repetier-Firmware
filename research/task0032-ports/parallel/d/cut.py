"""One recorded X44 cut on the inner X path, time zero at TX selection.

All arguments are observations or certified bounds from ONE timeline.
See cut.md for the required path and prior-state conditions.
"""
from argparse import ArgumentParser
import json
from parallel.d import phase, pwm_short

# Lower bounds from vector target to TCNT0 probe and through enabling STS.
STARTS = {'base':(449,458),'extra':(527,536),'lead':(520,529),'any':(449,458)}


def assess(*,wrap,n,tc,z,rest,x,kind='any',tx=84,grant=392,
           no_publication=False,miss=0):
    if (any(type(i) is not int for i in (wrap,n,tc,z,rest,x,tx,grant,miss))
            or type(no_publication) is not bool or not 1<=wrap<=16384 or n<1
            or not 0<=tc<=65535 or not -65535<=z<=65535 or kind not in STARTS
            or rest not in (0,36,40) or not 1<=x<=tx or tx not in (74,84)
            or grant not in (334,381,392,394,516,537) or (miss and not no_publication)):
        raise ValueError('unsupported X44 cut')
    b = 1+(wrap+63)%4096
    row = ((b-wrap-64)//4096)%4
    if row!=n%4:
        raise ValueError('B service number and Timer0 phase disagree')
    price = (pwm_short.by_index(n,miss=miss) if no_publication
             else phase.first_e.PWM[row])
    probe,enabled = STARTS[kind]
    # Compare already due on a retained target, else first newly written target.
    a = enabled+2544 if not rest else min(enabled+2470,probe+2+64*(rest+1))
    a -= tc+4
    t = min(3000,6002-z)-tc-4
    horizon = min(t,a)
    data = dict(nextB=b,bCost=price,timer1From=t,compaFrom=a,until=horizon,
                strict=False,model=False,runHistory=False,releaseProof=False)
    if horizon<=tx+487:
        return data
    # Until the last useful selection, at most one B and one overflow.
    slots = list(phase.choices(tx+487+grant,wrap,b,price))
    if slots[-1]+82>=4096:
        raise ValueError('second B possible')
    strict = phase.required(slots,horizon)
    model = phase.required(slots,horizon,32)
    data.update(strictFrom=strict,modelFrom=model,
                strict=strict is not None and x>=strict,model=model is not None and x>=model)
    if slots[0] < horizon:
        data['readBy'] = slots[0]+33
    for i,slot in enumerate(slots):
        if slot>=horizon:
            break
        if data['model'] and slot+82<x+(i+1)*640:
            data['gapBy'] = slot+82
            break
    return data


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    for name in ('wrap','n','tc','z','rest','x'):
        cli.add_argument('--'+name,required=True,type=int)
    cli.add_argument('--kind',choices=STARTS,default='any')
    cli.add_argument('--tx',type=int,default=84)
    cli.add_argument('--grant',type=int,default=392)
    cli.add_argument('--no-publication',action='store_true')
    cli.add_argument('--miss',type=int,default=0)
    print(json.dumps(assess(**vars(cli.parse_args())),sort_keys=True))
