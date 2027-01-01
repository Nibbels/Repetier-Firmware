"""Repetier-Server 1.4.18, RF2000 single hotend, container-only synthetic PTY."""
from collections import Counter
import hashlib
import os
from pathlib import Path
import pty
import shutil
import subprocess
import sys
import time
import tty

sys.path.insert(0,str(Path(__file__).resolve().parent))
import solo_host_job as job
from solo_host_identity import M360

ROOT=Path('/usr/local/Repetier-Server')
STORE=Path('/var/lib/Repetier-Server')
GAP=('gap-ping','gap-buffer')
LOST=('lost-ping','lost-buffer','busy-control')+GAP
MODES=('ping','auto','six','resend')+LOST


def prepare(tmp):
    """Suppress the IP display on connect as in the earlier events probe."""
    assert tmp==Path(os.environ['RUNNER_TEMP'])
    shutil.copytree(tmp/'unpacked/usr/local/Repetier-Server',tmp/'events')
    p=tmp/'events/firmware/repetier.xml'
    xml=p.read_text()
    assert xml.count('@getip')==1
    p.write_text(xml.replace('@getip',''))


def profile(device,mode):
    assert device.startswith('/dev/pts/') and mode in MODES
    xml=(ROOT/'extra/projects/projectprinter.xml').read_text()
    xml=xml.replace('project-printer','RFX').replace('projectprinter','rfx')
    xml=xml.replace('VirtualCartesian',device).replace('>Marlin<','>Repetier-Firmware<')
    for s in (device,'<pingPong>true','<baudrate>250000','<inputBufferSize>127',
              '<maxParallelCommands>0','<scripts>'):
        assert s in xml,s
    if mode not in ('ping','lost-ping','gap-ping'):
        xml=xml.replace('<pingPong>true','<pingPong>false')
    if mode in ('six','resend'):
        xml=xml.replace('<maxParallelCommands>0','<maxParallelCommands>6')
    moves='\n'.join(job.commands())
    script=''.join(f'<script name="{event}">{moves}</script>\n' for event in ('connect','connectReset'))
    return xml.replace('<scripts>','<scripts>'+script)


def send(fd,raw):
    assert os.write(fd,raw)==len(raw)


def drain(fd,buf,delay):
    from peer import read
    until=time.monotonic()+delay
    while (rest:=until-time.monotonic())>0:
        data=read(fd,rest)
        if not data:
            break
        buf+=data
    return buf


def hold(fd,frame,n,buf,mode):
    """Observe the filled window without giving new credit. Busy is not an ACK."""
    from peer import decode
    buf=drain(fd,buf,.12)
    send(fd,b'busy: processing\r\n')
    after=drain(fd,buf,.12)
    raw=frame+after
    pending=[]
    while raw:
        f,number,m=decode(raw)
        assert number==n+len(pending)
        pending.append((number,len(f),m))
        raw=raw[len(f):]
    print('HOLD',mode,'before/after busy',len(frame)+len(buf),len(frame)+len(after),pending)
    assert len(frame)+len(after)<=127 and after==buf
    if mode=='ping':
        assert not buf
    if mode!='resend':
        return buf,len(pending),b''
    # Signal a failed checksum to the host without acknowledging the line.
    request=b'Error:Wrong checksum\r\n\r\nResend:%d\r\nok\r\n'%n
    started=time.monotonic()
    send(fd,request)
    response=b''
    from peer import read
    while time.monotonic()-started<2:
        response+=read(fd,.02)
        copy=response.lstrip(b'\0')
        if len(copy)>=len(frame):
            break
    sync=len(response)-len(copy)
    latency=time.monotonic()-started
    print('REPLAY',n,'zero bytes',sync,'first line seconds',round(latency,6))
    assert sync>=31 and latency<2 and copy.startswith(frame)
    # Each replayed original gets a regular numbered ACK. Verify the rest
    # as it arrives, even if the host retries the stream one line at a time.
    return copy[len(frame):],len(pending),after


