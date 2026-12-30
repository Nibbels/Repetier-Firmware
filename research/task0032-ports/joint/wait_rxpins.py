"""X44 #2995. Fork at each Z_MAX and DIR decision after the last credited prefix."""
from contextlib import redirect_stdout
from collections import Counter
from hashlib import sha256
from io import StringIO
import json
from multiprocessing import get_context
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxphase as phase

x = phase.shift
START = x.START
PIVOT = None
SWITCH,DIR = 0x1fe80,0x311c2
SAMPLE = {SWITCH:0x100,DIR:0x109}
WIDTH = 5


class Choice(Exception):
    pass


class Pins(x.win.Decisions):
    z_choice = None
    z_prefix = ''
    z_early = None
    z_started = False

    def read(self,a):
        value = super().read(a)
        if self.z_started and a in (0x100,0x109) and self.irq and self.irq[-1][0]==17:
            assert self.z_choice in (0,1) and SAMPLE[self.pc-4]==a,(self.cy-START,hex(self.pc),a,self.z_choice,self.z_started)
            value = (value&~2)|(self.z_choice<<1)
            self.z_prefix += str(self.z_choice)
            self.z_choice = None
        return value

    def write(self,a,v):
        if self.z_started and a in (0x168b,0x168c,0x168f):
            assert not v
        super().write(a,v)

    def boundary(self,pc):
        if not self.z_started:
            if self.cy>=phase.CUT:
                row = phase.SEED[1]
                assert (self.cy,pc,self.t)==(row['cut'],row['pc'],phase.CUT)
                assert sha256(self.mem).hexdigest()==row['state']
                assert not self.irq and not any(self.mem[k] for k in (0x168b,0x168c,0x168f))
                self.z_started = True
        elif self.cy>START+phase.END:
            raise x.Finished
        if self.z_started and pc in SAMPLE and self.z_choice is None:
            assert self.pc==pc and not self.flag(7) and self.irq[-1][0]==17
            assert not self.skip and self.img.code[pc][1]=='lds'
            raise Choice
        act = super().boundary(pc)
        if act and self.pc==17*4 and self.rows[17][-1][0]==START+phase.F12:
            assert self.z_early is None and len(self.z_prefix)==12 and self.z_prefix[-1]=='1'
            assert len(self.reads)==59 and self.mem[0x66a]==self.mem[0x66b]<64
            assert [(a,v) for a,t,v in self.reads[4:]]==x.schedule(0)[:55]
            self.z_early = (self.rows[17][-1][1]-START-phase.F12,int(bool(self.mem[0xc1]&32)),pc)
        return act


def finish(u):
    assert not u.host and not u.fifo and not u.sent and not u.rows[21]
    assert u.z_started and u.z_choice is None and u.received[4:]==x.schedule(0)
    assert [(a,v) for a,t,v in u.reads[4:]]==u.received[4:]
    assert len(u.rx_windows)==u.rx_status_count==64 and not u.mem[0x629] and not u.mem[0xaa2]
    assert u.mem[0x626]==68 and bytes(u.mem[0x526:0x526+68])==b'G28\n'+x.LINE
    assert 1<=len(u.commands)<=3 and u.published[-1][0]==25472,(u.cy-START,u.commands,u.published[-1],u.rows[22][-2:],u.z_prefix,phase.END)
    assert (u.z_early is not None)==(u.z_prefix[11]=='1')
    ages = tuple(t-a for a,t,_ in u.reads[4:])
    assert min(ages)>=33 and max(ages)<=1279
    return u.z_prefix,u.z_early,ages


def walk(u,prefix=''):
    try:
        u.run(u.pc,100000)
    except Choice:
        pass
    except x.Finished:
        assert not prefix
        return [finish(u)]
    else:
        raise AssertionError('missing final cut')
    if prefix:
        u.z_choice = int(prefix[0])
        return walk(u,prefix[1:])
    alt = x.win.snapshot(u)
    u.z_choice,alt.z_choice = 0,1
    return walk(u)+walk(alt)


def worker(prefix):
    u = x.win.snapshot(PIVOT)
    with redirect_stdout(StringIO()):
        return walk(u,prefix)


