"""Verify existing 1,740 ms captures across one free-running Timer5 wrap.

Pass the generated directory from g1_rx_double_credit.py, bound meter,
archive, capture and start offset. Keep all provenance and raw bytes
unchanged. Require both the old failure at wrap and rejection of a
second, unobserved wrap. Never grant an extra epoch of heater time.
"""
from hashlib import sha256
from pathlib import Path
import json
import sys
import traceback
import zlib


def verify(dest,meter,archive,capture,offset):
    sys.path[:0]=[str(dest.resolve()),str((meter/'tools/task0032').resolve())]
    import g1_combined_check as checks
    import g1_rx_credit_check as audit
    assert sha256(Path(audit.__file__).read_bytes()).hexdigest()=='7cd64af321b6e621aafcd59d2617218d6999d85ddd2859689a5b96eaf49e33d1'
    src=Path(checks.__file__).read_text()
    old=src[src.index('def heating('):src.index('def motion(')]
    assert sha256(old.encode()).hexdigest()=='424b9e8ff4566c5c55cdd50bfd501a33061471eadec81ad0652acbe34384b0d3'
    # Counter registers are 16 bit, CPU cycle stamps and limit are absolute.
    # Check a fresh absolute guard for every new write, also across wrap.
    new=old.replace("feed['counter']==feed['cycle']//256", "feed['counter']==(feed['cycle']//256)&65535")
    new=new.replace("limit=feed['counter']+left", "limit=feed['cycle']//256+left")
    scope=dict(vars(checks))
    exec(compile(new,'wrap-preserving-heating','exec'),scope)
    heating=scope['heating']
    raw=capture.read_bytes()
    doc=json.loads(zlib.decompress(raw))
    assert doc['work']['count']==256 and doc['work']['finishMs']==1740
    for r in doc['rows']:
        test=lambda:heating(r,17)
        result=test()
        try:checks.heating(r,17)
        except AssertionError as exc:
            frame=traceback.extract_tb(exc.__traceback__)[-1]
            assert frame.name=='heating' and frame.line=="assert 4<left<=12500 and feed['counter']==feed['cycle']//256"
        else:raise AssertionError('expected the historical unwrapped assertion')
        p=r['actualPeripherals']
        wd=p['watchdogResetInstructions']
        index,=[i for i in range(1,len(wd)) if wd[i]['counter']<wd[i-1]['counter']]
        wrap=256*65536
        assert wd[index-1]['cycle']<wrap<=wd[index]['cycle']<r['elapsedCycles']<2*wrap
        assert all(v['counter']==(v['cycle']//256)%65536 for v in wd)
        # Independent absolute formula, starting at tick 12,500. Rebuild
        # each compare from the post-WDR counter and the remaining ticks.
        expiry=12500
        margins=[]
        for rec,write in zip(wd,p['timer5DeadlineWrites']):
            margins.append(256*(expiry-4)-write['cycle'])
            tick=rec['cycle']//256
            expiry=tick-tick%65536+write['value']
            if expiry<tick:expiry+=65536
            assert 4<expiry-tick<=12500
        assert min(margins)==result['watchdogGuardCycles']>0
        assert (expiry-4)*256>r['elapsedCycles']
        for i in (index-1,index,index+1):
            v=wd[i]
            for key,bad in (('counter',v['counter']+1),('flags',v['flags']|2),('cycle',v['cycle']+wrap)):
                assert checks.reject(test,v,key,bad)==1
        assert checks.reject(test,r,'elapsedCycles',(expiry-4)*256)==1
        assert test()==result
        print('wrap after',index,'feeds, counter',wd[index-1]['counter'],wd[index]['counter'],
              'cycles',wd[index]['cycle'],'minimum guard',min(margins),'rejected 10',file=sys.stderr)
    del doc
    checks.heating=heating
    sys.argv=[str(audit.__file__),'--meter',str(meter),'--archive',str(archive),'--capture',str(capture),
              '--sha256',sha256(raw).hexdigest(),'--board','RF2000','--count','256','--advance','on',
              '--feed','75','--finish','1740','--guard','160','--offset',str(offset)]
    audit.main()


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    verify(*map(Path,sys.argv[1:5]),int(sys.argv[5]))
