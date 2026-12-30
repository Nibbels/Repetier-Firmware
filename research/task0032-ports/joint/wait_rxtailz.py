"""X44 #2995. Separate scheduled Z refreshes from the N155 and N172 receive windows."""
from hashlib import sha256
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxslowz as old, wait_rxtailcut as cut

# Last packet before the correction, B, prior height, outer dispatcher on each side.
POINTS={
    155:(30437,-1,
         (14487664,4421,'6c91e5939cb712607171dbde802345f65ce21bbfacef9bef105392e5687a8508'),
         (14567979,4441,'c2b1f432adce0eb437f27d921c0ab6c66baf4534b5ac7b73456d24c7e1e52b3d')),
    172:(30812,-2,
         (15993239,4802,'8ffc578a9d2e91c09162fb21cf019a34b319a3f0b9a664350a3a4bc0ffb214d1'),
         (16138408,4838,'b2898933a21513521898e8a8b3c705949b5b4a752b06c342f58fcbebdeffeb57')),
}


def levels():
    values=list(old.job.heights(old.job.profile(),(2666,3809)))
    if values!=[-1]*381+[-2]*381+[-3]*381+[-4]:
        raise ValueError('Different mesh samples')
    return {i:4038+381*(-1-i) for i in (-1,-2,-3,-4)}


def sample(point,raw,z,k):
    t,step,digest=point
    if len(raw)!=8736 or sha256(raw).hexdigest()!=digest:
        raise ValueError('Different outer dispatcher')
    if (struct.unpack_from('<iiiii',raw,0x45e)!=(256+z,256,0,z,z)
            or struct.unpack_from('<iiii',raw,0xa46)!=(step-1372,0,step-1372,0)
            or int.from_bytes(raw[-4:-2],'little')!=8687):
        raise ValueError('Different Z correction, position or frame')
    delta=(t-cut.date(k))//4096
    phase=int(delta>=0)
    if k%125!=62 or not -62<=delta<63 or (raw[512],raw[0x4fc],raw[0x4fd])!=(63*phase-delta,0,phase):
        raise ValueError('Different compensation tick or counter')
    return [t,step,raw[512],phase,z]


def capture(model,points,args):
    times={q[0]:model for q in points}
    if len(args)==1:
        return {t:(args[0]/str(t)).read_bytes() for t in times}
    if len(args)!=6:
        raise ValueError('Expected six replay inputs or the snapshot directory')
    raw={}
    def save(at,data):
        if at in times:
            raw[at]=data
    *_,stamps=cut.observe(args,save,times,max(times)+1)
    for t,_,digest in points:
        cut.turn.same(stamps[t],dict(pc=0x36304,at=t,memory=digest,irq=0,skip=False,enabled=1))
    return raw


def gap(n,windows,correction):
    before,active,after=windows
    k,z,left,right=POINTS[n]
    flag=cut.date(k)
    next_flag=cut.date(k+63)
    if ([w[0] for w in windows]!=[n-1,n,n+1] or not
            before[2]<left[0]<active[1]<active[2]<flag<correction['flag']
            <correction['up']<correction['down']<correction['end']
            <right[0]<after[1]<after[2]<next_flag):
        raise ValueError('Correction not separated from RX')
    return [flag-active[2],after[1]-correction['end']]


def check(n,states,model,args):
    k,z,left,right=POINTS[n]
    raw=capture(model,(left,right),args)
    coords=levels()
    first=states['cuts'][0]['packet']
    i=n-first
    gaps=gap(n,states['windows'][i-1:i+2],states['correction'])
    if not (model.WINDOWS[n-1][1]<=coords[z-1]<=left[1]<right[1]<coords[z-2]
            and model.WINDOWS[first][0]>coords[z]
            and model.WINDOWS[first+len(states['cuts'])-1][1]<=coords[z-2]):
        raise ValueError('Different mesh threshold or unbound section')
    for row in states['cuts']:
        d=z-int(row['packet']>n)
        if row['z']!=[256+d,256,0,d,d]:
            raise ValueError('Unsettled packet entry')
    return dict(compare=k,firstX=coords[z-1],margins=gaps,
                before=sample(left,raw[left[0]],z,k),after=sample(right,raw[right[0]],z-1,k))
