"""X44 #2995. B30889 through the clock before B31280, including an unpaired overflow."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnexttailgrid as old

base,t,v,lease,post,core = old.base,old.t,old.v,old.lease,old.post,old.core


def checked(base,at,until,word):
    """Allow a later OCR to wrap while the counter stays in this epoch."""
    a,b = [(x-base)//lease.prior.DIV for x in (at,until)]
    target = lease.lift(a,word)
    guard = base+(target-4)*lease.prior.DIV
    # At every possible renewal counter c in [a,b], target <= c+TOP.
    # An OCR that wraps still denotes that next equality. No counter
    # wrap (and hence no new TOV3) is admitted in the interval itself.
    if not (0<a<b<lease.MOD and 5<=target-b<=target-a<=lease.prior.TOP
            and target<=a+lease.prior.TOP<=b+lease.prior.TOP<2*lease.MOD and guard>until):
        raise ValueError('Uncovered Timer3 or Timer5 deadline')
    return dict(target=word,guard=guard,remaining=[target-a,target-b],nextWrap=base+t.poll.T3)


def extend(cut,guards,at,until,begin,previous):
    if (type(until) is not int or type(at) is not int or cut['through']!=guards['through']
            or guards['through']!=previous+t.B_MAX or not cut['at']<at<begin or until<guards['through']):
        raise ValueError('Different Timer3 or Timer5 horizon')
    updated = {}
    for key in ('timer3','timer5'):
        base = cut[key]['nextWrap']-t.poll.T3
        word = guards[key]['target']
        original = checked(base,at,guards['through'],word)
        if (checked(base,cut['at'],cut['through'],cut[key]['target'])!=cut[key]
                or original['guard']<cut[key]['guard'] or cut[key]['guard']<=at
                or any(guards[key][k]!=value for k,value in original.items())):
            raise ValueError('Invalid guard in previous interval')
        updated[key] = checked(base,at,until,word)
    return dict(at=at,through=until,**updated)


@dataclass(frozen=True)
class Block:
    """One full 391-tick interval with a shared left edge and complete RX windows."""
    previous: object
    begin: int
    times: tuple
    packet: int
    samples: tuple
    measured: tuple

    @property
    def end(self):
        return self.previous.END+391*t.poll.GRID

    @property
    def last(self):
        return self.previous.LAST+391

    @property
    def first(self):
        return self.previous.LAST//4*4

    def table(self):
        lo = 8351+(self.first-30888)//4
        return core.dates(self.first,self.last,lo,lo+(self.last+1-self.first)//4)

    def calendar(self,begin=None,end=None):
        """Inclusive flag dates. Account separately for services pending at begin."""
        a = self.begin if begin is None else begin
        b = self.end if end is None else end
        if type(a) is not int or type(b) is not int or not self.begin<=a<=b<=self.end:
            raise ValueError('Outside the Timer0 calendar')
        return tuple([r for r in seq if a<=r[1]<=b] for seq in self.table())

    def pairs(self):
        b,o = self.calendar()
        rows = core.join(b,o)
        if (self.last+1)%4==0:
            assert o[-1][1]+64==self.end+1 and len(rows)==len(o)-1
        else:
            assert len(rows)==len(o)
        return rows

    def coverage(self):
        b,o = self.calendar()
        core.seam(self.previous,b,o,self.begin,self.end)
        assert [row[:2] for row in b if row[0]%391 in (0,196)]==[
            (self.last-390,self.previous.END+1),(self.last-194,self.previous.END+1+196*t.poll.GRID)]
        assert self.packet==getattr(self.previous,'PACKET',159)+len(self.previous.TIMES)
        return b,o

    def linked(self,root,archive):
        rows = self.calendar()
        with patch.object(old,'LAST',self.last),patch.object(old,'calendar',return_value=rows):
            return old.linked(root,archive)

    def windows(self):
        return core.bounds(self.calendar,self.pairs(),self.times)

    def observed(self,traces,minimum):
        row = core.verify(traces,minimum,*self.calendar(),self.packet,self.times,self.samples)
        assert tuple(row)==self.measured
        return row

    def run(self,pins,root,archive,traces,previous,guard):
        if not __debug__:
            raise ValueError('Enable assertions')
        record,leases = [post.prior.base.load(name,f.read_bytes(),sha)
                         for (name,sha),f in zip(pins.items(),(previous,guard),strict=True)]
        start = self.previous.END+1
        assert record['through']==leases['through']==start-1 and record['start']<self.begin
        # The overlap may include the previous packet. It is not a new RX entry.
        assert record['first']==list(self.previous.TIMES)
        assert self.previous.TIMES[-1]+21*v.FRAME+post.span.TAIL<min(start,self.times[0])
        assert self.times[-1]+21*v.FRAME+post.span.TAIL<=self.end
        at = leases['intervals'][0][0]
        updated = extend(record['guard'],leases['guards'],at,self.end+t.B_MAX,self.begin,start-1)
        b,o = self.coverage()
        joint = self.pairs()
        ticks = [row for row in b if row[0]%391 in (0,196)]
        feature = ticks[1][1]
        assert any(a+21*v.FRAME+post.span.TAIL<feature<feature+t.B_MAX<z
                   for a,z in zip(self.times,self.times[1:]))
        classes,minimum = self.linked(root,archive)
        return dict(build=2995,start=self.begin,through=self.end,compares=len(b),wraps=len(o),
                    ticks=ticks,guard=updated,tail=o[-1],
                    adc=[row for row in joint if row[0]%32==0],first=self.times,windows=self.windows(),
                    ordinary=[max(c for n,_,c in b if n%32),max(c for n,_,_,c in joint if n%32)],
                    afterPrior=[sum(c for n,f,c in seq if f>=start) for seq in (b,o)],
                    classes=classes,minimumB=minimum,observed=self.observed(traces,minimum),
                    conditional=True,releaseProof=False,physicalAcceptance=False)


PINS = {
    'NEXTTAILGRID':'89f9b47d7baeae009bbf99707d9f1352263cf8f5e75e8aea6f265e2dbfe23d01',
    'NEXTTAILFG':'5900228235aeb6fe13f56b9506945c12e0b15b1a582d3fc0749d832c4e7ab1dd',
}
PACKET = 176
TIMES = (16497559,16624405,16745331,16873165,17016987,17115589,17245664,17365141,
         17492808,17615602,17758353,17860180)
block = Block(old,16384666,TIMES,PACKET,(30889,30976,30977,31008,31085,31200,31250),
              (274,485,364,488,261,494,400,676,795))
BEGIN,END,FIRST,LAST = block.begin,block.end,block.first,block.last
table,calendar,pairs = block.table,block.calendar,block.pairs
coverage,linked,windows,observed = block.coverage,block.linked,block.windows,block.observed


def run(*files):
    result = block.run(PINS,*files)
    assert result['ticks']==[(30889,16388826,280),(31085,17191642,267)]
    assert result['tail']==(8449,17990298,80)
    assert [r for r in result['adc'] if r[-1]>578]==[(31200,17662682,8429,584)]
    assert result['ordinary']==[407,418] and result['guard']['at']==14821732
    return result


if __name__=='__main__':
    print('WAIT_RXFULLGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
