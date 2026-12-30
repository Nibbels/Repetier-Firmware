"""X44 #2995. Joint cost of the old idle interval and a following continuation."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxorigin as origin, wait_rxfeed as feed, wait_rxpublish as publish

t = origin.t
b,S,F11 = t.b,origin.S,origin.F11
FG = feed.CURVE
PINS = {
    'seal':'3f26d867bf4540a3825ac55914dec7e9be0689e46a43bb6cff51511b5c804a93',
    'publish':'26b782daf6d2b3ae759fb659b62440a095588707426f2768071d775f4b2ae8a8',
    'stop':'23854b0c983a816ff825fc19809274a6e269b355c1c978cd1969699c6f541583',
    'feed':'51101855d6569cb7d0fb137b0c2f6c7397e8fefe396720f2463919b636bcd479',
    'origin':'7c7b2fef1671566f0f5b4156b4501ddef5398ad6b2ad2202d84090a0276ca08a',
}
EARLY = [31,32,37,38,43,44,45,50,51]


def first_bytes():
    """Only idle can precede another idle. Reuse the earlier grid in that case."""
    assert FG[:3]==(208,210,212)
    original = b.poll.calendar
    def calendar(i):
        table = original(i)
        for row in table['b']:
            price = publish.QUIET[row['n']-publish.FIRST]
            assert price<=row['quiet']
            row['quiet'] = price
        return table
    idle,retry,retire = [],[],[]
    with patch.object(b.poll,'calendar',calendar):
        for pos in EARLY:
            k = pos-1
            assert k*t.STEP+t.LIMIT<origin.FIRST
            jobs = t.carry.flags(k,1,True)
            m = len(jobs)
            assert m<=2
            # Start at the byte even with an older Timer0 and pay its full cost.
            base = 73+sum(price for _,price in jobs)+t.READ
            idle.append(t.first(k,FG))
            retry.append(base+max(b.OLD[m],296+FG[m]+b.FRESH[m]))
            retire.append(base+max(b.OLD[m],558+FG[m]))
    assert idle==[1271,797,717,717,786,1257,1163,1248,786]
    assert max(retry)==1168 and max(retire)==1226
    return dict(idle=idle,retry=max(retry),retire=max(retire))


def before_idle():
    """Previous B finished before F11. The early Z test still precedes FIRST."""
    f = F11-t.PERIOD
    calendar = b.poll.calendar(57)
    assert [r['flag'] for r in calendar['b'][-3:]]==[28049,32145,36241]
    assert [r['flag'] for r in calendar['o'][-2:]]==[19793,36177]
    assert f-28049>t.wall()['lookback']
    cut = FG[0]+6
    last = f+517+cut+11*t.RX
    assert last<32145
    reti = f+1118+cut+11*t.RX
    done = max(32145,reti)+cut+t.RX+publish.QUIET[7]
    assert (last,reti,done)==(31631,32232,32867) and done<F11
    probe = F11+451+cut+6*t.RX
    assert probe+4<origin.FIRST
    return dict(last=last,reti=reti,done=done,probe=probe)


def serial(start,intervals):
    """Previous receptions overlap by at most 49 after UDR. TX writes at +42."""
    if (start,intervals) not in ((F11,2),(origin.FIRST+1,1)):
        raise ValueError('Unexpected cut')
    first = start-t.LIMIT-(t.RX-t.READ)
    rx = sum(first<=end<S for end in b.poll.ENDS)
    tx = 2+(S-1-(start-74))//640
    empty = 2*intervals
    return rx,tx,empty


def second_byte():
    assert t.carry.flags(56,2,True)==[(337,80),(401,517)]
    assert (S,t.STEP,t.RX,t.READ,b.FRESH[0])==(35840,640,82,33,202)
    other = 80+publish.QUIET[8]+t.RX+t.READ
    assert other==688
    # h=3, with both Timer0 services and the first RX in the old Timer1.
    long_wait = S+73+925+FG[0]+other
    common = 1153+6+FG[1]+b.FRESH[0]+other
    def charge(start,n):
        rx,tx,empty = serial(start,n)
        return t.RX*rx+74*tx+61*empty
    natural = origin.floors()+common+charge(origin.FIRST+1,1)
    guarded = F11+937+133+6+FG[0]+common+charge(F11,2)
    assert (long_wait,natural,guarded)==(37734,37715,37722)
    deadline = S+t.STEP+t.LIMIT
    assert max(long_wait,natural,guarded)<=deadline==37759
    return dict(long=long_wait,natural=natural,guarded=guarded,deadline=deadline,
                maxAgeThree=max(long_wait,natural,guarded)-S-t.STEP)


def accept(key,line):
    label = ('WAIT_RX'+key.upper()+' ').encode()
    if key not in PINS or not line.startswith(label) or sha256(line).hexdigest()!=PINS[key]:
        raise ValueError('Unexpected '+key+' report')
    return json.loads(line[len(label):])


def summarize(rows):
    if set(rows)!=set(PINS) or not all(row.get('conditional') is True
            and row.get('releaseProof') is False for row in rows.values()):
        raise ValueError('Missing report or changed scope')
    old,pub,stop,fg,path = (rows[k] for k in PINS)
    assert old['second']==[58] and old['needsDisplacements']==3 and old['needsDueCorrection']
    assert old['first']==EARLY+[56,57,58,63,64] and old['needsOldResume']
    assert pub['quiet']==list(publish.QUIET) and pub['publication'][-1]==493
    assert stop['feature']==0 and stop['maxCounter']==58 and stop['through']==114638895+41599
    assert tuple(k for k,_ in fg['noFeature'])==FG
    assert path['idle']==F11 and path['unclampedBy']==origin.floors()
    assert (path['probe'],path['guard'],path['serial'])==(937,133,[61,74,640])
    return dict(build=2995,early=first_bytes(),prior=before_idle(),pair=second_byte(),
                first=old['first'][len(EARLY):],second=[],conditional=True,
                earlierRxLossExcluded=False,serverProof=False,releaseProof=False,physicalAcceptance=False)


def run(root,archive,firmware,traces,extra,jobs=1):
    if not __debug__ or type(jobs) is not int or not 1<=jobs<=5:
        raise ValueError('Use assertions and one to five jobs')
    common = root,archive
    def one(name):
        args = (*common,traces)
        if name=='origin':
            args = common
        if name=='seal':
            args = (*common,firmware,traces,extra)
        script = Path(__file__).resolve().with_name('wait_rx'+name+'.py')
        p = subprocess.run([sys.executable,'-B',script,*args],stdout=subprocess.PIPE,check=True)
        return accept(name,p.stdout.splitlines(keepends=True)[-1])
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return summarize(dict(zip(PINS,pool.map(one,PINS),strict=True)))


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    for key in ('root','archive','firmware','traces','extra'):
        parser.add_argument(key,type=Path)
    parser.add_argument('--jobs',type=int,choices=range(1,6),default=1)
    print('WAIT_RXPAIR',json.dumps(run(**vars(parser.parse_args())),sort_keys=True))
