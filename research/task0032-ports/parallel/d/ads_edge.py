"""Smallest fixture-level reproduction of GitHub job 164615294004."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

PIN = '7637c78cdefd239a45b12d1f02c500aa1b9746b750b35b6e52354d63ab360c26'
TIMING = (2079881,2080000,2081321)


def check(source):
    path = Path(source)/'tools/task0032/twi_peripheral.py'
    if not __debug__ or sha256(path.read_bytes()).hexdigest()!=PIN:
        raise ValueError('enable assertions and use 137bd167')
    twi = runpy.run_path(str(path))
    start,edge,end = TIMING
    bit = twi['SCL_CYCLES']
    assert 0<edge-start==119<bit==160 and end-start==9*bit
    sensor = twi['SingleShotAds']
    try:
        sensor().byte(2,start,end)
    except twi['AdsStatusOverlap'] as err:
        assert err.args==('ADS completion overlaps received byte',TIMING)
    else:
        raise AssertionError('strict replay silently chose a bit order')
    result = {}
    for order,value,index in (('busy',0x9c,0),('ready',0x1c,1)):
        ads = sensor(status_bit=(TIMING,order))
        row = ads.byte(2,start,end)
        assert row['value']==value and row['resultId']==index
        assert row['statusBitOrder']==order and row['conversionReadyCycle']==edge
        ads.advance(end)
        assert ads.result_id==1 and ads.raw==-1234 and ads.pending is None
        result[order] = value
    # Ready after the first bit. No alternative status-bit order is allowed.
    row = sensor(ready_cycle=start+bit+1).byte(2,start,end)
    assert row['value']==0x9c and row['busyBitCompleteBy']==start+bit
    row = sensor(ready_cycle=start-1).byte(2,start,end)
    assert row['value']==0x1c and 'statusBitOrder' not in row
    return dict(cycles=TIMING,firstBitThrough=start+bit,values=result,
                runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
