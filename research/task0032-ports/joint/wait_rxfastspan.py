"""X44 #2995. Handoff from N70 and independent checks of N71 and N72."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpostspan as prev, wait_rxfastpulse as pulse

PINS = {
    'POSTSPAN':'a066690cf47f0ff94b4bbc418e985134df2d16640cd76278fdfc585ae7ecceaa',
    'FASTPULSE':'83f3a50ec261c71de178e43fb9a082b5ac02280577b4213d6a3c5bdafdeb9eb1',
    'LATECUT':pulse.PINS['LATECUT'],
}


def bind(n,last,record,cut):
    first = record['first']
    if (n not in (71,72) or record['packet']!=n or cut['packet']!=n
            or record['startX']!=cut['step']+1 or record['last']!=prev.hot.last(first)
            or not last+prev.rx.p.TAIL<cut['at']<record['cleared']<first==cut['firstByte']
            or record['last']+prev.rx.p.TAIL>=record['stop']
            or cut['fifo'] or cut['reads']!=cut['received'] or cut['reads']!=68+22*(n-15)):
        raise ValueError('Different packet boundary or pending data')
    limits = record['byRun']
    if len(limits)!=3 or any(type(t) is not int or not 0<t<=prev.rank(k) for k,t in enumerate(limits)):
        raise ValueError('Unproved deadline')
    return record['last']


def run(traces,*reports):
    if not __debug__:
        raise ValueError('Enable assertions')
    earlier,proof,states = [prev.s.load(key,f.read_bytes(),pin)
            for (key,pin),f in zip(PINS.items(),reports,strict=True)]
    assert states['prior']==prev.PINS['POSTCUT'] and proof['curve']==states['curve']
    records,cuts = proof['packets'],states['cuts']
    count,last,first = earlier['observed']
    assert count==1232 and last==earlier['packets'][-1]['last'] and first==records[0]['first']
    assert len(records)==2 and len(cuts)>=3
    for n,record in enumerate(records,71):
        last = bind(n,last,record,cuts[n-71])
    assert last+prev.rx.p.TAIL==proof['through']<cuts[2]['at']<cuts[2]['firstByte']
    observed,checks = prev.replay(traces,71,records)
    assert observed==[count+44,last,cuts[2]['firstByte']]
    assert checks==[[158,0],[273,0]]
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=records,observed=observed,checks=checks)


if __name__=='__main__':
    print('WAIT_RXFASTSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
