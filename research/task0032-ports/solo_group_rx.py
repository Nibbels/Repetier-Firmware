"""Optional finite sensitivity diagnostic in place of solo_group_run.py.

Same arguments and output folder conventions. Adds one *-rx.json per
trace. Does not use #2995 addresses or timing as a certificate.
"""
from hashlib import sha256
import json

import solo_group_run as group
from solo_ramp_rx import data,probe,trimmed,burst


class Sensitive(group.Group):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.x0=self.xend=self.rxprev=None
        self.xcount=self.covered=self.observedStatus=0
        self.gaps=[]
        self.peakRx=0
        self.early=None
        self.rxsites=set()

    def read(self,a):
        if self.started and a in (0xc0,0xc6):
            assert self.irq and self.irq[-1][0]==25 and not self.flag(7)
            self.rxsites.add((a,self.pc))
            if a==0xc0:
                self.observedStatus+=1
        return super().read(a)

    def write(self,a,v):
        if self.started:
            assert a!=0xc0 and (a!=0xc1 or v&0x90==0x90)
        rise=a==0x31 and v&1 and not self.mem[a]&1 and len(self.commands)>=8
        super().write(a,v)
        if rise:
            assert self.pulses[-1][0:4]==(self.cy,0,True,True)
            self.xcount+=1
            if self.xcount==1:
                self.x0=self.cy
            if self.xcount==3048:
                self.xend=self.cy

    def boundary(self,pc):
        if not self.sent or self.xend is not None and self.rxprev>=self.xend:
            return super().boundary(pc)
        t=self.cy
        prev=self.rxprev
        admit=not self.skip and self.flag(7)
        state=None
        if admit and self.x0 is not None:
            first=max(prev+1,self.x0)
            last=min(t,self.xend) if self.xend is not None else t
            if t-first>=558 and first<=last:
                assert not self.host and not self.fifo and self.pc==pc
                state=trimmed(self)
        act=super().boundary(pc)
        if admit and (not act or self.pc//4 in (25,26)):
            self.rxprev=t
            if self.x0 is not None:
                assert not act and self.mem[0xc1]&0x90==0x90
                assert len(self.acked)==3 and self.acked[-1][1]+1280<=first
                assert self.reads[-1][0]+640<=first and self.reads[-1][1]<first
                self.covered+=last-first+1
                age=t-first+33
                self.peakRx=max(age,self.peakRx)
                if state is not None:
                    # Report unsupported suffixes separately. A failure
                    # of the strict two-slot condition need not imply DOR.
                    cases=[]
                    fault=None
                    try:
                        if age>=1280:
                            fault='strict FIFO2 limit'
                        else:
                            for d in range(first,min(last,t-558)+1):
                                cases.append(probe(state,d,t,data))
                            if age==self.peakRx and (self.early is None or age>self.early[0]):
                                self.early=(age,first,burst(state,first))
                    except AssertionError as exc:
                        fault='follow-up assertion '+str(exc)
                    self.gaps.append((first,t,last,cases,fault))
        return act

    def record(self,bank):
        d=super().record(bank)
        x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
        assert self.xcount==len(x)==3048 and (self.x0,self.xend)==(x[0],x[-1])
        assert self.covered==x[-1]-x[0]+1
        assert self.observedStatus==len(d['reads']) and len(self.rxsites)==2
        assert all(t+33==r and e==t+82 for (a,r,v),(due,t,e) in zip(d['reads'],d['rows'][25],strict=True))
        assert all(e<=x[0] or s>=x[-1] for v in (25,26) for _,s,e in d['rows'][v])
        total=sum(len(cases) for f,t,l,cases,err in self.gaps)
        faults=sum(err is not None for f,t,l,cases,err in self.gaps)
        a=dict(case=self.case,elf=elf,sites=sorted(self.rxsites),points=self.covered,
               maximum=self.peakRx,peak=self.early,gaps=self.gaps,followed=total,
               unresolved=faults,trace=sha256((json.dumps(d,separators=(',',':'))+'\n').encode()).hexdigest())
        (group.folder/f'{self.case}-rx.json').write_text(json.dumps(a,separators=(',',':'))+'\n')
        print('GROUP RX',self.case,self.covered,self.peakRx,total,'unresolved',faults,flush=True)
        return d


if __name__=='__main__':
    args,root,target=group.inputs()
    elf=json.loads((root/'stats.json').read_text())['elf_sha256']
    group.run(Sensitive,args,root,target)
