"""Replay paired numbered V1/V2 XEF series with the heated AVR observer.

Use only the pinned diagnostic harness. Specialize its input, expected
binary32 rounding and frame-size assertions in a temporary directory.
Real firmware, costs, device models, trace duration and credit are unchanged.
"""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import runpy
import json
import g1_stream_linked as stream
from g1_manifest import decode_binary_v2_g1

ROOT=Path(__file__).parent
POINT = 'v2-20k'
REFERENCE={
    POINT: (22,100/11,6000,'3d37d1e4482519ce9b058a28124f169a01691a79b3643d600c8ea4b749dcb2d3'),
    'v1-100':(19,5,6000,'88f309aae86b675f5e515700a775c501ad679052cb2c8ebeb010c62d8a8632ab'),
    'v2-100':(22,5,6000,'caab37c7418bade8ec0832794347cc7d50cc7a762680058ade815ee2791d9d39'),
    'v2-75': (22,16,4500,'8a0278459ee2ce160d584e03fd29d11550edaf7d732679d977ddfa66d2b4679c'),
}


def specialize(directory,mode):
    size,den,feed,wire=REFERENCE[mode]
    bridge='task0032-v1-bridge.py'
    series='task0032-v1-series.py'
    src=(ROOT/bridge).read_bytes()
    base=(ROOT/series).read_bytes()
    old=sha256(src).hexdigest()
    assert old=='0ff0627e1ba547f84800003109d419c321aac9bd9691c5c4f83cb310ff36a7cc'
    assert sha256(base).hexdigest()=='f859b21686ab000fc6f6067cdb07c397044be69eedf968a5ea376521e5b1847a'
    changes=[]
    if den==5 or mode==POINT:
        changes.extend([
            ('WIRE_FEED=4500 if SHORT else 3600','WIRE_FEED=4500 if SHORT else 6000'),
            ('DEN=16 if SHORT else 4','DEN=16 if SHORT else 100/11' if mode==POINT else 'DEN=16 if SHORT else 5'),
            ('9d072a33053b7c2fe8f17deab1badb2fe18c2944cf847e1f47ecc596a6f81fd2',wire),
            ('fx,fe=(OFFSET+i)/DEN,(OFFSET+i)/(DEN*16)','fx,fe=f32((OFFSET+i)/DEN),f32((OFFSET+i)/(DEN*16))'),
            ('request=f32((fe-current_e)*e)','request=f32(f32(fe-current_e)*e)'),
            ('9752-38','4291-17' if mode==POINT else '7802-30')])
    else:
        changes.append(('5099457754f6dcf076016d4302b2875794c3ed37436b1a0df6ba0bcb56ecbff7',wire))
    if size==22:
        changes.extend([
            ('MASK=0x1cd','MASK=0x11cd'),
            ("'<HHBfff',MASK,14+i","'<HHHHfff',MASK,0,14+i"),
            ("row.update(mode='binary-v1'","row.update(mode='binary-v2'"),
            ("c['mode']=='binary-v1'","c['mode']=='binary-v2'"),
            ("19*COUNT","22*COUNT"),("==114","==110"),('19*800','22*800'),
            ("nominalWireBps=19*","nominalWireBps=22*"),("print('V1'","print('V2'")])
    body=src.decode()
    for before,after in changes:
        assert body.count(before)==1, before
        body=body.replace(before,after)
    (directory/bridge).write_bytes(body.encode())
    assert base.count(old.encode())==1
    (directory/series).write_bytes(base.replace(old.encode(),sha256(body.encode()).hexdigest().encode()))
    return directory/series


