"""X44 #2995. The final constant-rate slots preceding the 6821 ceiling."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxrepeatx as prior

h,cut=prior.h,prior.cut
D,PERIOD,RATE=cut.D,prior.PERIOD,prior.RATE
AT=9034625
TABLE='7cfdbdca73a90bf49e52558f561ec96d5f230c72869afd04ea1dd57374326bd0'
PINS={'HIGHCUT':prior.PINS['HIGHCUT'],
      'REPEATX':'4f4fb518621964acd24fd0af6cf1a61513d577abd5de4375ec726941ae0bc85a'}
DE=(3,3,4,4,3,4,3,3,4,4,3,3,4)


def plan(n,repeat=0):
    if type(n) is not int or not 63<=n<=75 or type(repeat) is not int or repeat:
        raise ValueError('Expected an unrepeated N63..75 slot')
    dx=30+n%2
    first=2866+(61*(n-63)+1)//2
    speed=3703+n%2
    cap=(RATE if n<74 else 6821)**2
    return dict(first=first,last=first+dx-1,dx=dx,de=DE[n-63],vmax=RATE if n<75 else 6821,
                start=speed,end=speed,advance=152 if dx==30 else 147,
                exitEnergy=cap,ceiling=cap,gain=D*(61-dx),repeats=1)


def locate(step):
    if type(step) is not int or not 2865<=step<=3200:
        raise ValueError('Expected an active N63..73 slot')
    return next((n,0) for n in range(63,74) if step<plan(n)['last'])


def cadence(n,repeat,step):
    a=plan(n,repeat)
    if locate(step)!=(n,repeat):
        raise ValueError('Step outside the active line')
    done=step-a['first']+1
    base=sum(DE[:n-63])+(a['de']*done+a['dx']-1)//a['dx']
    return dict(remaining=a['dx']-done,phase=(-done*a['de'])%a['dx'],entryRate=RATE,
                primary=a['dx'],rate=RATE,completed=RATE,delay=PERIOD,reserve=RATE**2,
                energy=RATE**2,horizon=(RATE**2-1)//D+1,braking=0,netE=189+base,lead=17)


def validate_slot(raw,n,left):
    a=plan(n)
    if (len(raw)!=65 or raw[:4]!=bytes((207,0,0,159))
            or struct.unpack_from('<IIII',raw,4)!=(a['dx'],0,0,a['de'])
            or struct.unpack_from('<IIIHHHHIB',raw,40)!=(a['exitEnergy'],a['gain'],D//2,
                a['vmax'],a['start'],a['end'],a['advance'],left,0)):
        raise ValueError('Different published slot',n)


def snapshot(args):
    if len(args)==1:
        raw=args[0].read_bytes()
    elif len(args)==6:
        found=[]
        def save(t,data):
            if t==AT:
                found.append(data)
        cut.observe(args,save)
        raw,=found
    else:
        raise ValueError('Expected the X2844 observation or the six simulation inputs')
    if len(raw)!=8736 or sha256(raw).hexdigest()!=cut.PINS[AT][-1]:
        raise ValueError('Different memory or registers after X2844')
    assert struct.unpack_from('<HBBB',raw,0x168b)==(cut.slot(62),27,16,29)
    mem=raw[:8704]
    xs=h.z.z.job.moves()
    assert sha256(b''.join(cut.descriptor(mem,n) for n in range(63,76))).hexdigest()==TABLE
    assert cut.slot(75)+40*65==cut.slot(74)+65 and cut.plan(62)['last']==2865
    for n in range(63,76):
        a=plan(n)
        validate_slot(cut.descriptor(mem,n),n,a['dx'])
        assert xs[n-14:n-12]==(a['first']-1373,a['last']-1372)
        if n<75:
            b=plan(n+1)
            assert b['first']==a['last']+1 and a['gain']==D*b['dx']
            assert a['exitEnergy']==min(a['vmax'],b['vmax'])**2
    assert cut.plan(63)==plan(63) and cut.plan(64)==plan(64)
    assert cut.cadence(63,0,2865)==cadence(63,0,2865)
    return mem


def initial(packet,step,size):
    n,repeat=locate(step)
    if type(size) is not int or not 3<=size<=40:
        raise ValueError('Missing successors or impossible occupancy')
    return cadence(n,repeat,step)|dict(packet=packet,n=n,repeat=repeat,step=step,mask=517,pending=0,
        drive='46240000000000000001000100',queue=[cut.slot(n),(n+5)%40,(n+5+size)%40,size])


def classify(k):
    n,_=locate(k-1)
    a=plan(n)
    end=k==a['last']
    m,_=locate(k)
    assert m==n+int(end)
    return (-a['de']*(k-a['first']))%a['dx']<a['de'],end


WINDOWS={98:(2880,2887),99:(2916,2922),100:(2950,2957),101:(2983,2989),102:(3018,3025),
         103:(3052,3058),104:(3088,3094),105:(3121,3127),106:(3155,3161)}
BASE=(2886,2917,2950,2988,3019,3090,3125,3156)
JOIN=(2987,3018)


def period(k):
    if type(k) is not int or not any(a<=k<b for a,b in WINDOWS.values()):
        raise ValueError('Expected an N98..106 step')
    return PERIOD


def name(k,distance):
    period(k)
    if type(distance) is not int or not 0<=distance<256:
        raise ValueError('Expected OCR0A distance')
    if k in JOIN:
        return 'join'
    return ('baseOld' if distance<2 else 'baseNew') if k in BASE else 'plain'


def trajectory(packet):
    if type(packet) is not int or packet not in WINDOWS:
        raise ValueError('Expected N98..106')
    first,stop=WINDOWS[packet]
    booked,joins=[],[]
    for k in range(first,stop):
        base,end=classify(k)
        if base:
            booked.append(k)
        if end:
            joins.append(k)
    assert booked==[k for k in BASE if first<=k<stop]
    assert joins==[k for k in JOIN if first<=k<stop]
    return dict(first=first,stop=stop,base=booked,joins=joins,period=PERIOD)


def bind(row):
    packet=row['packet']
    shape=trajectory(packet)
    expected=initial(packet,shape['first']-1,row['queue'][-1])
    if any(row[k]!=v for k,v in expected.items()):
        raise ValueError('Different queue, cadence or credit')
    n=row['n']
    validate_slot(bytes.fromhex(row['descriptorNow']),n,row['remaining'])
    for i,field in enumerate(('successor','following'),1):
        validate_slot(bytes.fromhex(row[field]),n+i,plan(n+i)['dx'])
    return shape


def synthetic(mem,packet,size):
    row=initial(packet,WINDOWS[packet][0]-1,size)
    n=row['n']
    return row|dict(descriptorNow=prior.active(mem,n,0,row['remaining']).hex(),
                    successor=cut.descriptor(mem,n+1).hex(),following=cut.descriptor(mem,n+2).hex())


def linked(root,archive,sources,mem,previous):
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    h.x.prior.division(op)
    groups={}
    for kind in h.NAMES:
        graph=h.restrict(g,kind,cuts)
        curve=h.level.measure(graph,op,cost,kind)|dict(minFull=prior.minimum(graph,op))
        assert curve==previous['paths'][kind]
        groups[kind]=graph,curve
    rows=[synthetic(mem,k,s) for k in WINDOWS for s in (3,29,40)]
    assert all(bind(row)==trajectory(row['packet']) for row in rows)
    # REPEATX checks the coupled AVR vectors, the two TOP branches, all
    # edge costs and the post-step descriptors. Supply the new line table.
    with patch.multiple(cut,plan=plan,locate=locate),patch.multiple(
            prior,WINDOWS=WINDOWS,BASE=BASE,JOIN=JOIN):
        prior.validate(img,mem,rows,groups,cost)
    return {k:q for k,(_,q) in groups.items()}


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    state,previous=[h.x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:2],strict=True)]
    assert previous['motion']==[prior.bind(row) for row in state['extra']]
    row=state['extra'][-1]
    assert row['at']==AT and row['memory']==cut.PINS[AT][-1]
    mem=snapshot(inputs[2:])
    assert cut.descriptor(mem,63).hex()==row['successor']
    assert cut.descriptor(mem,64).hex()==row['following']
    paths=linked(root,archive,sources,mem,previous)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,table=TABLE,at=AT,motion=[trajectory(k) for k in WINDOWS],
                cases=36*sum(b-a for a,b in WINDOWS.values()),paths=paths)


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXMOREX',json.dumps(run(*args),sort_keys=True))
