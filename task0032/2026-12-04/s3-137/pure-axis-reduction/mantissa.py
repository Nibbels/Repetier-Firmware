"""Find limiter extrema in the binary32 pure-axis arithmetic model."""
import argparse
import json
from pathlib import Path
import numpy as np

def extrema(unit,cap):
    f=np.float32
    unit=f(unit);cap=f(cap)
    low=up=None
    first=last=None
    span=1<<23
    # Each significand is represented by one exact 24-bit integer. Across
    # exponents the two products' powers of two cancel; all intermediates
    # are normal in this stock domain even for an INT32_MAX distance.
    for start in range(span,2*span,1<<18):
        steps=np.arange(start,start+(1<<18),dtype=f)
        distance=steps*unit
        to_ticks=f(16000000)/steps
        interval=(distance*to_ticks)/cap
        assert interval.dtype==f and np.all(np.isfinite(interval))
        mn=float(interval.min())
        mx=float(interval.max())
        if low is None or mn<low:
            low=mn
            first=start+int(interval.argmin())
        if up is None or mx>up:
            up=mx
            last=start+int(interval.argmax())
        # Independently recompute each rounded operation with a float64
        # intermediate and an explicit binary32 rounding boundary.
        wide=steps.astype(np.float64)
        d64=(wide*float(unit)).astype(f)
        t64=(16_000_000/wide).astype(f)
        p64=(d64.astype(np.float64)*t64.astype(np.float64)).astype(f)
        independent=(p64.astype(np.float64)/float(cap)).astype(f)
        assert np.array_equal(interval,independent)
    period=max(512,int(low))
    maximum=16000000//period
    # Recover a short actual integer witness if the maximum occurs for
    # smaller, physically meaningful moves as well.
    for start in range(1,2*span,1<<16):
        steps=np.arange(start,min(start+(1<<16),2*span),dtype=f)
        interval=((steps*unit)*(f(16000000)/steps))/cap
        rates=16000000//np.maximum(512,interval.astype(np.int32))
        hit=np.flatnonzero(rates==maximum)
        if hit.size:
            short=start+int(hit[0])
            break
    return dict(minimumFloatAxisInterval=low,maximumFloatAxisInterval=up,
                minIntervalWitness=first,maxIntervalWitness=last,minimumIntegerPeriod=period,
                modelMaximumIntegerPrimaryRate=maximum,shortestPositiveStepCountWitness=short)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('profile',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    j=json.loads(a.profile.read_text())
    cache={};boards={}
    for board,b in j['boards'].items():
        rows={}
        for axis,by_mode in {**b['axis'],**b['tools']}.items():
            for mode,r in by_mode.items():
                key=(r['firmwareMillimetresPerStep'],r['effectivePlannerAxisSettingMmS'])
                if key not in cache: cache[key]=extrema(*key)
                result=cache[key]
                name=axis+'-'+mode
                observations=b['pureAxisProfileSamples'][name]
                assert all(s['linkedVMax']<=result['modelMaximumIntegerPrimaryRate'] for s in observations)
                assert max(s['linkedVMax'] for s in observations)==result['modelMaximumIntegerPrimaryRate']
                assert any(s['primarySteps']==result['shortestPositiveStepCountWitness'] and
                           s['linkedVMax']==result['modelMaximumIntegerPrimaryRate'] for s in observations)
                rows[name]=result
        boards[board]=rows
    a.out.write_text(json.dumps(dict(sha=j['sha'],canonicalZipSha256=j['canonicalZipSha256'],
        binary32SignificandsPerDistinctCalibration=1<<23,distinctCalibrations=len(cache),
        NumPyVersion=np.__version__,model='binary32 round-to-nearest with separate operations',boards=boards),indent=2)+'\n')
if __name__=='__main__':main()
