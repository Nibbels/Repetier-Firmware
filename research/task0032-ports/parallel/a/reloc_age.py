"""Bound the age of every charged batch on the six Solo histories.

reloc_age.py CHECKOUT CAPTURES. Compare originals with reloc_bound first.
No assumptions on the exact moment of an unobserved ADC reservation.
"""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import sys
import reloc_six as six

FRAME=4096
MAX_AGE=6250
GUARD=4
PERIOD=12500


def source(tree):
    files={p.name:p.read_bytes() for p in sorted((tree/'Repetier').iterdir())
           if p.suffix in ('.h','.cpp','.ino')}
    pin=sha256(b''.join(k.encode()+b'\0'+sha256(v).digest() for k,v in files.items()))
    assert len(files)==200 and pin.hexdigest()=='c509ca2368de33ab718eb4287502d3a26fee0c6e1e94c6175b43eebb978c703b'
    def ordered(path,*tokens):
        text=files[path].decode()
        for token in tokens:
            text=text.split(token,1)[1]
    ordered('TemperatureControl.cpp','void Extruder::manageTemperatures()',
            'for (uint8_t controller = 0;', 'HAL::HeaterSample sample;',
            'act->sampleForControl(&sample, observation);','HAL::setHeaterDuty(act->pwmIndex, output, &sample);')
    ordered('HAL.cpp','heaterSampleMaxAge=6250;', 'heaterSampleStamp[index]=heaterBatchStart;',
            'heaterBatchStart=now;', 'publishHeaterSample(index, raw);',
            'temperatureAdcPublishedAt[index] = HAL::timeInMilliseconds();',
            'bool HAL::HeaterSample::read(', 'stamp_ = heaterSampleStamp[index];',
            'heaterLeaseDuration = 12500;', 'heaterLeaseGuard = 4;',
            'if(!sample || !sample->consume(channel)) return;', 'const uint16_t now=TCNT3;',
            'writeLeaseDeadline(channel,uint16_t(now+heaterLeaseDuration));','TIMSK3 |= compareBit;')
    ordered('TemperatureReading.h','controlMaxAgeMs = 100;', 'now - publishedAt) <= controlMaxAgeMs;')