def pivot(seed):
    u = x.win.snapshot(seed)
    u.__class__ = Pins
    u.start_decisions()
    with redirect_stdout(StringIO()):
        try:
            u.run(u.pc,100000)
        except Choice:
            assert u.pc==SWITCH and u.z_started and not u.z_prefix
            return u
    raise AssertionError('missing first Z check')


def validate(prefixes):
    # Every binary choice is independent. A proper prefix sorts before
    # every longer word with the same beginning.
    if not prefixes or any(not 12<=len(p)<=17 or set(p)-{'0','1'} for p in prefixes):
        raise ValueError('Bad decisions')
    if any(a>=b or b.startswith(a) for a,b in zip(prefixes,prefixes[1:])):
        raise ValueError('Repeated path, unvisited choice or changed order')
    if sum(1<<(17-len(p)) for p in prefixes)!=1<<17:
        raise ValueError('Incomplete binary tree')


def summary(rows):
    validate([path for path,_,_ in rows])
    profiles = Counter(len(path) for path,_,_ in rows)
    cuts = {}
    digest = sha256()
    for path,cut,ages in rows:
        assert len(ages)==64 and min(ages)>=33 and max(ages)<=1279
        if path[11]=='1':
            assert cut is not None and cuts.setdefault(path[:11],cut)==cut
        else:
            assert cut is None
        digest.update((json.dumps([path,cut,ages],separators=(',',':'))+'\n').encode())
    assert len(cuts)==2048 and profiles=={15:8192,16:32768,17:32768}
    assert all(d>=0 and active in (0,1) for d,active,pc in cuts.values())
    cost = max(d+61*active for d,active,pc in cuts.values())
    enabled = sum(active for d,active,pc in cuts.values())
    assert cost==62 and enabled==24
    peaks = list(map(max,zip(*(ages for path,cut,ages in rows),strict=True)))
    return dict(paths=len(rows),lengths=dict(profiles),reads=len(rows)*64,
                firstMax=peaks.index(max(peaks))+1,maxAge=max(peaks),peaks=peaks,
                splitPrefixes=len(cuts),txEnabled=enabled,cutCost=cost,sha256=digest.hexdigest(),
                conditional=True,serverProof=False,releaseProof=False,physicalAcceptance=False)


def sweep(seed,out,jobs):
    global PIVOT
    PIVOT = pivot(seed)
    baseline = x.reference(out)[0][4:]
    prefixes = [format(i,f'0{WIDTH}b') for i in range(1<<WIDTH)]
    rows = []
    with get_context('fork').Pool(jobs) as pool:
        for group in pool.imap(worker,prefixes):
            rows.extend(group)
    assert rows[-1][0]=='1'*17 and rows[-1][-1]==tuple(t-a for a,t,v in baseline)
    assert rows[:36]==worker('0'*11) and rows[-36:]==worker('1'*11)
    assert sha256(PIVOT.mem).digest()==sha256(pivot(seed).mem).digest()
    return summary(rows)


def run(source,previous,loader,objdump,root,archive,out,jobs,observe=None):
    if not __debug__ or type(jobs) is not int or not 1<=jobs<=1<<WIDTH:
        raise ValueError('Use active assertions and 1..32 workers')
    reports = []
    class Fork(x.win.watch.Pause):
        def boundary(self,pc):
            if self.cy==x.MARK:
                assert pc==self.pc==self.at_loop==0x36304 and self.idx==1
                assert not self.irq and len(self.commands)==1 and len(self.reads)==4
                phase.stop.snapshot(bytes(self.mem))
                if observe is not None:
                    observe(self)
                reports.append(sweep(self,out,jobs))
                raise x.Finished
            return super().boundary(pc)
    try:
        x.win.simulate(source,previous,loader,objdump,root,archive,None,Fork)
    except x.Finished:
        result, = reports
        return result
    raise AssertionError('missing G28 cut')


if __name__=='__main__':
    parser = x.win.arguments()
    parser.add_argument('--jobs',type=int,default=4)
    print('WAIT_RXPINS',json.dumps(dict(run(**vars(parser.parse_args())),build=2995),sort_keys=True))