def window(raw,n,i):
    """Validate all G1 and polls received before another host-side timeout."""
    from peer import decode
    assert raw and len(raw)<=127
    cmds=[]
    while raw:
        frame,number,m=decode(raw)
        assert number==n+len(cmds)
        if m is None:
            job.verify_move(frame,number,i)
            i+=1
        else:
            assert m==105
        cmds.append((number,len(frame),m))
        raw=raw[len(frame):]
    return cmds,i


def replay_gap(fd,n,originals,i):
    """The printer last accepted N-1. Ask for N after the first higher number."""
    from peer import decode,read
    start=time.monotonic()
    send(fd,b'\r\nResend:%d\r\nok\r\n'%n)
    buf=b''
    sync=0
    recovered=[]
    first=None
    while originals and time.monotonic()-start<2:
        if not recovered:
            sync+=len(buf)-len(buf.lstrip(b'\0'))
            buf=buf.lstrip(b'\0')
        entry=decode(buf)
        if not entry:
            buf+=read(fd,.02)
            continue
        frame,number,m=entry
        print('GAP_FRAME',number,len(frame),m)
        if not recovered:
            first=time.monotonic()-start
            # Observe the pre-ACK burst independently of the 64 sync bytes.
            buf=drain(fd,buf,.12)
            frames,_=window(buf,n,i)
            print('GAP_PENDING',sync,len(buf),frames)
            assert originals.startswith(buf)
        assert sync>=31 and number==n+len(recovered) and originals.startswith(frame)
        recovered.append(number)
        originals=originals[len(frame):]
        buf=buf[len(frame):]
        send(fd,b'ok %d\r\n'%number)
    print('GAP_RESULT',n,'sync',sync,'first',first,'recovered',recovered,'missing bytes',len(originals))
    assert not originals and first is not None and first<2


def lost_ack(fd,proc,mode,frame,n,buf,i):
    """Distinguish a missing window from a consumed one with lost replies."""
    from peer import read
    if mode in GAP:
        # Everything since N-1 vanished in transit. Idle starts before N.
        consumed=frame+drain(fd,buf,1.10)
    else:
        # Wait a whole idle interval after the *last* input, including a late M105.
        consumed=frame+buf
        while more:=read(fd,1.10):
            consumed+=more
            assert len(consumed)<=127
    before,next_move=window(consumed,n,i)
    assert len(before)==1 if mode in ('lost-ping','gap-ping') else len(before)>1
    print('ACK_DROP',mode,len(consumed),before)
    control=b'busy: processing' if mode=='busy-control' else b'wait'
    for k in range(1,4):
        assert proc.poll() is None
        start=time.monotonic()
        send(fd,control+b'\r\n')
        more=read(fd,1.10)
        latency=time.monotonic()-start
        if more:
            raw=drain(fd,more,.20)
            print('ACK_RAW',mode,k,round(latency,6),len(raw),raw.hex())
            after,_=window(raw,n+len(before),next_move)
            print('ACK_NEXT',mode,k,len(raw),after)
            if mode in GAP:
                replay_gap(fd,n,consumed+raw,i)
            return
        print('ACK_IDLE',mode,k,round(latency,6))
    assert proc.poll() is None
    print('ACK_NONE',mode)
    assert mode=='busy-control'


def is_move(frame):
    # The connection sequence also contains G92 E0 and modal commands.
    if not frame[0]&128:
        return b'G1' in frame.split()
    flags=int.from_bytes(frame[:2],'little')
    if not flags&4 or not flags&1 or flags&2:
        return False
    return frame[6:8]==b'\x01\0' if flags&4096 else frame[4]==1


