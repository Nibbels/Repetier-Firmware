"""X44 #2995. Bound the first nonzero grid sample and its publication between packets."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxslowcut as cut, wait_rxturncopy as copy, wait_rxrasterz as raster

job=raster.z.job
PINS={
    'SLOWCUT':'0a4a649c80237395736fc7b3bb7b3dbdfb04e80093c9406ddba47543df6aa992',
    'SLOWX':'e9bbc923124bc84f9f64cd444b39a2a5f3cc5aa9800e7fb88e8843900250ff2f',
    'SHIFTGRID':cut.INPUTS['SHIFTGRID'],
}
# at, PC, counted X steps, SHA-256 of SRAM and registers
STATES={
    12995869:(0x36304,4044,'453333ee104d23790be01076f75200eab809d2b6e07650a7c9f7748878bc8160'),
    13010208:(0x3baf2,4048,'69c9ed0f4244bf252636f914ea0cbfb5edefc2be0ae615546b1514319d76df36'),
    13028077:(0x3ba32,4053,'9be0b42e05f47a7721245bec909a8fc2c21a73fa080dfc74c11ca85bc69db17c'),
    13077046:(0xf444,4066,'5381f54a597b17737e8060e825d5aa5690420b53249ae5fd4073700f434d4eef'),
    13080983:(0x1e252,4067,'d14bd1e2f231b80c37dc27ae98aba8accb802f383f89fbb40808ee5b1bee6a46'),
    13085211:(0x794c,4068,'08bf549e2b6e59b160e2946804231ef0af55958d2dfb27bbaa2f8a6a9929de08'),
    13089166:(0x36304,4069,'95e5848b280dccff050f20e1c8ea715febf5d013977a9e12a34f74bd3b482ed2'),
    13103529:(0x3456e,4073,'22796daffc335caf793ff06c378534589bfca1d11af4a216ab195372a5069985'),
}


def geometry():
    p=job.profile()
    if p.reference or p.manual or job.Z!=256:
        raise ValueError('Different mesh or correction offset')
    values=list(job.heights(p,(30,3047)))
    if values!=[0]*2636+[-1]*381+[-2]:
        raise ValueError('Different grid interpolation')
    assert all(cut.motion.plan(n)['dx']>0 for n in cut.motion.RING)
    return dict(firstMinusOne=2666+1372,firstMinusTwo=3047+1372)


def capture(args):
    if len(args)==1:
        return {t:(args[0]/str(t)).read_bytes() for t in STATES}
    if len(args)!=6:
        raise ValueError('Expected six replay inputs or the snapshot directory')
    raw={}
    def save(at,data):
        if at in STATES:
            raw[at]=data
    *_,stamps=cut.prior.observe(args,save,STATES)
    for t,(pc,_,digest) in STATES.items():
        cut.prior.same(stamps[t],dict(pc=pc,at=t,memory=digest,irq=0,skip=False,enabled=1))
    return raw


def memory(at,raw):
    pc,x,digest=STATES[at]
    if len(raw)!=8736 or sha256(raw).hexdigest()!=digest:
        raise ValueError('Different snapshot',at)
    if pc==0x36304 and int.from_bytes(raw[-4:-2],'little')!=8687:
        raise ValueError('Expected outer dispatcher')
    z=list(struct.unpack_from('<iiiii',raw,0x45e))
    xy=list(struct.unpack_from('<iiii',raw,0xa46))
    if z!=cut.prior.settled(x,-int(x>=4068))['z'] or xy!=[x-1372,0,x-1372,0]:
        raise ValueError('Unsettled correction or unexpected motion')
    return [at,x,raw[0x200],raw[0x4fc],raw[0x4fd],z[-1]]


def linked(code):
    if sha256(code).hexdigest()!=copy.TEXT:
        raise ValueError('Expected X44 #2995 .text')
    assert code[0xde1a:0xde24]==bytes.fromhex('8091fc04 8111 1092fc04')
    assert code[0xdeee:0xdf1a]==bytes.fromhex(
        '80910002 8150 80930002 8111 11c0 8091fd04 91e0 8927 8093fd04 '
        '8823 09f4 4ac0 8fe3 80930002 81e0 8093fc04')
    assert code[0x7900:0x7904]==bytes.fromhex('c0926a04')
    assert code[0x9ec8:0x9ecc]==bytes.fromhex('0e94213a')


def separate(windows,states,correction):
    left,current,right=windows
    if (left[0],current[0],right[0])!=(136,137,138):
        raise ValueError('Different packet window')
    before,entry,after,late,used,done,resume,last=states
    k=30062
    post=cut.date(k)
    next_post=cut.date(k+63)
    if not (left[2]<before[0]<post<entry[0]==current[1]<current[2]<after[0]
            <late[0]<used[0]<correction['flag']<correction['up']<correction['down']
            <correction['end']<done[0]<resume[0]<last[0]==right[1]<right[2]<next_post):
        raise ValueError('The correction may intersect the RX window')
    if [q[3] for q in states]!=[0,1,1,1,0,0,0,0]:
        raise ValueError('Different tick consumption')
    if [q[1] for q in states]!=[4044,4048,4053,4066,4067,4068,4069,4073]:
        raise ValueError('Different sampled positions')
    for at,x,count,tick,phase,applied in states:
        elapsed=(at-post)//4096
        if (phase!=int(elapsed>=0) or count!=63*phase-elapsed or applied!=-int(x>=4068)):
            raise ValueError('Different compensation countdown or result')
    return dict(compare=k,posted=post,following=next_post,stillPending=after[0],
                usedBy=used[0],margin=after[0]-current[2],settledBy=done[0])


def run(archive,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    data,graph,calendar=[copy.s.load(key,f.read_bytes(),sha)
        for (key,sha),f in zip(PINS.items(),inputs[:3],strict=True)]
    assert graph['table']==data['table']==cut.motion.TABLE
    assert calendar['first']==list(cut.FIRST)
    build=copy.tx.fault.builds.inspect(archive)
    linked(build.flash[:build.text_size])
    raw=capture(inputs[3:])
    states=[memory(t,raw[t]) for t in STATES]
    for row in data['cuts'][-2:]:
        assert STATES[row['at']]==(row['pc'],row['step'],row['memory'])
        cut.motion.bind(row)
    windows=data['windows'][-3:]
    proof=separate(windows,states,data['correction'])
    levels=geometry()
    assert graph['motion'][-3]['stop']<=levels['firstMinusOne']
    assert levels['firstMinusOne']<states[0][1] and graph['motion'][-1]['stop']<=levels['firstMinusTwo']
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                states=states,windows=windows,proof=proof,levels=levels)


if __name__=='__main__':
    print('WAIT_RXSLOWZ',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
