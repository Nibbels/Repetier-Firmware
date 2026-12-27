"""Local-only sensitivity to the first received byte during nested TX.

One changed suffix at a time. Never use an altered suffix as the prefix
for the next cut. The exact four baseline traces are checked separately.
"""
from bisect import bisect_left
from pathlib import Path
from unittest.mock import patch
from functools import partial
import sys
import json
from joint_rx import snapshot
from solo_endpoint_pause import Pause, solo_route, PINS, validate


def trimmed(src):
    # Diagnostic histories are not consumed by firmware. Keep the active
    # interrupt rows, ADC channel and the two independent PWM counters.
    t=snapshot(src)
    for name in ('calls','edges','frames','partitions','t3reads','reads','received','comp_hits','published','polls','restarts','fan','mask','e_controls','e_edges','pulses','trigger','checkpoints','deferred','depths','nested','grants','x4','loops'):
        values=getattr(t,name)
        setattr(t,name,values[-1:])
    for n,r in t.rows.items():
        t.rows[n]=r[-1:] if n!=22 else r[-(1+(len(r)-1)%96):]
    t.pre=t.pre[-(1+(len(t.pre)-1)%125):]
    for timer in (t.t0,t.t3,t.t5):
        timer.events={bit:l[-1:] for bit,l in timer.events.items()}
        timer.clears=timer.clears[-1:]
    t.adc.starts=t.adc.starts[-1:]
    t.adc.completions=t.adc.completions[-1:]
    t.adc.reads=t.adc.reads[-1:]
    return t

class Settled(Exception):
    pass


class Window(Pause):
    def boundary(self,pc):
        if self.irq and self.irq[-1][0]==25 and len(self.return_stack)==self.irq[-1][1]:
            if not self.fifo and (not self.host or not self.packet and self.cy<self.host[0][0]):
                assert self.flag(7)
                self.rows[25][-1].append(self.cy)
                raise Settled
        return super().boundary(pc)

    def queue(self,earliest):
        # The suffix is fixed. No further packet is sent in response to ACK.
        return


def probe(s,start,stop,first,values,packet=False):
    q=snapshot(s)
    assert q.pc==26*4 and not q.fifo
    q.__class__=Window
    txrow=q.rows[26][-1]
    q.packet=packet
    q.host=[(first+640*i,v) for i,v in enumerate(values)]
    q.received=[]
    q.reads=[]
    q.rows[25]=[]
    try:
        q.run(q.pc,24000 if packet else 6000)
    except Settled:
        pass
    else:
        raise AssertionError('no idle RX boundary')
    assert not q.fifo and not q.mem[0xc0]&128 and not q.symget('UsbSerial::lossFlags_')
    assert txrow==[start,start,stop]
    assert q.received==[(due,v) for due,t,v in q.reads]
    h=s.mem[s.rx+256]
    assert q.mem[q.rx+256]==(h+len(q.reads))%256
    assert len(q.reads)==len(q.rows[25]) and 1<=len(q.reads)<=len(values)
    assert packet==(len(q.reads)==len(values)) and q.adc.lost_locked==s.adc.lost_locked==0
    response=[]
    for i,((due,t,v),(d,when,end)) in enumerate(zip(q.reads,q.rows[25],strict=True)):
        assert d==due==first+640*i and when+33==t and 33<=t-due<1280
        assert t<end and v==q.mem[q.rx+(h+i)%256]==values[i]
        if not packet:
            assert (end<due+640)==(i==len(q.reads)-1)
        response.append((t-due,end-due))
    return response


def exercise(s,d,ends,data,entry,stop):
    start,pc,o,c,a=entry
    i=bisect_left(ends,start)
    values=data[i:i+8]
    first=max(start+1,(ends[i-1]+640) if i else 0)
    assert s.cy==start+5 and not s.fifo and s.mem[0xc1]&128
    assert s.return_stack[-1]==pc and s.o==o and s.b==c
    assert (s.next_a if s.mem[0x6e]&2 else None)==a
    assert not s.received if not i else s.received[-1][0]==ends[i-1]
    result=[probe(s,start,stop,x,values) for x in range(first,stop+1)]
    # For motion packets only, enforce the five outstanding packets, the
    # ACK response time and the fixed prefix through byte i-1. The voluntary
    # delay of N238 may be shorter. The N240 cases permit a gap inside G1.
    packet=[]
    if 68<=i<68+22*256:
        n,pos=divmod(i-68,22)
        grant=(d['acknowledgements'][n-5][1]+1280+pos*640 if n>=5
               else d['packets'][0][1]+640*(i-67))
        for x in range(max(first,grant),stop+1):
            assert n<5 or d['acknowledgements'][n-5][1]<start
            tail=data[i:i+22-pos]
            times=probe(s,start,stop,x,tail,packet=True)
            initial=result[x-first]
            assert initial==times[:len(initial)]
            packet.append(times)
    return (start,pc,i,first,stop,result,packet)


def reference(folder,ms):
    trace=json.loads((folder/f'stop{ms}.json').read_bytes())
    ends=[t for t,*_ in trace['reads']]
    data=bytes(b for _,_,b in trace['reads'])+b'M105\nM105\n'
    stops={t:end for _,t,end in trace['rows']['26']}
    return trace,ends,data,stops


class Witness(Pause):
    split=False

    def boundary(self,pc):
        act=super().boundary(pc)
        if act and self.pc==26*4 and len(self.irq)==2:
            index=len(self.nested)-1
            entry=self.nested[index]
            trace,ends,data,stops=inputs[self.ms]
            assert list(entry)==trace['nested'][index]
            start=entry[0]
            cut=trimmed(self)
            result=exercise(cut,trace,ends,data,entry,stops[start])
            if start in windows:
                assert windows[start]==result
            else:
                windows[start]=result
            _,_,i,first,stop,chain,packet=result
            # Prove history trimming is observational on every first cut
            # by repeating its earliest phase with full diagnostic state.
            if chain:
                assert probe(self,start,stop,first,data[i:i+8])==chain[0]
            if packet:
                tail=data[i:i+22-(i-68)%22]
                assert probe(self,start,stop,stop,tail,packet=True)==packet[-1]
            if index%100==0:
                print('TX',self.ms,index,start,flush=True)
        if act and not self.split and len(self.sent)==222:
            self.split=True
            assert self.pause_origin is None
            for ms in (200,275,500):
                alt=snapshot(self)
                alt.ms=ms
                try:
                    alt.run(alt.pc,30000000)
                except solo_route.cold_boot.Done:
                    alt.record(alt.ee)
                else:
                    raise AssertionError('unfinished split')
        return act

    def record(self,bank):
        d=super().record(bank)
        raw=json.dumps(d,separators=(',',':'))+'\n'
        assert raw.encode()==(source/f'stop{self.ms}.json').read_bytes()
        print('MATCH',self.ms,len(d['nested']),flush=True)
        return d


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP prepared-dir ZIP2995 traces-dir new-dir')
    *args,root,archive,source,folder=(Path(x).resolve() for x in sys.argv[1:])
    folder.mkdir()
    inputs={ms:reference(source,ms) for ms in (0,200,275,500)}
    windows={}
    validate(root,archive)
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)):
        solo_route.simulate(*args,root,'mesh',folder/'replay.json',PINS,0x3B2EC,partial(Witness,ms=0))
    assert len(windows)==1128
    ordered=[windows[t] for t in sorted(windows)]
    (folder/'nested.json').write_text(json.dumps(ordered,separators=(',',':'))+'\n')