def conditions():
    # A 32-sample batch rotates across three ADC channels. Start no
    # earlier than the previous publishing ISR, take the snapshot before
    # the next publication for this channel. Charge the full last COMPB.
    late=4031+1567
    batch=(32+96)*FRAME+late
    published=96*FRAME+late
    extra=MAX_AGE*256-batch
    assert (batch,published,extra)==(529886,398814,1070114)
    assert max((phase+batch+extra)//256 for phase in range(256))==MAX_AGE
    assert (255+batch+extra+1)//256==MAX_AGE+1
    # One earlier unaccounted OVF, then all periods in this interval.
    ticks=1+(published+extra+16383)//16384
    age=max((f+ticks*128)//125 for f in range(125))
    assert ticks==91 and age==94
    return extra


def batches(d):
    # ADC and overflow are non-nesting; publication witnesses have their
    # own ready, scaled-value and current-millisecond assertions at capture.
    b=d['rows']['22']
    ovf=d['rows']['23']
    for i,(flag,select,end) in enumerate(ovf):
        assert flag==ovf[0][0]+16384*i and flag<=select<end<flag+16384
    times=[row[-1] for row in ovf]
    for i,(flag,select,write,end) in enumerate(b):
        assert flag==b[0][0]+FRAME*i and flag<=select<write<flag+4032 and write<end
    p=d['published']
    assert len(p)==len(b)//32 and d['adcLost']==0
    by=[[],[],[]]
    for i,(count,t,ch,stamp) in enumerate(p):
        assert count==32*(i+1) and ch==i%3
        assert b[count-1][1]<t<b[count-1][-1]
        assert stamp==bisect_right(times,t)*128//125
        if i:
            # TCNT3 was read by the previous publishing COMPB before this
            # batch's first conversion. Its selection is an earlier bound.
            by[ch].append((t,b[count-33][1],stamp))
    return times,by


def deadline(epoch,g):
    t,word=g
    ticks=t//256-epoch//256
    left=(word-ticks)%65536
    assert PERIOD-2<=left<=PERIOD
    return (t//256+left-GUARD)*256


def audit(d,times,by):
    n=len(d['grants'])
    assert n==len(d['bedGrants']) and len(d['temperatures'])==2*n
    assert len(d['controllers']) in (n,n+1)
    assert len(d['offers'])==2*len(d['controllers'])+2
    grants=d['grants'],d['bedGrants']
    mask=[(t,w) for t,w in d['leaseMask'] if t>d['controllers'][0][0]]
    assert len(mask)==len(d['offers'])
    slots=[[r[0] for r in rows] for rows in by]
    out=[]
    for i in range(n):
        begin=d['controllers'][i][0]
        for ch in (0,1):
            j=2*i+ch
            offer,_,index,duty=d['offers'][j]
            cli,_,bits,_,_=d['temperatures'][j]
            grant=grants[ch][i]
            end,active=mask[j]
            assert begin<offer<cli<grant[0]<end<d['offers'][j+1][0]
            assert end-begin<=1070114
            assert ch==index and duty>0 and bits==(6 if i else 2*ch)
            assert active==(2 if j==0 else 6)
            if i:
                assert mask[2*i-1][0]<begin
            first=bisect_right(slots[ch],begin)-1
            last=bisect_right(slots[ch],offer)-1
            assert 0<=first<=last<=first+1
            pub,start,stamp=by[ch][first]
            assert start<pub<=begin
            if i:
                assert pub>grants[ch][i-1][0]
            # Upper bounds through TIMSK3, later than both age checks.
            age3=end//256-start//256
            age0=bisect_right(times,end)*128//125-stamp
            assert 0<=age3<=MAX_AGE and 0<=age0<=100
            stop=mask[j+2][0]
            clear=deadline(d['timer3'],grant)-stop
            assert clear>0
            out.append((end-begin,end-start,age3,age0,clear,last-first))
    assert all(v==0 for *_,v in d['offers'][2*n:])
    assert mask[2*n][1]==4 and mask[2*n+1][1]==0
    return {'pairs':n,'controllerToMask':max(x[0] for x in out),'batchToMask':max(x[1] for x in out),
            'age3Ticks':max(x[2] for x in out),'ageMs':max(x[3] for x in out),
            'beforeGuard':min(x[4] for x in out),'alternate':sum(x[5] for x in out)}


def controls(d,times,by):
    def bad(row,i,new,full=False):
        old=row[i]
        row[i]=new
        try:
            audit(d,*(batches(d) if full else (times,by)))
        except AssertionError:
            return
        finally:
            row[i]=old
        raise AssertionError('mutation accepted')
    bad(d['published'][4],3,d['published'][4][3]-1,True)
    bad(d['published'][9],2,2,True)
    bad(d['rows']['22'][32],2,d['rows']['22'][32][0]+4032,True)
    bad(d['rows']['23'][17],2,d['rows']['23'][17][0]+16384,True)
    bad(d['offers'][0],2,1)
    bad(d['grants'][0],1,d['grants'][0][1]-100)
    bad(d['leaseMask'][-1],1,2)
    j=bisect_right([r[0] for r in by[0]],d['controllers'][0][0])-1
    t,start,stamp=by[0][j]
    bad(by[0],j,(t,start-1600000,stamp))
    bad(by[0],j,(t,start,stamp-100))


def run(tree,root):
    source(tree)
    extra=conditions()
    total=alternates=0
    paths=six.files(root)
    six.digest(paths)
    for name in six.PROFILES:
        d=json.loads(paths[name].read_bytes())
        times,by=batches(d)
        stats=audit(d,times,by)
        total+=stats['pairs']
        alternates+=stats['alternate']
        if name=='steady':
            controls(d,times,by)
        print(name,json.dumps(stats,sort_keys=True),flush=True)
    assert (total,alternates)==(402,35)
    print('observed pairs',total,'alternative publications',alternates,
          'conditional allowance',extra,'controls 9 releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
