"""Reconstruct the first thermal stop on local 3b and 4b. Not a reset model."""
from bisect import bisect_left
import json
from pathlib import Path
import sys
from solo_ramp import packets


def deadline(epoch,store):
    # Both counters start at zero on a shared prescaler grid. Normal mode
    # flags are raised on the tick *after* equality, including wrap.
    t,value=store
    ticks=t//256-epoch//256
    left=(value-ticks)%65536
    assert 4<left<=12500
    return (t//256+left+1)*256


def stop(d,case):
    assert d['case']==case and d['failed']=='THERMAL EMERGENCY'
    assert len(d['commands'])==10 and [n for n,_ in d['acks']]==[15,16,17]
    assert d['outputs'].endswith('RequestStop:\r\nError: THERMAL EMERGENCY\r\n')
    assert all(33<=read-due<1280 for due,read,v in d['reads'])
    assert [[t,v] for t,r,v in d['reads']]==d['received']
    assert len(d['reads'])==68+sum(len(b) for b in packets(case))
    assert bytes(v for t,r,v in d['reads'][68:])==b''.join(packets(case))
    # First Record consists of 33 Evidence bytes, cause, channel.
    assert bytes.fromhex(d['ledger'])[33:35]==bytes([8,2]) and d['lease']==1
    marks=d['marks']
    def mark(a):
        return next((t,pc,v,owner) for t,pc,address,v,owner in marks if a==address)
    latched,pc,v,k=mark(0x809)
    assert (pc,v,k)==(0xdb54,1,22)
    record,pc,v,k=mark(0x8bf)
    assert (pc,v,k)==(0x1f086,8,0) and mark(0x8c0)==(record+2,0x1f08a,2,0)
    assert latched<record<d['at']
    before=[v for t,v in d['mask'] if t<latched]
    after=[(t,v) for t,v in d['mask'] if t>=latched]
    assert before[-1]==2 and after[0]==(latched+14,0) and not any(v for t,v in after)
    assert d['x4'][-1][0]<latched and not d['x4'][-1][1]
    assert d['extruder'][-1][0]<latched and not d['extruder'][-1][2]
    # The last live heater deadline is still in the future. Compare
    # independently with the last foreground renewal of OCR5A.
    t3=deadline(d['timer3'],d['grants'][-1])
    t5=deadline(d['timer5'],d['renewals'][-1])
    assert d['renewals'][-1][0]<d['grants'][-1][0]<t5<latched<t3-5*256
    assert d['progressFlags']&2 and d['progressEvents']==[t5-d['timer5']]
    assert not d['timerFlags']&2 and all(d['timer3']+t<d['grants'][-1][0] for t in d['timerEvents'])
    rows=d['rows']
    active,=[r for r in rows['22'] if r[1]<latched<r[3]]
    assert active[2]<latched and any(s<active[1]<active[-1]<e for due,s,e in rows['17'])
    assert not d['adcLost'] and len(d['published'])==len(rows['22'])//32
    for i,(count,t,chan,stamp) in enumerate(d['published']):
        assert count==32*(i+1) and chan==i%3 and rows['22'][count-1][1]<t<rows['22'][count-1][-1]
    max_period=max(b[1]-a[1] for a,b in zip(d['published'],d['published'][3:]))
    assert max_period<400000
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and s and r]
    assert d['xyz']==[1432+len(x),0,255] and 0<len(x)<3048 and x[-1]<d['at']
    at=bisect_left(x,latched)
    after_record=len(x)-bisect_left(x,record)
    return dict(flag5=t5,deadline3=t3,latched=latched,record=record,notice=d['at'],
                xAtLatch=at,afterLatch=len(x)-at,afterRecord=after_record,
                lastXAfterLatch=x[-1]-latched,lastEfall=d['extruder'][-1][0],
                maxADCperiod=max_period,loopGapAtLatch=next(r-l for l,r in zip(d['loops'],d['loops'][1:]) if l<latched<r))


def audit(three,four):
    for image,folder,name in [('3b',three,'wet'),('4b',four,'split'),('4b',four,'wet')]:
        d=json.loads((folder/(name+'.json')).read_bytes())
        if image=='3b':
            pair=d['tie']
            assert (pair['at'],pair['old'],pair['counter'],pair['ocr'])==(123430833,158,159,161)
            assert [pair[k]-pair['at'] for k in ('change','clear','next')]==[22,24,192]
            assert [h[0]['cycle'] for h in pair['histories']]==[pair['at'],pair['clear']]
        result=stop(d,name)
        assert result['latched']==124116552 and result['afterRecord']==1
        assert result['afterLatch']==(231 if image=='3b' else 245 if name=='split' else 261)
        print(image,name,json.dumps(result))
        edits=[(d['marks'][next(i for i,m in enumerate(d['marks']) if m[2]==0x809)],4),
               (d['progressEvents'],0),(d['mask'][-1],1),(d['extruder'][-1],2),
               (d,'adcLost'),(d['reads'][-1],2)]
        for row,i in edits:
            original=row[i]
            row[i]=original^1
            try:
                stop(d,name)
            except AssertionError:
                pass
            else:
                raise AssertionError('accepted modified stop')
            finally:
                row[i]=original
    print('18 negative checks, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply 3b-wet-tie-run 4b-stop-run')
    audit(*map(Path,sys.argv[1:]))
