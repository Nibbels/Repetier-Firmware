"""X44 #2995. Joint read bounds after TOV3, including a negative E balance."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxdebt as x, wait_rxpostreview as review

s,v,rx,prev = x.s,x.v,x.rx,review.prev
PINS = {
    'POSTREVIEW':'be3727a8ad4004c43f09f34f84839fb09d345688c78b697f3544b0f2a951521c',
    'DEBT':'1364d85a0b14a34bfae2360f5891740ec6bd75525ce57f834503f1d95c75953b',
    **{k:x.PINS[k] for k in ('NEXTCUT','LATEFG','LATEGRID')},
}


def off(row,service,o):
    if row['packet'] in (81,82):
        if row['nextA'] is not None or row['mask']!=517:
            raise ValueError('Unexpected active COMPA')
        return None
    t = row['nextA']
    if (row['packet']!=83 or row['mask']!=519 or t is None or t<=row['at']
            or t-row['compa'][-1][1]<rx.GAP or row['pending'] or row['ticks']!=256):
        raise ValueError('Expected the stop after X2340 and a pending feature')
    end = t+service['compa']+prev.pulse.OFF
    if end+rx.p.TAIL-v.READ>=o[0][1]:
        raise ValueError('The disable may still reach an overflow')
    return end


def costs(wide,one,pair,disable):
    if not 0<one<=pair or len(wide)!=6 or wide!=sorted(wide):
        raise ValueError('Expected a bounded Timer0 pair and monotone opening costs')
    limits = []
    for k in range(3):
        wait = prev.pulse.price(k,wide,0,one,pair)
        if disable is not None:
            wait = max(wait,s.TX+v.READ+k*v.RX+prev.pulse.OFF+wide[k+2]+one)
        if wait>prev.rank(k):
            raise ValueError('Unproved RX deadline',k,wait)
        limits.append(wait)
    return limits


def packet(row,graph,curve,cal):
    n = row['packet']
    first = row['firstByte']
    last = prev.hot.last(first)
    stop = last+rx.p.TAIL
    assert x.fg.window(row['at'],stop)==1 and first==cal['first'][n-77]
    schedule = x.trajectory(row)
    assert graph['motion'][n-81]==schedule
    start,excluded = x.WINDOWS[n]
    b,o = x.grid.calendar(row['at'],stop)
    if not (row['at']<min(row['nextT'],first) and (b[0][1],o[0][1])==(row['nextB'],row['nextO'])
            and not row['irq'] and row['enabled'] and not row['skip'] and not row['fifo']):
        raise ValueError('Expected an open foreground boundary')
    paths = {x.name(k,0):graph['paths'][x.name(k,0)] for k in range(start,excluded)}
    if min(q['minimum'] for q in paths.values())<=5 or max(q[2] for q in o)>85:
        raise ValueError('Unpriced Timer1 or overflow')
    wide = rx.costs(paths,curve,True)
    heavy = max(c for _,_,c in b)
    service = prev.r.tail.n.response(wide,heavy,85,rx.GAP)
    lag = heavy+curve[0]+6
    wall = x.timer.service.service(max(q['full'] for q in paths.values()),9800,True)
    flag = row['nextT']
    for k in range(start,excluded):
        flag += x.timer.interval(paths[x.name(k,0)],x.period(k),lag,wall)[0]
    assert flag==graph['following'][n-81]['earliest'] and flag>stop
    carry,span = rx.p.horizon(service)
    if span>=4032:
        raise ValueError('Multiple Timer0 flags in a single wait')
    dates = x.grid.calendar(max(row['at'],first-carry),last+prev.hot.selection())
    one,pair = rx.p.bounds(dates,span)
    assert [one,pair[0],pair[-1]]==cal['windows'][n-77]
    disable = off(row,service,o)
    limits = costs(wide,one,pair[-1],disable)
    return dict(packet=n,first=first,last=last,stopX=excluded,earliest=flag,
                service=service,disableEnd=disable,byRun=limits)


def run(traces,*inputs):
    if not __debug__:
        raise ValueError('Assertions required')
    pre,graph,state,front,cal = [s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:len(PINS)],strict=True)]
    assert front['prior']['NEXTCUT']==PINS['NEXTCUT'] and front['through']==cal['through']==x.grid.END
    assert cal['sync']==[7297562,28672,7310522] and cal['sync'][2]<front['intervals'][1][0]
    assert front['eInhibit']==0 and front['arbitraryExtra']==6
    rows = state['cuts'][4:6]+state['extra'][1:]
    assert [row['packet'] for row in rows]==[81,82,83]
    assert [row['step'] for row in rows]==[2270,2311,2340]
    memory = review.capture(inputs[len(PINS):],rows)
    prior = pre['observed']
    packets,states = [],[]
    for n,row in enumerate(rows,81):
        states.append(review.projection(row,memory[row['at']]))
        record = packet(row,graph,front['narrow'],cal)
        count,end = review.check(n,prior,row,record)
        prior = [count,end,cal['first'][n+1-77]]
        packets.append(record)
    observed,checks = prev.replay(traces,81,packets)
    assert prior==observed==[1518,7604230,7725448]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=packets,observed=observed,states=states,checks=checks)


if __name__=='__main__':
    print('WAIT_RXDEBTSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
