"""X44 #3006 and #1442. First low edge pair after a visible armed Timer3 compare."""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

from parallel.d import heat_age, heat_age_linked as linked, solo6, wrap_early, x_memory, x_pair


def cuts(image):
    ins=image.ins
    def vector(v,pc):
        assert unpack_from('<HH',image.code,4*v)==(0x940d,(pc//2)&65535)
        assert 0x20000<=pc<0x40000
    for v,pc in ((21,0x2b144),(22,0x2b70a),(32,0x2b3e2),(33,0x2b3e2)):
        vector(v,pc)

    def cost(start,probe,checks):
        pc=start
        clocks=10
        while pc<probe:
            op,arg=ins[pc]
            assert op in ('in','push','eor','movw')
            clocks+=1+int(op=='push')
            pc+=2
        assert pc==probe
        for word in checks:
            op,arg=ins[pc]
            assert f'{op} {arg}'==word,(hex(pc),op,arg)
            # Armed and pending, so BREQ falls through at the test.
            clocks+=dict(ldi=1,sts=2,call=5,cbi=2,lds=2,breq=1,andi=1,
                         **{'and':1,'in':1})[op]
            pc=0x2b3c6 if op=='call' else pc+(4 if op in ('lds','sts') else 2)
        return clocks

    test=['in r24, 0x18','lds r25, 0x0071','and r24, r25','andi r24, 0x06']
    call=['call 0x2b3c6']
    low=['ldi r24, 0x01','sts 0x0811, r24','sts 0x0506, r1','cbi 0x05, 4','cbi 0x0e, 2']
    return dict(compa=cost(0x2b144,0x2b16a,test+['breq .+26']+low),
                compb=cost(0x2b70a,0x2b750,test+['breq .+4']+call+low),
                timer3=cost(0x2b3e2,0x2b408,call+low))


def deadline(proof,paths,*,early=True):
    raw,_,_,frag,_,suffix=proof
    j=wrap_early.hold.bounded_returns(raw,0) if early else 0
    assert j==(2 if early else 0)
    # First opening of a fresh regular Timer1 must admit A or B.
    # An old invocation can have at most one open instruction until its return.
    old=frag[1]
    returned=suffix[1]+raw[1+1+j+1]+j*wrap_early.EARLY+wrap_early.wrap18.FINAL
    select=111+6+max(old,returned)
    if select>=heat_age.GRID:
        raise ValueError('first opening too late')
    return dict(early=j,old=old,returned=returned,selection=select,
                fromCompare=heat_age.PHASE+heat_age.GRID+select+max(paths.values()))


def run(arduino,native,timer,prefix):
    data=solo6.load(timer)
    prices=heat_age.run(timer,prefix)['cycles']
    pair=[]
    for path,pin in zip((arduino,native),linked.PINS,strict=True):
        if sha256(Path(path).read_bytes()).hexdigest()!=pin:
            raise ValueError('wrong X44 archive')
        with ZipFile(path) as z:
            x_pair.verify(z,linked.SHA)
            pair.append(cuts(x_memory.Image(z)))
            if path==arduino:
                q=json.loads(z.read('task0032/irq-cpu.json'))['boards'][linked.BOARD]
                assert max(q[i]['ownCpuBodyCycles']+10 for i in ('23','25','26','32'))==111
                assert max(q[i]['ownCpuBodyCycles']+10 for i in ('21','22'))<heat_age.GRID
                assert all(not q[i]['interruptOpenSites'] for i in ('21','22','23','25','26','32'))
    assert pair[0]==pair[1]
    paths=pair[0]
    assert paths['compb']==prices['timer3Low']-prices['selection']-heat_age.GRID-heat_age.PHASE
    return dict(sha=data['sha'],conditional=True,releaseProof=False,runHistory=False,
                paths=paths,all=deadline(data['proof'],paths),
                noMechanical=deadline(data['proof'],paths,early=False))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('3006.zip 1442.zip solo6.json heat_age_linked.json')
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