def report(row,mode):
    size,den,feed,wire=REFERENCE[mode]
    assert row['inputFrameSha256']==wire
    raw=bytes.fromhex(row['actualCommands']['inputHex'])
    assert len(raw)==256*size and sha256(raw).hexdigest()==wire
    if size==22:
        for i in range(1,257):
            buf=raw[(i-1)*size:i*size]
            line,f=decode_binary_v2_g1(buf)
            assert line==14+i and f==dict(x=stream.f32(i/den),e=stream.f32(i/(16*den)),f=feed)
            try:
                decode_binary_v2_g1(buf[:-1]+bytes([buf[-1]^1]))
            except ValueError:
                continue
            raise AssertionError('damaged frame accepted')
    host=row['hostCredit']
    commands,acks,work=host['commands'],host['acknowledgements'],row['commandExecutionCosts']
    assert len(commands)==len(acks)==len(work)==256
    assert row['plannedOfferedBytesPerSecond']==20000
    assert row['actualRx']['udrReads']==row['actualRx']['softwareRingConsumedBytes']==256*size
    window=127//size
    for i,c in enumerate(commands):
        assert c['bytes']==size and c['line']==acks[i]['line']==i+1 and work[i]['line']==i+15
        assert c['lastFrameComplete']==c['wireStart']+size*640-24
        assert c['lastFrameComplete']<min(acks[i]['receivedAt'],work[i]['end'])
        if i>=window:assert c['wireStart']>acks[i-window]['receivedAt']
    def middle(seq,field):
        return seq[191][field]-seq[63][field]
    partition=stream.attribute_window(row['actualForeground'],row['actualCommands'],
        row['irqSpans'],work[63]['end'],work[191]['end'])['exclusiveObservedCycles']
    assert sum(partition.values())==middle(work,'end')
    assert partition['g1Execution']==sum(c['ownCycles'] for c in work[64:192])
    edges=[e['cycle'] for e in row['actualPlanner']['physicalXYZEdges']
           if e['axis']=='X' and e['value'] and 79<=e['generation']<=206]
    assert len(edges)==(2145 if mode==POINT else 3901 if den==5 else 1219)
    if mode==POINT:
        # Exact nominal byte budget: 128 * 0.11 mm / 100 mm/s.
        assert size==22 and feed==6000 and 128*size*800==2252800
        assert all(decode_binary_v2_g1(raw[j*22:(j+1)*22]) ==
                   (j+15,dict(x=stream.f32((j+1)*11/100),
                              e=stream.f32((j+1)*11/1600),f=6000.)) for j in range(256))
    ticks=edges[-1]-edges[0]
    speed=16e6*(len(edges)-1)/(row['initialPlanner']['stepsPerMm'][0]*ticks)
    target=feed/60
    print('XEF',json.dumps(dict(board=row['board'],mode=mode,period=size*800,
        offered=20000,geometryBps=target*den*size,geometryCycles=round(128*16e6/(den*target)),
        partition=partition,rx=middle(commands,'lastFrameComplete'),ack=middle(acks,'receivedAt'),
        dispatch=middle(work,'end'),edges=len(edges),ticks=ticks,speed=round(speed,3),
        ackBps=round(128*size*16e6/middle(acks,'receivedAt'),2),releaseProof=False),sort_keys=True),flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5 or sys.argv[-1] not in REFERENCE:
        raise SystemExit('require assertions, evidence directory, ZIP, board and mode')
    mode=sys.argv[-1]
    argv=sys.argv[:-1]+['all75' if mode=='v2-75' else 'all60']
    original=stream.trial
    checked=[]
    def inspect(*args,**kwargs):
        if mode=='v2-75' and sys.argv[-2]=='RF2000v2':
            # Equal nominal E steps use the same unrounded X fraction
            # as the corresponding V1 replay.
            oracle=runpy.run_path(str(ROOT/'task0032-v1-reverse.py'))
            image=Path(sys.argv[1])/'RF2000v2/build/Repetier.ino.elf'
            assert oracle['IMAGES'][sha256(image.read_bytes()).hexdigest()]=='unit'
            with patch.object(stream,'make_manifest',oracle['equal_step_oracle'](stream.make_manifest)):
                row=original(*args,**kwargs)
        else:
            row=original(*args,**kwargs)
        report(row,mode)
        checked.append(row['board'])
        return row
    with TemporaryDirectory() as work, patch.object(stream,'trial',inspect),patch.object(sys,'argv',argv):
        runpy.run_path(str(specialize(Path(work),mode)),run_name='__main__')
    assert checked and set(checked)=={sys.argv[-2]}
