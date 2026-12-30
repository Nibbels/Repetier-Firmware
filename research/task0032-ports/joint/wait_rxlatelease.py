"""X44 #2995. Keep the two enabled guard deadlines on a continuous clock through B28933."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpostlease as post

prior,t,v = post.prior,post.grid.t,post.prior.v
AT,END = 6862605,post.END+391*t.poll.GRID
META = (v.C+AT,0x36304,8687,64,1432,0)
PIN = '918f83967850954ffd28646eaa9c8b48c85d14f548567152525daa6781a05184'
PREVIOUS = 'f7feb81805c0d96d5a7ae0bcec2b57a0c025e2bd01957a301b6bc7e5b94588f2'
MOD = 65536


def sample(meta,mem,regs):
    if (tuple(meta[:6])!=META or len(regs)!=32 or sha256(mem+regs).hexdigest()!=PIN):
        raise ValueError('Expected the checked N38 dispatcher observation')
    return prior.fields(mem)


def targets(args):
    if len(args)==1:
        buf = args[0].read_bytes()
        return sample(META,buf[:8704],buf[8704:])
    if len(args)!=6:
        raise ValueError('Expected memory with registers appended or all six simulation inputs')
    return prior.cut.observe(args,{AT:sample})[AT]


def lift(counter,target):
    """First equality still eligible at this sample. Compare values wrap at 65536."""
    if type(target) is not int or type(counter) is not int or not 0<=target<MOD:
        raise ValueError('Expected counter and unsigned 16-bit OCR')
    distance = (target-counter)%MOD
    if not 5<=distance<=prior.TOP:
        raise ValueError('Compare outside the guard')
    return counter+distance


def deadline(start,at,end,word):
    base = prior.origin(start)-v.C
    a,b = (at-base)//prior.DIV,(end-base)//prior.DIV
    n = lift(a,word)
    guard = base+(n-4)*prior.DIV
    if not (at<end<guard and 0<a<MOD<=b<n<2*MOD):
        raise ValueError('Uncovered wrap or expired guard')
    assert all(5<=remaining<=prior.TOP for remaining in (n-b,n-a))
    # For every later sample s through b, n <= s+TOP and
    # (s+TOP)-b >= 5. The modulo word always denotes that next equality.
    assert n<=a+prior.TOP<=b+prior.TOP<2*MOD
    return dict(target=word,unwrapped=n,wrap=base+MOD*prior.DIV,
                left=[n-a,n-b],guard=guard,flag=guard+5*prior.DIV)


def prefix(data,t5,words):
    base = prior.origin(prior.START[0])
    grants = [(t,lift((t-base)//prior.DIV,n)) for t,n in data['grants'] if t<v.C+AT]
    # The earlier proof uses the same prescaler origin for every grant.
    # Lift only the 16-bit OCR. The write and mask dates remain unchanged.
    target = lift((v.C+AT-base)//prior.DIV,words[0])
    return prior.prefix(data|dict(grants=grants),t5,AT,[target,words[1]])


def run(traces,progress,previous,*args):
    if not __debug__:
        raise ValueError('Enable assertions')
    start = post.grid.base.load('POSTLEASE',previous.read_bytes(),PREVIOUS)['cuts'][-1]
    assert start['through']==post.END+t.B_MAX<AT
    old = post.extend(start,AT)
    words = targets(args)
    assert words==[10719,10731] and prior.TOP==12500 and prior.DIV==256
    writes = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        t5 = v.host.actual.load(progress/f't5-{ms}.json',prior.lease.PINS[ms])
        writes.append(prefix(data,t5,words))
    assert writes==[[6841719,6852420]]*4
    until = END+t.B_MAX
    a,b = [deadline(s,AT,until,n) for s,n in zip(prior.START,words,strict=True)]
    assert AT<a['wrap']<b['wrap']<until<a['guard']<b['guard']
    new = dict(at=AT,through=until,last=writes[0],timer3=a,timer5=b,memory=PIN)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=PREVIOUS,cuts=[old,new])


if __name__=='__main__':
    print('WAIT_RXLATELEASE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
