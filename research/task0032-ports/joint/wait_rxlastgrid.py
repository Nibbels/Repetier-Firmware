"""X44 #2995. B32453 through the last clock before the earliest N238 start bit."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfullgrid as common, wait_rxflowgrid as old

base,t,v,lease,post,core = common.base,common.t,common.v,common.lease,common.post,common.core
checked,extend = common.checked,common.extend
PINS = {
    'FLOWGRID':'0718e447e6efbb2dfcc415d20b6759b5b1d3267d4407a25d90dc1545b4b2e1d2',
    'FLOWFG':'9478ad242a383ae646a6dbfa9d6f369df08a8cedbf7101c703e73cb1736153d2',
}
PACKET = 235
TIMES = (22876310,22956067,23057735)


class Last(common.Block):
    @property
    def end(self):
        return 23146996

    @property
    def last(self):
        return 32538

    def coverage(self):
        rows = self.calendar()
        for seq,prev,period,delay in zip(rows,self.previous.calendar(),(t.poll.GRID,t.poll.WRAP),
                                         (t.B_MAX,t.O_MAX),strict=True):
            assert [r for r in prev if r[1]>=self.begin]==[r for r in seq if r[1]<=self.previous.END]
            assert max(f for _,f,_ in prev if f<self.begin)+delay<self.begin
            assert self.begin<=seq[0][1]<self.begin+period
            assert seq[-1][1]<=self.end<seq[-1][1]+period
            assert all(j==i+1 and y-x==period for (i,x,_),(j,y,_) in zip(seq,seq[1:]))
        assert rows[0][-1][1]+t.B_MAX<=self.end<rows[1][-1][1]+t.O_MAX
        assert self.packet==self.previous.PACKET+len(self.previous.TIMES)
        assert [r for r in rows[0] if r[0]%391 in (0,196)]==[(32453,self.previous.END+1,280)]
        return rows


block = Last(old,22790810,TIMES,PACKET,(32453,32513,32536),(274,364,264,779,931))
BEGIN,END,FIRST,LAST = block.begin,block.end,block.first,block.last
table,calendar,pairs = block.table,block.calendar,block.pairs
coverage,linked,windows,observed = block.coverage,block.linked,block.windows,block.observed


def prefix(data):
    """Compare every host packet and byte through N237. Return the next start bit."""
    packets,received = data['packets'],data['received']
    index = 238-15
    end = 68+22*index
    assert (end,index)==(4974,223)
    start = packets[index][1]-v.C
    if (packets[index-1]!=[237,v.C+TIMES[-1]-v.FRAME,v.C+TIMES[-1]+21*v.FRAME]
            or received[end-1][0]!=packets[index-1][-1] or packets[index][0]!=238
            or received[end][0]!=v.C+start+v.FRAME or start<=END):
        raise ValueError('Different boundary before N238')
    return (packets[:index],received[:end]),start


def divergence(traces):
    prior = None
    starts = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        history,start = prefix(v.host.actual.load(traces/f'pause-{ms}.json',pin))
        if prior is not None and history!=prior:
            raise ValueError('Different packets or bytes before N238')
        prior = history
        if start!=END+1+int(ms)*16000:
            raise ValueError('Different pause before N238')
        starts.append(start)
    assert sorted(starts)==[23146997,26346997,27546997,31146997]
    return sorted(starts)


def run(root,archive,traces,previous,guard):
    if not __debug__:
        raise ValueError('Enable assertions')
    record,leases = [post.prior.base.load(name,f.read_bytes(),sha)
                     for (name,sha),f in zip(PINS.items(),(previous,guard),strict=True)]
    start = block.previous.END+1
    assert record['through']==leases['through']==start-1 and record['start']<block.begin
    # The overlap may include the previous packet. It is not a new RX entry.
    assert record['first']==list(block.previous.TIMES)
    assert block.previous.TIMES[-1]+21*v.FRAME+post.span.TAIL<min(start,block.times[0])
    assert block.times[-1]+21*v.FRAME+post.span.TAIL<=block.end
    at = leases['intervals'][0][0]
    updated = extend(record['guard'],leases['guards'],at,block.end+t.B_MAX,block.begin,start-1)
    b,o = block.coverage()
    joint = block.pairs()
    ticks = [row for row in b if row[0]%391 in (0,196)]
    starts = divergence(traces)
    classes,minimum = block.linked(root,archive)
    return dict(build=2995,start=block.begin,through=block.end,compares=len(b),wraps=len(o),
                ticks=ticks,guard=updated,tail=o[-1],overflowDeadline=o[-1][1]+t.O_MAX,
                adc=[row for row in joint if row[0]%32==0],first=block.times,windows=block.windows(),
                ordinary=[max(c for n,_,c in b if n%32),max(c for n,_,_,c in joint if n%32)],
                afterPrior=[sum(c for n,f,c in seq if f>=start) for seq in (b,o)],
                classes=classes,minimumB=minimum,starts238=starts,observed=block.observed(traces,minimum),
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXLASTGRID',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
