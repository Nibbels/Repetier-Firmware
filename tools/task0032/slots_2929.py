"""Observe eligible RX selection boundaries on an actual, fixed replay.

The first opportunity is outside the spacing sample. Include mandatory
post-SEI/RETI instructions, active non-nesting handlers, self-mask and the
actual higher priorities. This is NOT a rescheduling or an arrival proof.
"""
from bisect import bisect_left
from collections import Counter


class Slots:
    def __init__(self):
        self.last=None
        self.longest=(0,None,None)
        self.count=0
        self.gaps=[]

    def __call__(self,t,pc,outer):
        if self.last is not None:
            duration=t-self.last[0]
            assert duration>0
            if duration>self.longest[0]:
                self.longest=(duration,self.last,(t,pc,outer))
            if duration>=80:
                self.gaps.append((self.last[0],t))
        self.count+=1
        self.last=(t,pc,outer)

    def verify(self,row):
        r=row['actualRx']['byteReads']
        times=sorted(s['start'] for s in row['irqSpans'] if s['vector']==25)
        assert len(r)==len(times)==row['inputBytes'] and self.count>len(r)
        assert self.last[0]>=times[-1]
        assert all(t+33==b['readComplete'] for b,t in zip(r,times))
        # A completed *oldest* byte cannot wait across an eligible
        # boundary. Its predecessor can consume a boundary while the
        # second FIFO position is already occupied.
        end=[b for a,b in self.gaps]
        prior=-1
        for x,t in zip(r,times):
            assert x['complete']<=t
            ready=max(prior+1,x['complete'])
            if t-ready>=80:
                a,b=self.gaps[bisect_left(end,t)]
                assert b==t and a<ready,(x['id'],prior,x['complete'],a,b,t)
            prior=t
        def describe(a,b):
            events=[]
            for e in row['irqSpans']:
                length=min(b,e['end'])-max(a,e['start'])
                if length>0:
                    events.append((max(a,e['start']),e['vector'],length,e['nested']))
            own=Counter()
            for _,v,n,nested in sorted(events):
                own[v]+=n
                if nested:
                    own[17]-=n
            assert all(v>=0 for v in own.values()) and sum(own.values())<=b-a
            return dict(start=a,end=b,duration=b-a,vectorOrder=[v for _,v,_,_ in sorted(events)],
                        exclusive=dict(own),fg=b-a-sum(own.values()))
        length,a,b=self.longest
        peak=max(r,key=lambda x:x['readComplete']-x['complete'])
        chain=describe(peak['complete'],peak['readComplete']-33)
        # Select a *post-ACK* boundary, far enough from the end of
        # the reference run to admit the additional full command.
        ack=row['hostCredit']['acknowledgements'][-1]['receivedAt']
        p,q=max(((p,q) for p,q in self.gaps if p-615>ack and p+40001<row['elapsedCycles']),
                key=lambda gap:gap[1]-gap[0])
        return dict(count=self.count,afterAck=describe(p,q),longest=describe(a[0],b[0]),pc=[hex(a[1]),hex(b[1])],
                    outer=[a[2],b[2]],slowestByte=peak['id'],untilSelection=chain,
                    readDelay=peak['readComplete']-peak['complete'],
                    maxConsecutiveGapPlusRead=length+33)
