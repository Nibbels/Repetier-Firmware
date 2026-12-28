"""Recompute the admission estimate and the actual cap per mixed X44 command."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from solo_block_serial_check import PROFILES,check,config,controls
from solo_block_supply import WAITS
import solo_rate_check as rates


def ceiling(n,q,rate,count,divisor):
    steps=PROFILES[n-15][1]
    raw=Fraction(16000000*steps*50,7619*98)
    if q<10 and raw<250000:
        raw=250000-(250000-raw)*(q-2)/(q+1)
    paced=16000000//int(raw/steps)
    if steps>64 or not count or not rate:
        return paced,'feed'
    limit=max(rate,steps*8)
    if q<14:
        limit-=limit//8
    elif q>=32:
        limit+=limit//divisor
    return (limit,'boost' if q>=32 else 'estimate') if limit<paced else (paced,'feed')


def estimator(pre,updates):
    # N15 resets the window. N16 starts the first short interval.
    assert pre[0][5:]==pre[1][5:]==[0,0,0] and updates[16][-1]==0
    start=pre[2][-1]
    total=rate=0
    count=1
    expected=[16]
    for i,(_,n,index,q,actual,old,prior,base) in enumerate(pre[2:],2):
        assert (old,prior,base)==(rate,count,start),(n,old,prior,base,rate,count,start)
        total+=PROFILES[i][1]
        if count<8 and total<=192:
            assert rate or q>1
            count+=1
            continue
        expected.append(n)
        _,_,depth,observed=updates[n]
        assert 1<depth<40 and i+1<len(pre)
        end=pre[i+1][-1]
        assert 4<=end-start<=1000
        sample=min(31250,1000*total//(end-start))
        if not rate:
            assert depth<14
            rate=sample
        elif sample>rate:
            rise=(sample-rate)//8
            if count==8 and depth>=32:
                rise=min(rise,max(1,3*rate//16))
            rate+=rise
        elif depth<32:
            rate-=(rate-sample)//4
        assert rate==observed,(n,depth,rate,observed)
        start=end
        total=0
        count=1
    assert list(updates)==expected


def audit(d,name):
    log=d['rateTrace']
    new={r[1] for r in log['pub']}
    repeat=set(range(15,271))-new
    for n in repeat:
        assert n-1 in new and PROFILES[n-15][1:3]==PROFILES[n-16][1:3]
        assert PROFILES[n-15][-1]==PROFILES[n-16][-1]
    divisor=8 if name=='reference' else 16
    with patch.object(rates,'estimator',estimator),patch.object(rates,'ceiling',lambda *a:ceiling(*a,divisor)):
        rows=rates.reconcile(d,dict(repeated=repeat,empty=[]))
    return rows


PIN={'reference':'797706f039decf1e37f2194eb1211927250a77c5ef78904f9de20d40604437cc',
     'half':'97eddf2ddee670a5d91c7057128251946cab4a705899a9082a98acbfdea5335b'}


def mutations(d,name,first):
    log=d['rateTrace']
    active=next(r for r in log['pre'] if r[1]==first)
    published=next(r for r in log['pub'] if r[1]==first)
    tests=((active,3),(active,5),(active,6),(active,7),(published,4),
           (log['writes'][1],3),(log['pub'][5],2))
    for row,i in tests:
        row[i]^=32
        try:
            audit(d,name)
        except AssertionError:
            continue
        else:
            raise AssertionError(('accepted rate fault',name,row,i))
        finally:
            row[i]^=32
    return len(tests)


def verify(name,timing,original,folder):
    raw=(folder/'f5880.json').read_bytes()
    assert raw==(original/'f5880.json').read_bytes()
    baseline=json.loads(raw)
    assert not check(baseline,5880,timing)['deep']
    assert all(r[-1]!='boost' for r in audit(baseline,name).values())
    digest=sha256()
    series={}
    for key,waits in WAITS.items():
        raw=(folder/(key+'.json')).read_bytes()
        digest.update(sha256(raw).digest())
        d=json.loads(raw)
        assert d['supply']==key
        extra=waits+(150,150)
        summary=check(d,5880,timing,extra)
        assert not summary['cuts'] and not summary['drains']
        assert summary['pending']==0 and summary['lead']==summary['goal']
        reverse={'reference':[4906,4913,4925,4934,4937],'half':[4914,4915,4926,4935]}
        assert summary['near']==(reverse[name] if key=='last' else [])
        assert len(summary['early'])==1 and summary['early'][0][1]==1
        rows=audit(d,name)
        first=summary['firstDeep']
        assert first==next(n for n,v in rows.items() if v[-1]=='boost')
        assert sum(r[-1]=='boost' for r in rows.values())==summary['deep']
        assert controls(d,5880,extra)==7 and mutations(d,name,first)==7
        series[key]=rows
        summary.update(mode=name,key=key,tailSpeed=round(4868*16000000/(152.38*summary['xTail']),4))
        print(json.dumps(summary),flush=True)
    assert digest.hexdigest()==PIN[name]
    return series


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit('Supply OBJDUMP original-build half-build original-runs half-runs original-supply half-supply booking.json')
    objdump,original,half,ref,candidate,left,right,booking=(Path(x).resolve() for x in sys.argv[1:])
    a=verify('reference',config(objdump,original,'reference',booking)[-1],ref,left)
    b=verify('half',config(objdump,half,'half',booking)[-1],candidate,right)
    for key in WAITS:
        n=next(n for n,v in a[key].items() if v!=b[key][n])
        one,two=a[key][n],b[key][n]
        assert one[-1]==two[-1]=='boost' and one[1:4]==two[1:4] and one[0]>two[0]
        print('First different ceiling',key,n,one,two)
    print('10 mixed prints, 2 repeated controls, 140 changes rejected, releaseProof=False')
