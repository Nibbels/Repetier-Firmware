"""Where does the first continuous RX service end? See burst_edges.md."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile
from parallel.d import x_memory, x_pair, x_required

REV='ab23e7fe76b222171d66e0271a93d3067024d883'
PINS={
    'reloc_arms.md':'257db0bd8268016df21f47d10949c75d70aa4cc79e4b22507549b9ab71002959',
    'reloc_arms.py':'360ce53cd2ba1609bee823f93117cb442f88db024e559bc1a4b4f06ccd646072',
    'reloc_arms_check.py':'830ecb11733ce318c7e9a19a58b64248ea9a643eb3a1ac037c649f11c96a5a7c',
    'reloc_burst.py':'f7ea01ca5006ae4b1bb3f5d40e7960335e331bdcac17a0dd4b8d7bd87ad6f6d3',
    'reloc_burst.md':'a0732cd2a4f9f8a5204d0cc592ccc41689b3d6a3cbaf15984eb146952e6736f0',
    'reloc_burst_check.py':'fd11e7a0493f96ca2d9e4fa7c7c29ad743028df0f9e15629208d4401c359df5b',
    'reloc_refill.py':'57417a9141b4a13ce3c6705a9724f6fe91df855b9ea30e15868aefc8233e0d3b',
    'reloc_refill_check.py':'2d3908799bf50786101a8b0da60f8de35a5c85cb498c3ec4cc7834db5ddf9fcb',
    'restart.py':'ef9a7fe013c86c57620c2ccfdcf2291ee38bba38aa45ab701825e7c80f99e740'}
FIRST,ARM,Q=134770142,134770299,134770875
FRAME=640


def split(first,q,first_read,second_read,latency,duration,*,pause=0):
    """Classify a whole first-end interval (p,q] with identical first selection q.

    Same second selection applies only if the second end is already visible there.
    An extra pause, if supplied, occurs strictly between frames 1 and 2.
    """
    args=first,q,first_read,second_read,latency,duration,pause
    if not all(type(v) is int for v in args) or not (0<first<=q and pause>=0 and
            0<latency<duration<FRAME and q+latency==first_read):
        raise ValueError('bad interval')
    exit1=q+duration
    q2=second_read-latency
    exit2=q2+duration
    if not exit1<q2<=exit1+6:
        raise ValueError('unexpected continuation')
    earliest3=first+2*FRAME+pause
    if earliest3<=exit2:
        raise ValueError('third byte may precede the second return')
    lo=first
    intervals=[]
    for event in (first_read,exit1,q2):
        hi=min(q,event-FRAME-pause)
        intervals.append([lo,hi,hi-lo+1] if lo<=hi else [])
        lo=max(lo,hi+1)
    intervals.append([lo,q,q-lo+1] if lo<=q else [])
    assert sum(r[2] for r in intervals if r)==q-first+1
    return dict(ends=intervals,picks=[q,q2],returns=[exit1,exit2],
                thirdAtLeast=earliest3,margin=earliest3-exit2)


def linked(z):
    img=x_memory.Image(z)
    # The pending state of the second byte must not be sampled between
    # the first UDR read and the second selection.
    reads={p:x_memory.address(op,arg) for p,(op,arg) in img.ins.items()
           if op=='lds' and x_memory.address(op,arg) in (0xc0,0xc6)}
    assert reads=={0x339a6:0xc0,0x339aa:0xc6}
    return img.digest


def printed():
    # N91 is in a controller call. N107 instead has a TX entry and no controller.
    t91=140059643
    t107=159323318
    clocks=[7267,7575,17488,17802]
    assert -25<8<41<90<133<3064<5624<clocks[0]<clocks[1]<8309<clocks[2]<clocks[3]<32987
    assert 8+33==41 and 8+82==90
    n92=562414+2*FRAME
    n107=654+2*FRAME
    assert 14+61==75 and n107+18*FRAME==13454
    assert sum(n107+i*FRAME<8178 for i in range(19))==10
    return dict(n91=dict(arm=t91,age=41+25,firstGrantAfterRead=clocks[1]-41,
                         nextEndAfterBed=n92-clocks[3],newEnd=n92),
                n107=dict(arm=t107,firstEnd=n107,afterEmptyTX=n107-75,
                          rxBeforeDisable=10))


def run(a_dir,report,arduino,native):
    build,pins=x_pair.INPUTS['3006']
    for path,pin in [*((a_dir/name,pin) for name,pin in PINS.items()),
                     (report,x_required.PAIRS['3006']),(arduino,pins[0]),(native,pins[1])]:
        if sha256(path.read_bytes()).hexdigest()!=pin:
            raise ValueError(f'wrong input {path}')
    data=json.loads(report.read_bytes())
    assert data['sha']==build
    with ZipFile(arduino) as z,ZipFile(native) as n:
        assert data['elf']==[linked(z),linked(n)]
        usb=z.read(x_pair.BOARD+'/build/sketch/UsbSerial.cpp')
        assert b'status & (_BV(FE0) | _BV(DOR0) | _BV(UPE0))' in usb
    duration,latency=data['services']['rx']
    assert (duration,latency)==(82,33)
    proof=split(FIRST,Q,134770908,134770992,latency,duration)
    assert proof['ends'][0]==[FIRST,134770268,127]
    assert FIRST<=ARM<proof['returns'][0]
    return dict(sha=build,sourceA=REV,conditional=True,releaseProof=False,
                rawReplayed=False,**printed(),n58=proof)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('A/parallel/a 3006.json 3006.zip 1442.zip')
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
