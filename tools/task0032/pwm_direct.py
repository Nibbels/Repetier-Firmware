"""Regression for a second Timer1 vector before PWM selection on RF2000v2."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from irq_pending import coverage


def check():
    # Keep only the intersecting spans and the complete PWM service.
    a,b,c,d,e,f,g = 21660178,21663808,21663989,21664063,21664228,21664568,21666142
    pwm = dict(start=e, end=f, due=b, rearm=e+83)
    row = dict(actualPeripherals=dict(actualPwmServices=[pwm],actualOverflowServices=[]),
               irqSpans=[dict(start=a,end=c,vector=17,nested=False),
                         dict(start=d,end=g,vector=17,nested=False),
                         dict(start=e,end=f,vector=22,nested=True)])
    assert pwm['rearm']-b==503
    with redirect_stdout(StringIO()):
        assert coverage(row)==(0,1,1)
    # Check that unrelated shapes are still rejected, including a real
    # missed deadline despite correct vector order.
    invalid = [(0,dict(nested=True)),(1,dict(nested=True)),(2,dict(nested=False)),
               (0,dict(start=b)),(1,dict(start=c-1)),(2,dict(end=f-1)),(1,dict(end=f-1))]
    cases=[]
    for i,updates in invalid:
        bad=deepcopy(row)
        bad['irqSpans'][i].update(updates)
        cases.append(bad)
    bad=deepcopy(row)
    bad['irqSpans'].insert(1,dict(start=c,end=d,vector=25,nested=False))
    cases.append(bad)
    bad=deepcopy(row)
    target=bad['actualPeripherals']['actualPwmServices'][0]
    target.update(rearm=b+4032,end=b+4040)
    bad['irqSpans'][1].update(end=b+4100)
    bad['irqSpans'][2].update(end=target['end'])
    cases.append(bad)
    for i,case in enumerate(cases):
        try:
            coverage(case)
        except AssertionError:
            continue
        raise AssertionError(('accepted invalid PWM trace',i))
    print('Direct T1 PWM regression passed, negative controls',len(cases))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    check()
