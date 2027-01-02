"""Use measured selections only as send-time inputs for new forks."""
import json

def starts(path):
    watch()
    def load(t):
        d=json.loads((path/str(t)).read_text())
        g=[r for r in d['guards'] if r[1]==59]
        w=d['retired'][42][0]
        i,=[r[1] for r in d['rows']['17'] if r[1]<w<r[-1]]
        paired=len(g)==5 and g[2][3]==3
        print('trial',t,i,g[0][0],len(g),g[0][3],paired,d['retired'][44][:2],flush=True)
        return paired,i,d['retired'][44][0]
    control=146400000
    yield control
    ok,anchor,empty=load(control)
    assert not ok
    seen={control}
    lo,hi=anchor-200000,anchor-40000
    for t in (lo,hi):
        yield t
        seen.add(t)
        assert load(t)[0]==(t==lo)
    while hi-lo>1:
        mid=(lo+hi)//2
        yield mid
        seen.add(mid)
        if load(mid)[0]:lo=mid
        else:hi=mid
    for t in [lo+x for x in (-8000,-4000,-2000,-640,-64,-2,-1,2,3,64,640,2000,4000,8000)]+[
            anchor+x for x in (-16000,-1000,0,1000,32000)]+[
            empty+x for x in (-120000,-24000,-16640,-10000,-1,0,1,6400)]:
        if t in seen:continue
        yield t
        seen.add(t)
        load(t)


def watch():
    # Bind once at the cut. Only child forks retime and execute these
    # diagnostic observers, never the commissioning or pre-N58 firmware.

    from parallel.c import current_capture as cc
    probe=cc.Probe
    retime,write,finish=probe.retime,probe.write,probe.finish
    def arm(self,start):
        self.admission=[self.cy,self.epochs[3],self.epochs[5],self.t5.due(2)+self.epochs[5],
                        self.mem[0x7f7],self.get(0x4dc,2),self.mem[0x285],self.first_wrap]
        self.posts=[]
        retime(self,start)
    def trace(self,a,v):
        write(self,a,v)
        if a==0x128:self.posts.append([self.cy,self.pc-4,self.get(a,2)])
    def close(self):
        self.t5.advance(self.cy-self.epochs[5])
        assert not self.t5.events[2] and not self.adc.lost_locked
        (self.out/(self.profile+'.clock')).write_text(json.dumps([self.admission,self.posts,self.t5.due(2)+self.epochs[5]])+'\n')
        finish(self)
    probe.retime,probe.write,probe.finish=arm,trace,close
