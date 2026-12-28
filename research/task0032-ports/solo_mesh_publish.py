"""Compare both status orders to X44 #2997 through the real result store.
Usage: python3 -B solo_mesh_publish.py 2997.zip OUT_FROM_SOLO_MESH_STATUS
"""
import json
from hashlib import file_digest
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

from solo_mesh_status import DIGEST, ORDERS, STARTS


def baseline(ci):
    with ci.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==DIGEST
    # Read just the X44 live rows from the pinned 755 MB pretty-printed JSON.
    with ZipFile(ci) as z, z.open('task0032/linked-advance-debt.json') as f:
        assert next(line for line in f if line.startswith(b'    "RF2000-X44":'))==b'    "RF2000-X44": {\n'
        for line in f:
            if line==b'      "meshLiveServiceCases": [\n':
                break
            assert not line.startswith(b'    }')
        block=bytearray(b'[')
        for line in f:
            if line==b'      ],\n':
                break
            block.extend(line)
        assert next(f)==b'      "meshOvercreditCases": [\n'
        rows=json.loads(block+b']')
    assert [r['actualMeshLiveService']['hostCredit']['limit'] for r in rows]==[63]*4+[127]*2
    return rows[:4]


def timeline(row,base,index):
    # This includes the real TX completion times, EEPROM page contents,
    # readback, RAM stores, ring usage, motion and host credit ledger.
    for field in ('actualRx','actualTx','actualMeshLiveService'):
        assert row[field]==base[field],field
    s=row['actualMeshLiveService']
    count=24 if index==1 else 20
    rx,tx=row['actualRx'],row['actualTx']
    assert len(rx['byteReads'])==count*10 and not rx['lostByteIds']
    assert rx['dorEvents']==rx['firmwareLossFlags']==0
    assert rx['maximumFrameCompleteToUdrCycles']==(815,815,655,531)[index]
    assert len(tx['motionDuringWire']['rxReadCompletionsInFrames'])==(24,24,8,1)[index]
    assert 'emptyCompletionStore' not in tx
    assert bytes(tx['wireBytes'])==b''.join(f'ok {n}\r\n'.encode() for n in range(1,count+1))
    host=s['hostCredit']['closedLoop']
    assert host['limit']==63 and host['peakReservedBytes']==60
    assert len(host['acknowledgements'])==count
    assert all(a['receivedAt']==a['wireComplete']+640 for a in host['acknowledgements'])
    assert len(s['storageIngress']['readIds'])==(26 if index<2 else 60)
    p=s['program']
    assert p['address']==0x4000 and p['committedCycle']==p['stopCycle']+80000
    assert p['committedCycle']<s['readback']['startWrite']
    assert [x['value'] for x in s['readback']['received']]==p['data'] and len(p['data'])==18
    assert sorted(x['offset'] for x in s['ramStores'])==list(range(14))
    assert all(x['cycle']>s['readback']['stopComplete'] for x in s['ramStores'])
    first=row['actualDms']['frames'][0]['id']
    overlaps=row['actualCommands']['twiOverlap']['transactions']
    active,=[a for a in overlaps if a['txFrameIds'] and a['udreStarts']]
    assert active['transactionId']==first
    assert not any(a['receivedByteIntersections'] for a in overlaps)
    # A whole transaction may include a pause between two received bytes.
    for t in row['actualPeripherals']['actualTwi']['transactions']:
        if t['addressByte']==0x93:
            assert all(b['byteComplete']<=f['start'] or f['complete']<=b['byteStart']
                       for b in t['received'] for f in tx['completedFrames'])
    if index==1:
        first=row['actualDms']['transactionMotionAndRxOverlap'][0]
        assert any(b['index']>=200 for b in first['foregroundRxReads'])


