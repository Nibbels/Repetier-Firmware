"""X44 #2995. Bind one monotone height transition to a packet or its trailing gap."""
from hashlib import sha256
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxtailz as old

date=old.cut.date
# COMPB, previous level, optional in-packet owner and two outer dispatches.
POINTS={
    185:(31187,-3,5203,
         (17600791, 5196, '134ff39c1668f3b0d244525f5aebcc710d0eca68e6026ded81ce33fc452b30cc'),
         (17741659, 5232, '799f477be9b5a6a80da47bdf495e4703951cb273281991d018e688887370ec8e')),
    196:(31500,-4,None,
         (18823798, 5537, 'c4fe24eb4ee2925d83314b2c7bb79e61120fbd7e0de957ced1cd6526c13a299f'),
         (18953765, 5574, '4a2e233b25495a1627152144f4bd9c1b1ef17943ecc9ffccefead13221d0907e')),
    211:(31875,-5,6004,
         (20417055, 5996, '2b34f6b50cc3515fb6f148f85e403019812b4dd2268518129247ae2e207b92dc'),
         (20523012, 6027, 'e091a11c842faef1962265f880e16b47902ce95a23726a8bd37079285a8da381')),
    223:(32187,-6,None,
         (21662249, 6359, '7caafef78b92ede786767de9d6f34c4f3f632934c7e4636cf23627504c4a807a'),
         (21781705, 6394, '468f1ee8076ebdd6069f865d54dcf3be9268189693ac0dfe10ec668c99b7cd89')),
    236:(32500,-7,None,
         (22941292, 6732, '36b0177da1130f37e5c7639176f495bd37ae96d13e91d4ff8743e6c17dcedecd'),
         (23041526, 6761, 'dcd4ceb9d061b801e2848ac00f0bb60b7752520a72f8fe4e722d5211c5f033fc')),
}


# A settled dispatch after the preceding COMPB tick.
EARLIER={
    211:(20210893,5936,'07b3f05235af0de9239b42f09bd9a9f406941728a3e95cce34bdcc4857cda42a'),
    223:(21478496,6306,'30efd26efa367673b64d82514f95037fc60e8915147d61e83c3bea22fe603fa4'),
    236:(22859835,6708,'86186a039d207081e57447fd2d87659a403d977851a9d87abc59f9ccee82593f'),
}


def levels():
    job=old.old.job
    values=list(job.heights(job.profile(),(2666,5550)))
    if values!=[-1-i//381 for i in range(2885)]:
        raise ValueError('Different mesh or interpolation')
    return {**{z:4038+381*(-z-1) for z in range(-1,-9,-1)},-9:6923}


def phase(raw,t,k,pending):
    span={0:62,62:63}[k%125]
    delta=(t-date(k))//4096
    count,mode=(span-delta,int(span==63)) if delta>=0 else (-delta,int(span==62))
    if (not span-125<=delta<span or (raw[512],raw[0x4fc],raw[0x4fd])!=(count,pending,mode)
            or raw[0x487]!=1 or not 1<=count<=63):
        raise ValueError('Different compensation tick')
    return [count,mode]


def zstate(row,level):
    if row['z']!=[256+level,256,0,level,level]:
        raise ValueError('Unsettled Z target or position')


def bracket(extra,pulse,owner,z):
    # A deferral would leave the new target visible. The very next
    # Timer1 emits the pulse and is settled at the right observation.
    by={r['step']:r for r in extra}
    left,right=by[owner-1],by[owner]
    zstate(left,z)
    zstate(right,z-1)
    if (len(by)!=len(extra) or not left['at']<left['nextT']==pulse['flag']
            <=pulse['selected']<pulse['up']<pulse['down']<pulse['end']<right['at']
            or right['last17']!=[pulse[f] for f in ('flag','selected','end')]
            or not 51017<=left['zClock']<=0x7fff0000
            or not 0xffff0000<=right['zClock']<2**32):
        raise ValueError('Missing consecutive Timer1 observations')
    return [left['at'],right['at']]


def check(n,states,model,args):
    k,z,owner,left,right=POINTS[n]
    coords=levels()
    first=states['cuts'][0]['packet']
    i=n-first
    before,active,after=states['windows'][i-1:i+2]
    pulse=states['correction']
    entry=states['cuts'][i]
    if (not before[0]==n-1 or active[0]!=n or after[0]!=n+1 or not
            before[2]<left[0]<active[1]==entry['at']<active[2]<right[0]<after[1]
            or not left[0]<date(k)<pulse['flag']<=pulse['selected']<pulse['up']
            <pulse['down']<pulse['end']<right[0]<date(k+(62 if k%125==0 else 63))):
        raise ValueError('Wrong correction window')
    if not (coords[z]<=model.WINDOWS[first][0] and all(model.WINDOWS[p][1]<=coords[z-1] or
            (n in EARLIER and EARLIER[n][0]<a<b<date(k)) for p,a,b in states['windows'][:i])
            and coords[z-1]<=right[1]<model.WINDOWS[n+1][0]
            and model.WINDOWS[max(model.WINDOWS)][1]<=coords[z-2]):
        raise ValueError('Unpriced height change')
    for row in states['cuts']:
        zstate(row,z-int(row['packet']>n))
    samples=[left,right]
    limits=[]
    if owner is None:
        if active[2]>=date(k) or 'packet' in pulse:
            raise ValueError('Unpriced in-packet correction')
    else:
        if (pulse.get('packet')!=n or not date(k)<active[1]<pulse['flag']<pulse['end']<active[2]
                or not coords[z-1]<=left[1]<model.WINDOWS[n][0]<=owner<model.WINDOWS[n][1]):
            raise ValueError('Different in-packet correction')
        limits=bracket([r for r in states['extra'] if r['packet']==n],pulse,owner,z)
        samples.append((entry['at'],entry['step'],entry['memory']))
    if n in EARLIER:
        samples.append(EARLIER[n])
    if len(args)==6:
        raw={}
        times={t:model for t,_,_ in samples}
        def save(t,data):
            if t in times:
                raw[t]=data
        *_,stamps=old.cut.observe(args,save,times,max(times)+1)
        for t,_,digest in samples:
            pc=entry['pc'] if t==entry['at'] else 0x36304
            old.cut.turn.same(stamps[t],dict(pc=pc,at=t,memory=digest,irq=0,skip=False,enabled=1))
    else:
        raw=old.capture(model,samples,args)
    counters=[]
    for j,(at,step,digest) in enumerate(samples):
        image=raw[at]
        if len(image)!=8736 or sha256(image).hexdigest()!=digest or (
                at!=entry['at'] and int.from_bytes(image[-4:-2],'little')!=8687):
            raise ValueError('Different dispatcher or entry')
        level=z-int(j==1)
        if (struct.unpack_from('<iiiii',image,0x45e)!=(256+level,256,0,level,level)
                or struct.unpack_from('<iiii',image,0xa46)!=(step-1372,0,step-1372,0)):
            raise ValueError('Different correction, nominal or physical position')
        counters.append([at,step,*phase(image,at,k,int(at==entry['at']))])
    return dict(compare=k,firstX=coords[z-1],owner=owner,bracket=limits,counters=counters)
