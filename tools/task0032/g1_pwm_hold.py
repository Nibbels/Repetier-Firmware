#!/usr/bin/env python3
"""RF2000 partial duty replay at the same 20 phases as the full duty test.

First use g1_rx_heat.py on the fixed B159 meter for each build. Provide
that disposable meter, its build archive and a results directory. To
generate new captures also pass --record with the extracted build path.
Reuse neither an interpreter nor a meter between the two firmware images.
The temperature is a fixture at 200 C, not a simulator of the hotend.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import zlib

from g1_pwm_compare import ORIGINAL, HALF, critical_read, candidate_pin
from g1_rx_grant_series import PHASES
from g1_rx_ring import orders


def analyze(task):
    path, pin, meter, feed, t = task
    if sys.path[0]!=str(meter):
        sys.path.insert(0,str(meter))
    import g1_combined_check as cc
    fast = pin['archive']==ORIGINAL
    step, batch, phase, first = (4096,32,204,410) if fast else (8192,16,102,205)
    job = ('RF2000','sweep','on',feed,940,t)
    data = path.read_bytes()
    doc = json.loads(zlib.decompress(data))
    assert doc['testedMerge']==pin['testedMerge'] and doc['archiveSha256']==pin['archive']
    results = cc.verify(path,job,pin['elf']['RF2000'],all_orders=True)
    records = []
    for row,receipt,tie in zip(doc['rows'],results,orders(doc['rows']),strict=True):
        assert receipt['captureSha256']==sha256(data).hexdigest()
        assert receipt['status']=='completed' and receipt['rejected']==7
        move = receipt['motion']
        assert move['x']==3072 and move['e']['net']==384 and not move['stops']
        per = row['actualPeripherals']
        assert per['initialState']['initialHeaterPwmPhase']==phase
        assert per['initialState']['timer0Ocr']==[0,159]
        pwm = per['actualPwmServices']
        assert [s['due'] for s in pwm]==list(range(10240,row['elapsedCycles']+1,step))
        assert all(0 < s['rearm']-s['due'] < 4032 for s in pwm)
        adc = per['adc']
        assert len(pwm)==len(adc['resultReads'])==per['adcSamplesConsumed']
        assert len(pwm)//batch==per['adcBatchesPublished'] and not adc['lostResultsWhileLocked']
        for i,(r,c) in enumerate(zip(adc['resultReads'],adc['completions'][:len(pwm)],strict=True)):
            channel = [13,14,15,12][i//batch%4]
            assert c['channel']==r['channel']==channel
            assert c['value']==r['value']==(90 if channel==13 else 512)
            assert c['cycle'] < r['lowCycle'] < r['highCycle'] < pwm[i]['end']
        h = per['actualPoweredLease']
        assert h['finalDuty']==64 and h['minimumObservedLeaseLeftTicks']>4
        edges = h['actualOutputEdges']
        assert pwm[first]['due']==1689600
        expected = [s for i,s in enumerate(pwm) if i>=first and (i-first)%128 in (0,32)]
        for i,(s,e) in enumerate(zip(expected,edges,strict=True)):
            assert s['start']<e['cycle']<s['end'] and e['high']==(i%2==0)
        high = [e['cycle'] for e in edges[::2]]
        low = [e['cycle'] for e in edges[1::2]]
        assert len(high)==len(low)==(26 if fast else 13)
        closest = critical_read(row,batch)
        assert closest['gap']==receipt['service']['slack']
        records.append(dict(feed=feed,offset=t,order=tie,critical=closest,
                            reverse=move['e']['negative'],backlog=receipt['transport']['udrToCommitBacklog'],
                            wire=receipt['transport']['inputSha256'],capture=receipt['captureSha256'],
                            edges=len(edges),highCycles=[b-a for a,b in zip(high,low)],
                            periods=[b-a for a,b in zip(high,high[1:])]))
    return records


def record(task):
    path, source, archive, evidence, feed, t = task
    assert not path.exists()
    subprocess.run([sys.executable,'-B',source/'g1_combined_sweep.py',
                    '--archive',archive,'--evidence',evidence,'--advance','on',
                    '--feed',str(feed),'--offset',str(t),'--out',path],
                   check=True,stdout=sys.stderr)


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ('meter','archive','folder'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--record',type=Path)
    parser.add_argument('--workers',type=int,default=2)
    a = parser.parse_args()
    pin = candidate_pin(a.archive)
    name = {ORIGINAL:'phasebase',HALF:'space512'}[pin['archive']]
    meter = (a.meter/'tools/task0032').resolve()
    jobs = [(a.folder/f'{name}-{f}-{t}.z',pin,meter,f,t) for t in PHASES for f in (60,75)]
    with ProcessPoolExecutor(a.workers) as pool:
        if a.record:
            a.folder.mkdir(exist_ok=True,parents=True)
            assert all(not path.exists() for path,*_ in jobs)
            list(pool.map(record,[(p,meter,a.archive,a.record,f,t) for p,_,_,f,t in jobs]))
        rows = [r for result in pool.map(analyze,jobs) for r in result]
    print(json.dumps(dict(releaseProof=False,pin=pin,rows=rows)))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main()