def publication(row,base,slot,order):
    poll,index=divmod(slot,4)
    start=STARTS[slot]
    ready=start+146
    d=row['actualDms']
    twi=row['actualPeripherals']['actualTwi']
    assert not twi['controlReadTies'] and twi['controlReadOrder']=='early'
    assert twi['sensor']['completions']==[dict(id=1,acceptedCycle=0,readyCycle=ready,raw=-1234,prehistory=True)]
    tx,=[t for t in twi['transactions'] for b in t['received'] if 'statusBitOrder' in b]
    frame=d['frames'][poll]
    before=base['actualDms']['frames'][poll]
    assert tx['id']==frame['id']==before['id'] and tx['startWrite']==before['startWrite']
    ref=base['actualPeripherals']['actualTwi']['transactions'][before['id']-1]
    assert ref['received'][2]['byteStart']==start and tx['addressByte']==0x93
    high,low,status=tx['received']
    assert [(b['value'],b['resultId']) for b in (high,low)]==[(127,0),(255,0)]
    assert status['index']==2 and status['statusBitOrder']==order
    assert (status['byteStart'],status['conversionReadyCycle'],status['byteComplete'])==(start,ready,start+1440)
    busy=order=='busy'
    value=156 if busy else 28
    assert (status['value'],status['resultId'],status['busyConversionId'])==((156,0,1) if busy else (28,1,None))
    assert frame['completion']['transfer']['bytes']==[127,255,value]
    state=frame['gaugeReturn']['state']
    assert state['historySize']==state['sequence']==0 and state['phase']==(4 if busy else 5)
    assert [f['phase'] for f in d['frames']]==[4]*(poll+1+int(busy))+[5,3]
    idle,result,trigger=d['frames'][-3:]
    assert idle['completion']['transfer']['bytes'][2]==28
    assert result['completion']['transfer']['bytes']==[251,46,28]
    hardware=twi['transactions'][result['id']-1]
    assert hardware['id']==result['id'] and hardware['addressByte']==0x93
    assert [(b['value'],b['resultId']) for b in hardware['received']]==[(251,1),(46,1),(28,1)]
    pub,=d['publications']
    assert pub['frameId']==result['id']!=frame['id'] and pub['interruptEnabled'] is False
    sample=pub['sample']
    assert sample['sequence']==1 and sample['rawDigits']==-1234 and sample['readAtMs']<200
    assert ready<idle['completion']['cycle']<result['startWrite']<hardware['stopComplete']
    assert hardware['stopComplete']<result['completion']['cycle']<pub['cycle']<trigger['startWrite']
    assert not d['faultStores'] and not d['timeoutResets']
    # The original first status was busy and the second ready.
    if (poll==0 and busy) or (poll==1 and not busy):
        assert d['publications']==base['actualDms']['publications']
    timeline(row,base,index)
    return pub['cycle']


def controls(row,base):
    d=row['actualDms']
    twi=row['actualPeripherals']['actualTwi']
    status=twi['transactions'][d['frames'][0]['id']-1]['received']
    pub,=d['publications']
    for obj,key,bad in [(pub,'frameId',d['frames'][0]['id']),(pub['sample'],'rawDigits',32767),
                        (pub,'cycle',d['frames'][-2]['completion']['cycle']),
                        (status[0],'resultId',1),(status[2],'statusBitOrder','ready'),
                        (d['frames'][0]['gaugeReturn']['state'],'sequence',1),
                        (row['actualTx']['completedFrames'][-1],'complete',0),
                        (row['actualMeshLiveService']['ramStores'][4],'cycle',0)]:
        with patch.dict(obj,{key:bad}):
            try:
                publication(row,base,0,'busy')
            except AssertionError:
                continue
            raise AssertionError(('missed control',key))
    publication(row,base,0,'busy')


def run(ci,dest):
    refs=baseline(ci)
    def wire(row):
        return [(b['start'],b['complete'],b['value']) for b in row['actualRx']['byteReads']]
    assert wire(refs[0])==wire(refs[1])[:200]
    for slot in range(len(STARTS)):
        times=[]
        for order in ORDERS:
            row,=json.loads((dest/f'{slot}-{order}.json').read_bytes())
            times.append(publication(row,refs[slot%4],slot,order))
            if not slot and order=='busy':
                controls(row,refs[0])
        assert times[0]>times[1]
        print('ADS_PAIR',slot,STARTS[slot],*times,times[0]-times[1])
    print('16 X44 live storage runs, eight controls, releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]),Path(sys.argv[2]))