def respond(fd,proc,mode):
    from peer import decode,read
    buf=b''
    deadline=time.monotonic()+33
    idle=time.monotonic()
    identified=started=False
    packets=[]
    suffix=[]
    polls=[]
    hold_count=None
    replay_tail=b''
    previous=None
    last_temperature=None
    reports=[]
    while time.monotonic()<deadline:
        assert proc.poll() is None,proc.returncode
        if not started and time.monotonic()-idle>3:
            send(fd,b'start\r\n')
            started=True
        if not packets:
            buf=buf.lstrip(b'\0\r\n')
        message=decode(buf)
        if message is None:
            more=read(fd,.05)
            if not more and identified and not buf and time.monotonic()-idle>1.05:
                send(fd,b'wait\r\n')
                idle=time.monotonic()
            buf+=more
            continue
        idle=time.monotonic()
        started=True
        frame,n,m=message
        if last_temperature is None:
            # Early AVR start. Anchor elapsed time on the first request.
            last_temperature=idle
        buf=buf[len(frame):]
        if replay_tail:
            assert replay_tail.startswith(frame),('replay changed',n)
            replay_tail=replay_tail[len(frame):]
        if not packets and (not identified or not is_move(frame)):
            print('INIT',n,m,frame.hex())
        else:
            assert n is not None and (previous is None or n==previous+1),(n,previous,frame.hex())
            previous=n
            fmt=job.format_name(frame)
            if m is None:
                i=len(packets)
                job.verify_move(frame,n,i)
                if i in (0,2,14):
                    print('MOVE',i+1,fmt,n,frame.hex())
                packets.append(frame)
                if i==32:
                    if mode in LOST:
                        return lost_ack(fd,proc,mode,frame,n,buf,i)
                    buf,hold_count,replay_tail=hold(fd,frame,n,buf,mode)
                # Allow genuine periodic status traffic. Synthetic elapsed time.
                time.sleep(.020)
            elif m==105:
                polls.append((len(packets),n,fmt,frame.hex()))
            else:
                print('END',m,n,fmt,frame.hex())
                assert len(packets)==len(job.MOVES) and m==(400,114,104)[len(suffix)]
                suffix.append(m)
        send(fd,b'ok'+(b' %d'%n if n is not None and m!=110 else b'')+b'\r\n')
        if m==115:
            send(fd,job.M115)
            identified=True
        elif m==220:
            send(fd,b'SpeedMultiply:100\r\n')
        elif m==221:
            send(fd,b'FlowMultiply:100\r\n')
        elif m==360:
            send(fd,M360)
        elif m==355:
            send(fd,b'M355: light 1\r\n')
        elif m==114:
            send(fd,b'X:33.17 Y:1.27 Z:2.00 E:3.00\r\n' if packets else b'X:0.00 Y:0.00 Z:0.00 E:0.00\r\n')
        elif m==105 and idle-last_temperature>1:
            last_temperature=idle
            reports.append(n)
            send(fd,b'T:23.0 /0 @:0 B:23.0 /0 B@:0 C:24.2 /0 C@:0  F:0 /20 @:0\r\n')
        if len(suffix)==3:
            send(fd,b'TargetExtr0:0\r\n')
            assert not replay_tail and hold_count
            raw=b''.join(packets)
            print('STATUS',polls,'temperature replies',reports)
            print('PASS',mode,len(packets),'G1',Counter(map(job.format_name,packets)),
                  'bytes',len(raw),'SHA256',hashlib.sha256(raw).hexdigest(),'held',hold_count)
            return
    raise AssertionError(('timeout',mode,len(packets),suffix,buf[:30].hex()))


def probe(mode):
    assert os.geteuid() and Path('/.dockerenv').exists()
    assert [r.split(':')[0].strip() for r in Path('/proc/net/dev').read_text().splitlines()[2:]]==['lo']
    assert not any(STORE.iterdir())
    server=ROOT/'bin/RepetierServer'
    assert hashlib.sha256(server.read_bytes()).hexdigest()=='2e0f5e39e2c2982f75a4c28bb3d8bd2c2dd86c8b63771e24490f3d4aa9649950'
    master,slave=pty.openpty()
    tty.setraw(slave)
    (STORE/'configs').mkdir()
    (STORE/'configs/rfx.xml').write_text(profile(os.ttyname(slave),mode))
    print('X44 PTY',mode,job.M115)
    with subprocess.Popen([server,'-c',ROOT/'etc/RepetierServer.xml'],
                          stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT) as proc:
        try:
            respond(master,proc,mode)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
            os.close(slave)
            os.close(master)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1]=='prepare':
        prepare(Path(sys.argv[2]))
    else:
        probe(sys.argv[1])
