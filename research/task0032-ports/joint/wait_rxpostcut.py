"""X44 #2995. Anchor the foreground and scheduled vectors around B28152."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxrastercut as r, wait_rxpostfg as fg

C = r.C
POSTFG = '302a3482380e69a14145796c0b02e624c1946208e7dbb09d50e51041cea547cc'
PRIOR = fg.PINS['RASTERCUT']
# Completed X, first subsequent byte end, first subsequent Timer1, compare B and overflow.
CLOCKS = {
    66:(1539,5178333,5180364,5178074,5178010),
    67:(1572,5333686,5334720,5333722,5341850),
    68:(1608,5489333,5487977,5489370,5489306),
    69:(1638,5612255,5613299,5612250,5620378),
    70:(1666,5727510,5727019,5726938,5735066),
}


TIMES = {5177109:20,5319418:21,5331752:21,5486446:22,5610621:23,5724677:24}
DISPATCH = 5319418
STOP = 5727279
PINS = {
    5177109:(0xd3ec,8570,'6f32dab7ada2394d74681ba5283fd8ba415a3fbc54f33e2179bf4c94c3e9e53e'),
    5319418:(0x36304,8687,'d23484e4e8ae6abfd0dba3691238540705931bfc901a5d8881253fc2a138371a'),
    5331752:(0x1e69a,8606,'e68cd2c95d2b9e910af3e1c0001884a69304a15a5865df38c463364c8b14a0cc'),
    5486446:(0xf1bc,8682,'cc82113369461b171972adc63a8d10ac662331bd23deea16bdc3b6b4b6a60005'),
    5610621:(0x2a04e,8588,'95827804810390b14868af95801d0a4bbad22d15696e5e4a879ae001323486e7'),
    5724677:(0x343a0,8612,'234cedc3e1e46d958b9dd34cdeb93cff809b932d86046cf4c39272fd2cef4270'),
}


def sample(cpu,pc,n):
    row = r.snapshot(cpu,pc,n,cpu.reference)
    b = r.slot(n)
    live = cpu.mem[b:b+65]
    initial = cpu.reference[b:b+65]
    # The active descriptor now has more than one completed step.
    row['unchanged'] = live[:60]+live[64:]==initial[:60]+initial[64:]
    for v in (17,22,23):
        row['last'+str(v)] = [t-C for t in cpu.rows[v][-1][:3]]
    row['sticky'] = bool(cpu.sticky)
    row['txenabled'] = int(cpu.mem[0xc1])
    row['bed'] = fg.bed(cpu.mem)
    return row


def observe(args,times=TIMES,stop=STOP,read=sample):
    watch = r.j.cut.wake.state.x.win.watch
    stamps = {}
    class Capture(watch.Pause):
        def boundary(self,pc):
            t = self.cy-C
            if t in times:
                stamps[t] = read(self,pc,times[t])
            return super().boundary(pc)
    with patch.object(watch,'Pause',Capture),patch.object(r,'STOP',stop):
        head,rows = r.observe(args)
    return r.finish(head,rows),stamps


def state(row,pin,clock,n,packet,inputs):
    """Check the fixed path state, including steps already completed in this segment."""
    if tuple(row[key] for key in ('pc','sp','memory'))!=pin:
        raise ValueError('Different foreground observation')
    x,first,t,b,o = clock
    commands,tx,net,lead,size = inputs
    at,last = row['at'],row['last']
    reads = 68+22*(packet-15)
    p = r.grid.plan(n)
    done = x+1-p['first']
    if not p['stable'] or not 0<=done<p['dx']:
        raise ValueError('Step outside active descriptor')
    base = sum(r.grid.plan(i)['de'] for i in range(16,n))
    base += (done*p['de']+p['dx']-1)//p['dx']
    if net!=6+base+lead-2:
        raise ValueError('Different E pulse balance from N16')
    i = r.j.v.B+1+(b-r.j.v.BP)//r.j.v.poll.GRID
    assert fg.date(i)==b and at<min(t,first)
    assert row['last17'][0]==last<=row['last17'][1]<row['last17'][2]<at
    for v,previous in [(22,b-4096),(23,o-16384)]:
        event,start,end = row['last'+str(v)]
        assert previous==event<=start<end<at
    pos = x-1372
    expected = dict(n=n,nextT=t,top=t-last-1,nextB=b,nextO=o,sticky=False,
        received=reads,reads=reads,commands=commands,txenabled=tx,netE=net,lead=lead,pending=0,
        enabled=1,skip=False,irq=0,fifo=0,ticks=0,high=128,unused=0,tool=0x2a1,
        counter=(i-1)%391,braking=0,samples=0,drive='46240000000000000001000100',
        bed=dict(channel=1,target=0,request=0),temperature=[190.,210.],neutral=True,
        xyz=[pos,0,256],xy=[pos,0,pos,0],z=[256,256,0,0,0],unchanged=True,nextSame=True,
        queue=[r.slot(n),(n+5)%40,(n+5+size)%40,size],remaining=p['dx']-done,
        phase=(-p['de']*done)%p['dx'],reserve=p['exitEnergy'],horizon=(p['vmax']**2-1)//r.grid.DROP+1)
    for key,value in expected.items():
        if row[key]!=value:
            raise ValueError(f'Unexpected X{x} field {key}')
    return dict(step=x,packet=packet,firstByte=first,**row)


def inactive(row):
    pulse,off = row['compa']
    if not (row['mask']==0x205 and pulse[0]<=pulse[1] and pulse[1]+231==pulse[2]<off[0]<=off[1]
            and off[1]+145==off[2]<row['at'] and off[1]-pulse[1]>=2470):
        raise ValueError('Expected paired E pulse and completed COMPA disable')


def verify(row):
    at = row['at']
    if at not in TIMES:
        raise ValueError('Unknown foreground observation')
    n = TIMES[at]
    packet = n+46
    inputs = {20:(54,0x98,27,8),21:(55,0xb8,32,9),22:(55,0xb8,37,10),
              23:(57,0x98,41,10),24:(58,0xb8,45,11)}[n]
    clock = CLOCKS[packet]
    if at==DISPATCH:
        inputs = (54,0x98,32,9)
        clock = (1569,5333686,5320859,5321434,5325466)
        assert fg.BEGIN<at<fg.date(28348) and row['pc']==0x36304 and row['sp']==r.j.META[2]
    elif not row['last17'][-1]<at<=row['last17'][-1]+5:
        raise ValueError('Missing post-Timer1 opening')
    result = state(row,PINS[at],clock,n,packet,(*inputs,40))
    inactive(row)
    vmax = r.grid.plan(n)['vmax']
    if not (row['completed']==row['rate']==vmax and row['energy']==vmax**2
            and row['delay']==31999999//(2*vmax)+1 and min(clock[-2:])>at):
        raise ValueError('Not at scheduled cruise speed with B and O still ahead')
    return result


def line(record):
    return json.dumps(record,sort_keys=True)


def check_curve(proof,prior):
    # Direct replay returns a tuple. Reloading its pinned JSON yields a list.
    if proof['narrow']!=list(prior['curve']):
        raise ValueError('Different foreground curve')


def finish(prior,stamps,report):
    if not __debug__:
        raise ValueError('Enable assertions')
    if sha256(('WAIT_RXRASTERCUT '+line(prior)+'\n').encode()).hexdigest()!=PRIOR:
        raise ValueError('Different raster history')
    proof = fg.s.load('POSTFG',report.read_bytes(),POSTFG)
    assert proof['begin']==prior['through']+1==fg.BEGIN and proof['through']==fg.END
    check_curve(proof,prior)
    assert proof['posts']==[[28152,fg.BEGIN],[28348,fg.date(28348)]]
    assert set(stamps)==set(TIMES)
    head = verify(stamps[DISPATCH])
    cuts = [verify(stamps[at]) for at in TIMES if at!=DISPATCH]
    assert cuts[0]['at']<fg.BEGIN==cuts[0]['nextB']<cuts[0]['firstByte']<DISPATCH
    assert head['counter']==34 and head['at']<head['firstByte']==cuts[1]['firstByte']
    assert all(DISPATCH<row['at']<fg.date(28348) for row in cuts[1:])
    assert all(row['bed']==proof['bed'] for row in [head,*cuts])
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=PRIOR,foreground=POSTFG,curve=proof['narrow'],bedOff=proof['bedOff'],
                through=fg.END,nextFeature=fg.date(28348),nextTemperature=fg.date(28543),
                dispatcher=head,cuts=cuts)


if __name__=='__main__':
    report,*args = [Path(f).resolve() for f in sys.argv[1:]]
    prior,stamps = observe(args)
    print('WAIT_RXPOSTCUT',line(finish(prior,stamps,report)))
