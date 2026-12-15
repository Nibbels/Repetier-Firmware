"""Insert a checked V2 M112 after a known comment boundary in a warm X/E run.

Time from the first bit on the simulated printer wire, not the host UI.
Report an RX loss as a distinct failed case even if a transport cut follows.
The endpoint is entry to emergencyStop under the existing serial mask.
"""
from pathlib import Path
import argparse, sys, json, hashlib, struct
from bisect import bisect_left

def packet():
    data = struct.pack('<HHHH',0x1083,0,7,112)
    first = second = 0
    for v in data:
        first = (first+v)%255
        second = (second+first)%255
    return data+bytes((first,second))

def serial_stop_addresses(image):
    # Image.addr() masks SRAM addresses to 16 bits. A linked flash PC
    # may be much larger (RF2000 TX: 0x224c6, not 0x24c6).
    name = 'Commands::emergencyStop()'
    entry = image.symbols[name]
    assert entry in image.code and image.sizes[name] > 0
    owner, = [k for k in image.symbols if '::resetFromSerial()' in k and image.sizes[k]]
    start = image.symbols[owner]
    call, = [pc for pc, (size, op, args, _) in image.code.items()
             if start <= pc < start + image.sizes[owner] and size == 4 and op == 'call'
             and int(args[0], 0) == entry]
    return entry, call + 4

def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('meter',type=Path)
    arg.add_argument('archive',type=Path)
    arg.add_argument('evidence',type=Path)
    arg.add_argument('comments',type=int)
    arg.add_argument('offset',type=int)
    arg.add_argument('--feed',type=int,default=60)
    a=arg.parse_args()
    assert 0 < a.comments <= 10000 and a.comments%8==0
    sys.path.insert(0,str((a.meter/'tools/task0032').resolve()))
    from g1_combined_sweep import Sweep,RxStop,load_inputs,trial,SHA,DIGEST
    from usart_tx import replay_store_orders
    assert hashlib.sha256(a.archive.read_bytes()).hexdigest()==DIGEST
    mod,image,meta,irq,link,_=load_inputs(a.evidence,a.archive,'RF2000')
    assert meta['sha']==SHA
    class Entered(Exception):
        pass
    class Emergency(Sweep):
        def host(self,rx,frames):
            host=super().host(rx,frames)
            assert len(frames)==6 and sum(map(len,frames))==108
            host.transport_only=self.tail=b';xxxxxx\n'*(a.comments//8)+packet()
            return host
        def setup(self,fg,*args):
            super().setup(fg,*args)
            # With less RX backlog the ordinary parser may take the
            # emergency frame before the read-only preview sees it. Check
            # its bytes too, but never extend the six-command FIFO/ACK
            # manifest. A seventh admission is still a failure.
            assert len(fg.commands.input_frames)==6
            fg.commands.input_frames += (packet(),)
            c,clock=fg.c,fg.clock
            reset,serial_return=serial_stop_addresses(c.img)
            original=fg.boundary
            def watch(pc):
                original(pc)
                if pc!=reset:
                    return
                rx=clock.rx
                assert c.return_stack[-1]==serial_return
                assert not c.flag(7) and not c.symget('UsbSerial::lossFlags_') and not rx.dropped
                assert len(self.credit_host.received)==6 and len(fg.commands.admitted)==6
                wire=rx.reads
                assert bytes(x['value'] for x in wire[108:])==self.tail and not any(x['status'] for x in wire)
                assert [v['id'] for v in wire]==list(range(len(wire)))
                start=wire[-10]['start']
                assert start==122*16000+a.comments*800
                assert [v['start'] for v in wire[108:]]==[122*16000+(i//4)*3200+(i%4)*640 for i in range(len(self.tail))]
                assert wire[-1]['readComplete']<clock.now() and 0<clock.now()-start<16000000
                tails=[x['cycle'] for x in fg.rx_reads]
                peak=max(i+1-bisect_left(tails,x['readComplete']) for i,x in enumerate(wire))
                gap=min(y['complete']-x['readComplete'] for x,y in zip(wire,wire[2:]))
                assert gap>0 and peak<=c.img.sizes['UsbSerial::rx_']-3
                direct = any(v.get('command',{}).get('frame',{}).get('rawFrameHex') == packet().hex()
                             for v in fg.active)
                assert not direct or len(tails)==len(wire)
                raise Entered(dict(status='entered',ordinaryFrame=direct,entryPc=hex(pc),serialCall=hex(serial_return-4),
                    start=start,entry=clock.now(),last=wire[-1]['complete'],
                    latency=clock.now()-start,gap=gap,peak=peak,unread=len(wire)-len(tails),
                    heaterHigh=bool(c.mem[0x25]&16)))
            fg.boundary=watch
    def capture(tx):
        work=Emergency(argparse.Namespace(offset=a.offset,advance='on',feed=a.feed))
        try:
            trial(mod,image,irq,link,work.name,tx,workload=work)
        except Entered as reached:
            return reached.args[0]
        except RxStop as stop:
            loss=stop.args[0]
            assert loss['flags']==1 and not loss['drops']
            return dict(status='loss',cycle=loss['cycle'],offered=len(loss['reads'])-108,
                        backlog=len(loss['reads'])-len(loss['consumed']))
        raise AssertionError('M112 missing')
    rows=replay_store_orders(capture)
    print(json.dumps(dict(sha=SHA,elf=meta['targets']['RF2000']['elf_sha256'],offset=a.offset,
              comments=a.comments,feed=a.feed,rows=rows,releaseProof=False)))
    assert all(r['status']=='entered' for r in rows)

if __name__=='__main__':
    main()
