"""X44 #2995. Account for the clock samples actually compared by the receiver."""
from bisect import bisect_right
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_actual as actual, wait_visits as visits

BUSY,IDLE,UPDATE = visits.BUSY,visits.IDLE,visits.UPDATE
MASK = 0xffffffff
# From the first protected LDS of millis (8b58) to f440 / f572.
# LDS x4, OUT, RET, MOVW x2. Then SBIW/BREQ or LDS x2/CPSE/LDS/CPSE.
CUTS = {BUSY:(9,14,15,16,18,19),IDLE:(9,14,15,16,18,20,22,24,26)}
OWN = {pc:cuts[-1] for pc,cuts in CUTS.items()}


def conditions(now,data,busy,length,resend):
    """The queue count is not in this log. Test the necessary wait age."""
    if any(type(t) is not int or t<0 or t>MASK for t in (now,data,busy,length,resend)):
        raise ValueError('Bad clock or frame state')
    if length>96 or resend>255:
        raise ValueError('Bad RX state')
    idle,age = (now-data)&MASK,(now-busy)&MASK
    timeout = bool(length or resend<128) and idle>200
    return timeout,not timeout and idle>1000,age>=2000


class Clock:
    def __init__(self,rows):
        # Charge a nested ISR only as part of its enclosing Timer1.
        self.intervals,self.ends,self.ticks = [],[],[]
        for start,end,v in sorted((p[1],p[-1],int(v)) for v,rs in rows.items() for p in rs):
            assert 0<start<end
            if v==23:
                assert end-start==80+5*(len(self.ticks)*3%125>=122)
                self.ticks.append(end)
            if self.ends and start<self.ends[-1]:
                a,b,parent = self.intervals[-1]
                assert parent==17 and v!=17 and a<start<end<b and nested_end<=start
                nested_end = end
            else:
                self.intervals.append((start,end,v))
                self.ends.append(end)
                nested_end = start

    def millis(self,t):
        return (128*bisect_right(self.ticks,t)//125)&MASK

    def snapshot(self,t,pc):
        # An actually executed comparison cannot lie inside any service.
        i = bisect_right(self.ends,t)
        assert i==len(self.intervals) or t<self.intervals[i][0]
        s = t-OWN[pc]
        while i and self.ends[i-1]>s:
            i -= 1
            a,b,_ = self.intervals[i]
            assert b-s in CUTS[pc]
            s -= b-a
        # The CLI immediately before 8b58 and the four loads are indivisible.
        assert s>0 and (not i or self.ends[i-1]<=s-1)
        return s,self.millis(s)


def verify(clock,decisions):
    """Validate successful executions, including the final busy timestamp store."""
    assert decisions
    busy = decisions[0][4]
    previous,stamp,data = -1,0,0
    due,updates,interrupted,late = None,[],0,0
    for row in decisions:
        t,pc,now,received,signal,length,resend,y = row
        assert t>previous and pc in (IDLE,BUSY,UPDATE)
        assert signal==busy and resend==255 and data<=received<=now and stamp<=now
        timeout,wait,ready = conditions(now,received,signal,length,resend)
        if due is not None:
            # r28:r29 were decremented during the Calibrating comparison.
            assert pc==UPDATE and y==0xfffd and row[2:7]==due[2:7]
            updates.append((due,row))
            busy,due = now,None
        else:
            assert pc in OWN
            sample,reading = clock.snapshot(t,pc)
            assert previous<sample and reading==now
            interrupted += t-sample>OWN[pc]
            late += reading!=clock.millis(t)
            if pc==IDLE:
                assert not timeout and not wait
            else:
                assert y==1
                if ready:
                    due = row
        previous,stamp,data = t,now,received
    assert due is None
    return updates,interrupted,late


def summary(rows):
    idle = [r for r in rows if r[1]==IDLE]
    partial = [r for r in idle if r[5]]
    def age(row):
        return row[2]-row[3]
    return dict(busy=sum(r[1]==BUSY for r in rows),idle=len(idle),partial=len(partial),
                maxIdle=max(map(age,idle),default=None),maxPartial=max(map(age,partial),default=None),
                over200=sum(age(r)>200 for r in idle))


def windows(pub,decisions):
    """Infer the readFrame sample T at admission from the first check after each ACK."""
    checks = [r for r in decisions if r[1] in OWN]
    times = [r[0] for r in checks]
    lo,stamp = {},{}
    for n in actual.notices.LINES:
        i = bisect_right(times,pub[n])
        assert 0<i<len(times) and times[i-1]<pub[n]<times[i]<pub[n+1]
        # An idle test during the admitting visit uses exactly its entry clock.
        lo[n] = checks[i-1][2]
        # At the first check after n a new productive visit would imply a
        # partial frame or the next ACK. An idle reset requires an IDLE check.
        row = checks[i]
        assert row[1]==BUSY and row[5]==0 and row[6]==255
        stamp[n] = row[3]
        assert lo[n]<=stamp[n]<=row[2]
    def bound(width):
        gaps = {n:stamp[n+width]-stamp[n] for n in stamp if n+width in stamp}
        start = max(gaps,key=gaps.get)
        upper = max(stamp[n+width]-lo[n] for n in gaps)
        assert 0<=min(gaps.values())<=gaps[start]<=upper
        return dict(first=start,last=start+width,ms=gaps[start],upper=upper)
    return dict(adjacent=bound(1),five=bound(5),before=stamp[237],after=stamp[238])


def analyze(d,obs,decisions):
    pub,_,extra = actual.replies(d,obs)
    clock = Clock(d['rows'])
    [(due,update)],interrupted,late = verify(clock,decisions)
    bounds = windows(pub,decisions)
    assert bounds['adjacent']['upper']<=1000 and bounds['five']['upper']<2000
    assert all(r[5]==0 for r in decisions)
    assert pub[78]<due[0]<update[0]<pub[79]
    assert extra[79].encode()==actual.notices.room.NOTICE
    writes = [r for r in obs if pub[78]<r[0]<pub[79] and r[2]==actual.HEAD]
    assert len(writes)==18 and all(due[0]<r[0]<update[0] and r[1]==actual.SINGLE for r in writes)
    active = [r for r in decisions if pub[15]<r[0]<pub[269]]
    before = [r for r in active if r[1]==BUSY and r[0]<due[0]]
    after = [r for r in active if r[1]==BUSY and r[0]>update[0]]
    assert before and after and after[0][4]==due[2]
    first = d['packets'][238-15][1]+640
    assert first==d['before']+d['ms']*16000+640
    pause = [r for r in active if pub[237]<r[0]<pub[238]]
    empty = [r for r in pause if r[1]==IDLE and r[0]<first]
    assert empty==[r for r in active if r[1]==IDLE]
    assert all(r[3]==bounds['before'] for r in empty)
    assert bool(empty)==bool(d['ms'])
    return dict(whole=summary(decisions),active=summary(active),interrupted=interrupted,
                stale=late,bounds=bounds,
                busy=dict(compare=due[0],update=update[0],sample=due[2],previous=due[4],
                          previousCheck=before[-1][2],followingCheck=after[0][2],
                          firstByte=writes[0][0],lastByte=writes[-1][0]),
                pause=summary(pause),emptyBeforeFirst=len(empty))


def run(root):
    if not __debug__:
        raise ValueError('Active assertions required')
    root = Path(root).resolve()
    cases = {}
    for status in actual.run(root)['runs']:
        ms = status['ms']
        decisions,_ = visits.checked(root,ms)
        d,obs = (actual.load(root/f'pause-{ms}.{ext}',pin)
                 for ext,pin in zip(('json','obs'),actual.PINS[ms],strict=True))
        assert d['ms']==ms
        cases[ms] = analyze(d,obs,decisions)
        event = cases[ms]['busy']
        assert [event['firstByte'],event['lastByte']]==status['busy'][:2]
    assert all(r['busy']==cases[0]['busy'] for r in cases.values())
    assert [r['bounds']['adjacent']['ms'] for r in cases.values()]==[34,176,251,476]
    assert [r['bounds']['five']['ms'] for r in cases.values()]==[94,202,280,502]
    return dict(cases=cases,build=2995,runHistory=True,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
