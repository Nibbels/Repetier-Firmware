"""Finite main-loop and ISR stack census, from the warm main entry only."""


class StackTrace:
    def __init__(self,c,clock):
        self.c=c
        self.clock=clock
        self.low=c.sp
        self.first=c.sp
        self.trace=[]
        self.half=False
        self.pairs=0
        self.push=c.push
        self.write=c.write
        c.push=self.observe_push
        c.write=self.observe_write

    def track(self,kind):
        if self.c.sp>=self.low:
            return
        self.low=self.c.sp
        self.trace.append(dict(sp=self.low,kind=kind,pc=self.c.pc,
                               vector=self.clock.vector,depth=len(self.c.return_stack)))

    def observe_push(self,v):
        assert not self.half
        self.push(v)
        self.track('push')

    def observe_write(self,addr,v):
        self.write(addr,v)
        if addr==0x5e:
            assert not self.half
            self.half=True
        elif addr==0x5d:
            if self.half:self.pairs+=1
            self.half=False
            self.track('spl')

    def report(self):
        c=self.c
        assert not self.half and c.sp==self.first
        assert 0x200<=c.minsp<=self.low<=self.first<=0x21ff
        return dict(entrySp=self.first,endSp=c.sp,lowestSp=self.low,
                    rawMinimum=c.minsp,highLowPairs=self.pairs,lows=self.trace)
