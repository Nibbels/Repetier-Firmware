"""Recheck the four histories and their independent TX timing logs."""
from pathlib import Path
import sys
from bisect import bisect_right
from hashlib import sha256
import json
from unittest.mock import patch
import solo_guard_check as gate
from solo_split_check import IMAGES as previous, SITES as sites, RECORDS as records
from solo_defer_paths import IMAGES as scheduled

checks=gate.checks
IMAGES={**scheduled,'double':previous['double'],
        'plain':(checks.group.HEX['1a'],247316,'a69f29cb84c19eaafae2ffcfef81fc9288afd8e14cf1d705b13ce4eb76c8079a')}
SITES={'defer':(0x1af9e,0x28fe6),'front':(0x31056,0x15e0c),
       'plain':(0x1707a,0x28484),'double':sites['double']}
RECORDS={'defer':'418b874b53e351ec4c29bfb068974b634282991da44dac57d4199a4cc6e26ec8',
         'front':'fb3df07676173d722ab05e011678ca4a451325f837e56644cef7f56047bc61c1',
         'plain':'ac0170d0d308c7a76dcb04de82aeeeec32ca18fd51b63eb37fbc62a1216b3b3a',
         'double':records['double']}


LOGS={
    'plain': '9a52865ec3c9a0767cf5d334490440e49a3afb5b489d639a3ad310156a9740b3',
    'double': '68fe4c6378b1b728d1ac4330d4d78d2e042922b6c41b0a82017842214ca5d100',
    'defer': 'cf1f3e336d9008f0efdd3eea4004b2bcda23a7966cd7b0a9ab3f00c005a7b695',
    'front': '86b37e83c6dc377c403649c2fe0e00186beb3bd5cfaef40ebc8010b20a24a5d2',
}


def metrics(name,events,tx,timer,rx,n):
    assert len(rx)==5734 and n==2413
    t1=[t for _,t,e in timer]
    sites={'defer':(0x268a8,0x26a4a),'front':(0x136ce,0x13870)}
    stores=0
    nested=0
    # Keep logical TX enabled through temporary Timer1 masks. A new
    # foreground publication starts the wait only once the register is
    # empty. No gap from an idle sender counts as an interrupt delay.
    due=finish=control=0
    restore=None
    available=[]
    writes=[]
    idle=[]
    masks=[]
    for cycle,addr,value,vector,pc in events:
        if vector==17:
            assert addr==0xc1 and name in sites
            stores+=1
            if restore is None:
                assert pc==sites[name][0] and value==control&~32
                restore=cycle
            else:
                assert pc==sites[name][1] and value==control
                if control&32:
                    masks.append(cycle-restore)
                restore=None
            continue
        if vector==0:
            assert restore is None and addr==0xc1
            if value&32:
                assert not control&32
                due=max(cycle,due)
            control=value
            continue
        assert vector==26 and restore is None and control&32
        _,at,end=tx[len(available)]
        index=bisect_right(t1,at)-1
        nested+=index>=0 and at<timer[index][2]
        assert due<=at<=cycle<end
        available.append(at-due)
        if addr==0xc1:
            assert value==control&~32
            control=value
        else:
            assert addr==0xc6
            writes.append(cycle-due)
            idle.append(max(0,cycle-max(due,finish)))
            # Shift starts once a previous frame has ended, leaving
            # the data register empty for the next byte.
            due=max(cycle,finish)
            finish=due+640
    assert restore is None and len(available)==len(tx) and len(writes)==n
    assert stores==(len(timer)*2 if name in sites else 0)
    if name=='defer':
        assert not nested
    return (len(tx),nested,max(available),max(writes),max(idle),sum(idle),len(masks),max(masks,default=0),max(t+33-s for s,t,e in rx),max(e-s for s,t,e in timer))


def check(*args):
    with patch.dict(checks.group.HEX,{key:v[0] for key,v in IMAGES.items()},clear=True), \
         patch.dict(gate.IMAGES,IMAGES),patch.dict(checks.IMAGES,IMAGES), \
         patch.dict(checks.SITES,SITES),patch.dict(checks.RECORDS,RECORDS), \
         patch.object(checks,'ceiling',gate.ceiling),patch.object(checks,'inspect',gate.verify):
        checks.check(*args)
        name=checks.group.identify(args[1])
    logs=[(ms,(args[2]/('tx-'+str(ms)+'.dat')).read_bytes()) for ms in (0,200,275,500)]
    assert sha256(b''.join(sha256(raw).digest() for _,raw in logs)).hexdigest()==LOGS[name]
    for ms,raw in logs:
        print('TX_WAIT',name,ms,*metrics(name,*json.loads(raw)),'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply OBJDUMP build-dir run-dir booking.json')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
