"""Find a local backstep even if the total reverse count is unchanged."""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
import solo_feed_debt_check as debt
from solo_reuse_check import RECORDS,suite

BASE={0:'8b14a381f1fe7a0bd058ada05b10c475368c36b0ddae9a6237411381b86c9251',
      275:'2e38d032f2471cb32dc359129d16c79854523cdbedf329502b7a6b33cd0e373f'}
DRAIN={'1a':0x2eed0,'reuse':0x1e146,'reuseinline':0x31692}


def profile(d,name,timing):
    observed=[]
    ledger=debt.ledger
    def capture(events,ready,timing,x):
        observed.append((events,x))
        return ledger(events,ready,timing,x)
    with patch.object(debt,'ledger',capture):
        report=debt.trace(d,d['eLog'],DRAIN[name],timing)
    (events,x),=observed
    pos=q=lead=0
    trace=[]
    reverse=[]
    for t,kind,value in events:
        if kind=='step':
            if value<0:
                reverse.append(pos)
            pos+=value
            q-=value
        if kind in ('base','lead'):
            q+=value
            if kind=='lead':
                lead+=value
        i=bisect_right(x,t)
        if 2271<=i<=2287:
            trace.append((i,kind,value,q,lead,pos,t))
    assert (pos,q,lead)==(896,0,0) and len(reverse)==len(report['reverse'])
    print(name,d['ms'],'positions before backsteps',reverse,'X, event, delta, pending, lead, E, tick',trace)
    return reverse,trace,x,report['reverse']


def main(booking,base,records,inline):
    debt.endpoint.terms(booking)
    timing=json.loads(booking.read_bytes())['timing']
    with patch.dict(suite.checks.RECORDS,RECORDS):
        suite.checks.bind('reuse',[records])
        suite.checks.bind('reuseinline',[inline])
    for ms in (0,275):
        raw=(base/f'debt-1a-{ms}'/'wet.json').read_bytes()
        assert sha256(raw).hexdigest()==BASE[ms]
        old,a,_,before=profile(json.loads(raw),'1a',timing)
        assert [r[:6] for r in a]==[
            (2271,'lead',-1,-1,17,122),(2276,'base',1,0,17,122),
            (2284,'lead',-1,-1,16,122),(2286,'base',1,0,16,122)]
        for name,folder,drop,forward,backward,setup in (
                ('reuse',records,2277,121,332,2808),('reuseinline',inline,2279,129,567,3024)):
            d=suite.checks.read(folder,'pause275' if ms else 'feed')
            new,b,x,after=profile(d,name,timing)
            assert [r[:6] for r in b]==[
                (2276,'base',1,1,18,122),(2276,'step',1,0,18,123),
                (drop,'lead',-1,-1,17,123),(2286,'lead',-1,-2,16,123),
                (2286,'dir',-1,-2,16,123),(2286,'base',1,-1,16,123),
                (2287,'step',-1,0,16,122)]
            assert x[2276]-b[1][-1]==forward and b[-1][-1]-x[2286]==backward
            assert b[-1][-1]-b[4][-1]==setup and after[0]==(45,b[-1][-1])
            assert old[-7:]==list(range(903,896,-1)) and new==[123]+[v for v in old if v!=789]
            if ms:
                assert len(old)==len(new)==20 and old[8]==789 and before[8][0]==238
            else:
                assert len(old)==7 and len(new)==8


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply booking.json directory-with-debt-1a-runs reuse-run reuseinline-run')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
