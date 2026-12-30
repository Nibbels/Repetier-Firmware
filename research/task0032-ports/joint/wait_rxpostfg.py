"""X44 #2995. Thermal foreground and zero bed request across B28152."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxbrakefg as fg, wait_rxrasterspan as previous

s,date,j = previous.s,fg.cut.date,previous.z.j
BEGIN,END = date(28152),date(28543)-1
DIRECT = 'c6bb2f670be6d56d1ecd664d63add9e4d152c398c6f4e4899c78c782ac35eeab'
PINS = {
    'BRAKEFG':'7f235e2763b5fd4a378b4f04a2b651d1d657648cfcc30222531cd2eb696747ff',
    'JOINCUT':previous.tail.PINS['JOINCUT'],
    'RASTERCUT':previous.PINS['RASTERCUT'],
    'RASTERSPAN':'7288d5c78cf89fb2ad033b9eb7220e2daf9e29bf8d03214a78c85a8ccdd64266',
}


def pressure(start,last):
    """Count from the idle dispatcher, never from a partially consumed tick."""
    if (type(last) is not int or not BEGIN<=last<127771904-fg.v.C
            or start['feature'] or start['unused'] or start['high']!=128
            or type(start['samples']) is not int or not 0<=start['samples']<=2
            or not date(27961)<=start['at']<date(27962)):
        raise ValueError('Unbound input to feature accounting')
    final = 27961+(last-date(27961))//fg.v.poll.GRID
    assert date(final)<=last<date(final+1)
    events = [i for i in range(27962,final+1) if i%fg.v.tick.EVERY in (0,196)]
    if len(events)+start['samples']>=3:
        raise ValueError('Possible third pressure sample')
    return events


def bed(mem):
    if (len(mem)!=8704 or mem[0x358]!=1 or mem[0x362:0x366]!=bytes(4) or mem[0x7ed]):
        raise ValueError('Expected bed channel one, target zero and requested duty zero')
    return dict(channel=mem[0x358],target=0,request=mem[0x7ed])


def initial(args):
    if len(args)==2:
        mem,regs = [p.read_bytes() for p in args]
        j.sample(j.META,mem,regs)
        return bed(mem)
    if len(args)!=6:
        raise ValueError('Expected N16 memory and registers or all six simulation inputs')
    seen = []
    check = j.sample
    def capture(meta,mem,regs):
        row = check(meta,mem,regs)
        seen.append(bed(mem))
        return row
    with patch.object(j,'sample',capture):
        j.observe(args)
    row, = seen
    return row


def profile(raw):
    if sha256(raw).hexdigest()!=DIRECT or not raw.startswith(b'WAIT_ACTIVEDIRECT '):
        raise ValueError('Expected checked profile including LF')
    result = json.loads(raw.split(b' ',1)[1])
    row = result['profile']
    assert row['bedZero'] and row['machineCodes']==[104,105,110,114,400]
    assert row['v2Packets']==259 and result['releaseProof'] is False
    return row


def run(direct,*args):
    if not __debug__:
        raise ValueError('Assertions required')
    model,head,cuts,prior = [s.load(k,f.read_bytes(),pin)
            for (k,pin),f in zip(PINS.items(),args[:4],strict=True)]
    assert cuts['prior']==PINS['JOINCUT'] and head['previous']==27961 and head['off']
    assert head['through']==cuts['through']==BEGIN-1 and prior['nextB']==BEGIN
    assert prior['observed']==[1122,5046748,BEGIN+259]
    assert head['cut']['samples']==0 and model['eInhibit']==0
    assert model['posts']==[27566,27761] and fg.v.tick.EVERY==391
    events = pressure(head['cut'],END)
    assert events==[28152,28348] and 28543%391==0
    assert tuple(head['curve'])==fg.prior.CURVE
    curves = {k:[p for p,_ in model[k]] for k in ('thermal','bedOff')}
    assert tuple(curves['thermal'])==fg.THERMAL and tuple(curves['bedOff'])==fg.front.CURVES['bedOff']
    assert all(t<=b<=h for t,b,h in zip(head['curve'],curves['bedOff'],curves['thermal'],strict=True))
    for cut in cuts['cuts']:
        assert cut['at']<BEGIN and not cut['samples'] and not cut['ticks']
        assert cut['drive'].endswith('00') and cut['unused']==0 and cut['high']==128
    assert profile(direct.read_bytes())['bedZero'] and head['cut']['memory']==j.PIN
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                begin=BEGIN,through=END,posts=[[i,date(i)] for i in events],eInhibit=0,
                narrow=head['curve'],arbitraryExtra=6,bed=initial(args[4:]),**curves)


if __name__=='__main__':
    print('WAIT_RXPOSTFG',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
