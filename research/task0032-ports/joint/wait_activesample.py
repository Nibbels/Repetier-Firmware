"""Extra Timer1, transport and poll observations in the X44 V2 reference."""
from bisect import bisect_left
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_visits as visits, wait_activeoffer as offer, wait_activebudget as budget

watch = visits.watch
Z = frozenset((0x31128,0x31008,0xe802,0xe83c,0xe854,0xe858,0xe862))
FG = frozenset((0xf556,0xf55e,0xf5e4,0xf5b2,0xf6ee,0x2a076,0x2b09a,0x2b796,
                0x1f166,0x2ba12,0xefce,0x7110,0x711a,0x27812,0xd3de,0xd498,0x36e62))


class Sample(visits.Visits):
    def __init__(self,*args,**kw):
        self.zrows,self.frows = [],[]
        super().__init__(*args,**kw)

    def boundary(self,pc):
        if pc in Z and self.sent:
            z = (self.cy,pc,self.cy-self.t1epoch,self.t-self.cy,self.get(0x208,4,True),
                 self.mem[0x20d],self.get(0x46a,4,True),self.get(0x46e,4,True),
                 int.from_bytes(self.r[12:16],'little'),self.pair(24),self.flag(7),self.skip)
        act = super().boundary(pc)
        if pc in Z and self.sent:
            self.zrows.append((*z,self.pc//4 if act else 0))
        if not act and pc in FG:
            self.frows.append((self.cy,pc,self.flag(7),self.mem[0xc1],self.mem[0x66a],self.mem[0x66b],
                               self.mem[0x720],self.mem[0x629],self.mem[0x523],self.mem[0x4f0],
                               self.mem[0x626],self.mem[0x627],self.mem[0x724]))
        return act

    def record(self,bank):
        data = super().record(bank)
        with self.side.with_suffix('.timing').open('x') as out:
            out.write(json.dumps([self.zrows,self.frows],separators=(',',':'))+'\n')
        return data


def deadline(row,tail):
    t,pc,c,old,age,level,target,current,d,reg,enabled,skip,vector = row
    if pc!=0xe802 or not enabled or skip or target!=current or d<3000:
        raise ValueError('Different return class')
    if [v[1] for v in tail]!=[0xe83c,0xe854,0xe858,0xe862]:
        raise ValueError('Missing commit or intervening Z probe')
    probe,store,flag1,flag2 = tail
    if not all(x[6:8]==row[6:8] and x[2]-c==x[0]-t and not any(x[-3:]) for x in tail):
        raise ValueError('Unstable masked return')
    if not t<probe[0]<store[0]<flag1[0]<flag2[0] or old<=store[0]-t:
        raise ValueError('Bad old compare')
    nominal = d if d<65280 else 32768
    top = max(nominal,probe[2]+128)
    due = top+1-c
    if top>65535 or store[9]!=top or any(x[3]<=0 or x[0]+x[3]!=t+due for x in tail[2:]):
        raise ValueError('Bad committed compare')
    return due,top>nominal


def steps(data,zrows,visits,offers):
    pulses = offer.active
    timers = data['rows']['17']
    times = [r[1] for r in timers]
    x = pulses.pulses(data,times,timers)
    eligible = {r[0]:r for r in visits if r[1]==0xe802 and pulses.visits.selected(r)}
    enabled = {r['t']:r for r in offers}
    results = []
    for j,row in enumerate(zrows):
        t,pc,c,old,age,level,target,current,d,reg,on,skip,vector = row
        if pc!=0xe802 or not on or skip:
            continue
        v = eligible.pop(t)
        assert v[-1]==vector and v[3:5]==[on,skip]
        i = pulses.owner(t,times,timers)
        if i not in x or x[i][-1]:
            continue
        n,k,rise,_ = x[i]
        assert rise<t and v[9] and v[10] and bool(v[5]&32)==(t in enabled)
        a = j+1
        if vector:
            # One mandatory instruction after RETI. Do not count this CLI twice.
            assert zrows[a][1]==pc and not zrows[a][-1] and zrows[a][-2]
            a += 1
        due,clamp = deadline(row,zrows[a:a+4])
        assert t+due==timers[i+1][0]<=times[i+1]
        offer_row = enabled.pop(t,None)
        assert not offer_row or (offer_row['due'],offer_row['gap'])==(due,times[i+1]-t)
        results.append((due,times[i+1]-t,offer_row and offer_row['result'],clamp,c,d,n,k,target))
    assert not eligible and not enabled and len(results)==6430
    early = [r for r in results if r[0]<1247]
    near = [r for r in results if r[2] and r[1]<1532]
    assert all(r[2]=='busy' for r in near) and all(not r[3] for r in results)
    return dict(count=len(results),nonzero=sum(r[-1]!=0 for r in results),clamped=sum(r[3] for r in results),
                early=len(early),armed=len(offers),won=sum(r[2]=="tx" for r in results),
                armedEarly=sum(bool(r[2]) for r in early),armedNear=len(near),
                nearDue=sum(bool(r[2]) and r[0]<1532 for r in results),first=min(results,key=lambda r:r[0]))


def foreground(data,fg):
    times = budget.own({int(k):v for k,v in data['rows'].items()},data['nested'])
    starts = sorted(times)
    def segment(t,u):
        s = starts[bisect_left(starts,t):bisect_left(starts,u)]
        return (u-t,max((times[x] for x in s),default=0),budget.carry(s,3001)[0] if s else 0)
    def describe(parts):
        if not parts:
            raise ValueError('Missing samples')
        return dict(count=len(parts),maxSpan=max(x for x,y,z in parts),
                    maxOwn=max(y for x,y,z in parts),large=sum(y>1716 for x,y,z in parts),
                    excessCarry=sum(z>2 for x,y,z in parts))
    def select(pcs):
        return [r for r in fg if r[1] in pcs]
    checks = select({0x7110})
    assert checks and all(r[8]==0 and r[7]&127==0 and r[6]==0 for r in checks)
    assert not select({0x711a,0x27812,0xf5b2,0x2a076,0x2b09a})
    probes = select({0xf556,0xf55e,0xf5e4})
    heads = []
    for j in range(0,len(probes),3):
        start,a,b = probes[j:j+3]
        assert [x[1] for x in (start,a,b)]==[0xf556,0xf55e,0xf5e4]
        if b[10]!=b[11]:
            heads.append(segment(start[0],(a if a[10]!=a[11] else b)[0]))
    poll = select({0x2b796,0x1f166,0x2ba12,0xefce})
    sweeps = []
    for j in range(0,len(poll),5):
        seq = poll[j:j+5]
        assert [x[1] for x in seq]==[0x2b796,0x1f166,0x1f166,0x2ba12,0xefce]
        assert all(r[2] for r in seq[:3])
        sweeps.append(segment(seq[0][0],seq[-2][0]))
    return dict(checks=len(checks),positive=describe(heads),sweeps=describe(sweeps),
                queued=sum(a[4]!=a[5] for a in poll[::5]),wait=[a[0] for a in select({0xf6ee})])


def analyze(root,ms,pin):
    prefix = Path(root)/f'pause-{ms}'
    data = offer.actual.load(prefix.with_suffix('.json'),offer.actual.PINS[ms][0])
    obs = offer.actual.load(prefix.with_suffix('.obs'),offer.actual.PINS[ms][1])
    rows = visits.checked(root,ms)[1]
    zrows,fg = offer.actual.load(prefix.with_suffix('.timing'),pin)
    return dict(steps=steps(data,zrows,rows,offer.events(data,rows,obs)[0]),fg=foreground(data,fg))


PINS = {
    0:'8e4c5700aa91cbe49f44debda154f646b9d5d3521acc020903c9ef7a2eee46a2',
    200:'93c18df4e23a4cad1297d151ae382f5b8f562c11e5371a1ff22d782c763d9fbd',
    275:'aa4d09aca2caf334bee134f002d5c68bb3d323bbf999c41396c3460b61374ac9',
    500:'84c041b30ce2acb0d11e55ae9c476157716756fe73c5ab14239b4217dd771d98',
}


def run(root):
    if not __debug__ or PINS.keys()!=offer.actual.PINS.keys():
        raise ValueError('All four histories and active assertions required')
    rows = {ms:analyze(root,ms,pin) for ms,pin in PINS.items()}
    return dict(observed=rows,runHistory=False,physicalAcceptance=False,unconditionalPairReduction=0)


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='check':
        print(json.dumps(run(sys.argv[2]),sort_keys=True,separators=(',',':')))
        raise SystemExit
    mode = sys.argv[1]
    if mode not in map(str,watch.DELAYS):
        raise SystemExit('Pass the pause in ms and paths from wait_observe.py')
    with patch.object(watch,'Observed',Sample):
        watch.run(mode,*(Path(n).resolve(strict=True) for n in sys.argv[2:]))
