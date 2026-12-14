#!/usr/bin/env python3
"""Replay the RF2000 no-Advance frame where a feature tick follows a bus STOP.

Input is the already verified mixed ratio matrix, including its capture
and the exact linked reader's check. Does not drive the firmware.
"""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
from g1_flow_reference import observed_result
from g1_ratio_matrix import SHA,DIGEST


def verify(work):
    summary=json.loads((work/'summary.json').read_bytes())
    assert summary['testedMerge']==SHA and summary['archiveSha256']==DIGEST
    meta,=[v for v in summary['cases'] if (v['board'],v['mode'],v['timing'])==('RF2000','off','ratios')]
    path=work/'RF2000-ratios-off.json'
    data=path.read_bytes()
    checks=json.loads(path.with_suffix('.check').read_bytes())
    assert hashlib.sha256(data).hexdigest()==meta['captureSha256']==checks['captureSha256']
    script=Path(__file__).with_name('g1_flow_reference.py')
    assert checks['consumerSources'][script.name]==hashlib.sha256(script.read_bytes()).hexdigest()
    doc=json.loads(data)
    assert doc['testedMerge']==SHA and doc['archiveSha256']==DIGEST
    row,=doc['rows']
    assert row['board']=='RF2000' and row['case']=='xe-eight-128-ratios-off'
    twi=row['actualPeripherals']['actualTwi']
    frames=[v for v in twi['transactions'] if v['received']]
    results=frames[1::2]
    prev,current=results[4:6]
    assert [v['value'] for v in prev['received']]==[11,184,28]
    assert [v['value'] for v in current['received']]==[0,0,28]
    def event():
        publication=observed_result(row,current)
        assert current['stopComplete']==13617071 and publication==13629781
        poll=next(v for v in twi['registerReads'] if v['register']=='0xbc'
                  and v['cycle']>current['stopWrite'])
        assert poll['cycle']==13628758 and poll['value']==4
        stores=row['xeBranches']['schedule']
        counter,=[s for s in stores if s[1]==12 and s[2]==4
                  and current['stopComplete']<s[0]<publication]
        assert counter[0]==13618174
        assert observed_result(row,prev)<current['stopComplete']<counter[0]<poll['cycle']<publication
        filtered,=[s for s in stores if s[1]==10 and counter[0]<s[0]<publication]
        assert filtered[6]==2775
        return poll,filtered
    poll,filtered=event()
    rejected=0
    for obj,key,bad in ((poll,'value',20),(current,'stopComplete',13617072),(filtered,6,2025)):
        old=obj[key]
        try:
            obj[key]=bad
            event()
        except AssertionError:
            rejected+=1
        finally:
            obj[key]=old
    assert rejected==3
    event()
    return dict(stop=current['stopComplete'],sample=13618174,twcr=poll['cycle'],
                serviceEnd=13629781,observed=filtered[6],rejected=rejected)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    print(json.dumps(verify(ap.parse_args().work)))
