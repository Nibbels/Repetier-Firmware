"""Probe the vendor's free Linux host via an isolated PTY, never a printer.

The firmware peer is synthetic. Use the private task workflow with no
network, empty volatile storage and no attached devices. No installation,
persistent settings, activation, host API, serial hardware or binary uploads.
"""
import sys
import hashlib
import os
from pathlib import Path
import pty
import re
import select
import subprocess
import time
import tty

ROOT = Path("/usr/local/Repetier-Server")
STORE = Path("/var/lib/Repetier-Server")
# Literal RF2000v2 firmware identification from Canonical #2935.
M115 = (b"FIRMWARE_NAME:Repetier_2.04.00 COMPILED:Dec 16 2026 "
        b"FIRMWARE_URL:https://github.com/Nibbels/Repetier-Firmware "
        b"PROTOCOL_VERSION:1.0 MACHINE_TYPE:RF2000v2 EXTRUDER_COUNT:2 REPETIER_PROTOCOL:3\r\n")


def decode(buf):
    """Return one whole command, its N and its M number. Leave partials alone."""
    if not buf:
        return
    if not buf[0] & 128:
        if b'\n' not in buf:
            return
        frame = buf[:buf.index(b'\n')+1]
        def field(letter):
            result = re.search(letter + rb'(\d+)', frame)
            return int(result[1]) if result else None
        return frame, field(b'N'), field(b'M')
    if len(buf) < 5:
        return
    f = int.from_bytes(buf[:2], "little")
    assert not f & 0x6000
    v2 = bool(f & 4096)
    w = 2 if v2 else 1
    text = bool(f & 32768)
    i = 2*w + (v2 and text)
    size = i + 2 + 2*(f & 1) + w*(f & 6).bit_count()
    size += 4*(f & 0x0d78).bit_count() + bool(f & 512)
    if v2:
        size += 4*int.from_bytes(buf[2:4], 'little').bit_count()
    if text:
        size += buf[4] if v2 else 16
    if len(buf) < size:
        return
    a = b = 0
    for byte in buf[:size-2]:
        a = (a+byte) % 255
        b = (b+a) % 255
    assert buf[size-2:size] == bytes((a, b)), buf[:size].hex()
    n = int.from_bytes(buf[i:i+2], 'little') if f & 1 else None
    i += 2*(f & 1)
    return buf[:size], n, int.from_bytes(buf[i:i+w], 'little') if f & 2 else None


def read(fd, seconds):
    return os.read(fd, 4096) if select.select([fd], [], [], seconds)[0] else b''


def prepare(directory):
    """Add G1 requests to a disposable copy of the vendor connection profile."""
    base = directory / 'unpacked/usr/local/Repetier-Server'
    assert directory == Path(os.environ["RUNNER_TEMP"])
    for name in ('motion', 'short', 'wrap', 'events'):
        insert(base, directory/name, name == 'short')


def insert(base, target, short):
    import shutil
    shutil.copytree(base, target)
    profile = target / 'firmware/repetier.xml'
    xml = profile.read_text()
    assert xml.count('@getip') == 1
    moves = [f'G1 X{n / 4:.2f} E{n / 64:.6f} F3600' for n in range(1, 257)]
    if short:
        moves = [f'G1 X{n / 16:.4f} E{n / 256:.8f} F4500' for n in range(1, 257)]
    if target.name == 'events':
        profile.write_text(xml.replace('@getip', ''))
        return
    if target.name == 'wrap':
        moves = ['G1 X0.25 E0 F3600']*64000 + ['G1 X0.5 E0 F3600']*1538
    profile.write_text(xml.replace('@getip', '\n        '.join(moves + ['@getip'])))


def g1(frame):
    """Recognize the fixture's numbered X/E/F motion and verify its fields."""
    if frame[0] & 128:
        import struct
        f = int.from_bytes(frame[:2], 'little')
        if f == 0x1cd and frame[4] == 1:
            return struct.unpack('<fff', frame[5:-2])
        if f == 0x11cd and frame[2:4] == b'\0\0' and frame[6:8] == b'\1\0':
            return struct.unpack('<fff', frame[8:-2])


def stream_moves(fd, frame, n, buf, mode):
    """ACK immediately on a PTY. No actual 250000 baud wire or AVR delays here."""
    first = n
    start = time.monotonic()
    short = mode == 'short'
    gap = mode == 'gap'
    fault = gap or mode == 'damaged'
    packets = []
    largest = offered = acked = 0
    resends = 0
    previous = None
    restored = b""
    for i in range(1, 257):
        expected = (i/16, i/256, 4500.) if short else (i/4, i/64, 3600.)
        assert n == first+i-1 and g1(frame) == expected, (i, n, frame.hex())
        packets.append(frame)
        if restored:
            assert restored.startswith(frame)
            restored = restored[len(frame):]
        largest = max(largest, len(frame)+len(buf))
        offered += len(frame)
        if i == 33 and fault:
            # Drop a complete command at the peer and present the successor.
            # No USART flags: physical errors have a separate terminal policy.
            deadline = time.monotonic()+.12
            while time.monotonic() < deadline:
                buf += read(fd, .01)
            waited = 0
            if gap and not buf:
                # A line can disappear completely while the receiver is idle.
                # GCodeInput::readFrame emits wait after >1000 ms, no partial.
                buf += read(fd, 1.01)
                if not buf:
                    assert os.write(fd, b'wait\r\n') == 6
                    waited = 1
                    buf += read(fd, .75)
                    print('successor after idle wait', buf.hex())
            sent = frame + buf
            print('non-ACKed bytes before gap', len(sent))
            assert len(sent) <= 127 and bool(buf) == gap
            largest = max(largest, len(sent))
            covered = 0
            rest = sent
            while rest:
                original, number, _ = decode(rest)
                assert number == n+covered
                assert g1(original) == ((i+covered)/4, (i+covered)/64, 3600.)
                rest = rest[len(original):]
                covered += 1
            assert covered >= 2 if gap else covered == 1
            ask = b'\r\nResend:%d\r\nok\r\n' % n
            if not gap:
                ask = b'Error:Wrong checksum\r\n' + ask
            began = time.monotonic()
            assert os.write(fd, ask) == len(ask)
            answer = b''
            while time.monotonic()-began < 2:
                answer += read(fd, .02)
                if len(answer.lstrip(b'\0')) >= len(frame):
                    break
            latency = time.monotonic()-began
            zeros = len(answer)-len(answer.lstrip(b'\0'))
            print(mode, 'response', answer.hex(), 'seconds', round(latency, 6))
            assert latency < 2 and zeros >= 31 and answer[zeros:].startswith(frame)
            print(mode, 'captured', n, previous.hex(), sent.hex(), zeros, covered, waited)
            resends += 1
            restored = sent[len(frame):]
            buf = answer[zeros+len(frame):]
            offered += zeros + len(sent)
        ack = b'ok %d\r\n' % n
        assert os.write(fd, ack) == len(ack)
        acked += len(frame)
        previous = frame
        if i == 256:
            break
        deadline = time.monotonic()+2
        while not decode(buf) and time.monotonic() < deadline:
            buf += read(fd, .05)
        assert decode(buf), (i, 'missing successor', buf.hex())
        frame, n, _ = decode(buf)
        buf = buf[len(frame):]
    elapsed = time.monotonic()-start
    digest = hashlib.sha256(b''.join(packets)).hexdigest()
    print('G1 full SHA256', digest)
    for i in ((152,) if short else (1,39)):
        print('G1', i, 'to', i+47, hashlib.sha256(b''.join(packets[i-1:i+47])).hexdigest())
    if gap:
        assert first==16 and digest == 'eb2d4a3eecee390230768c2202edbfa71621fba8801f79ba8332acffc47e66ec'
    else:
        assert digest == ('5099457754f6dcf076016d4302b2875794c3ed37436b1a0df6ba0bcb56ecbff7'
                      if short else
                      '9d072a33053b7c2fe8f17deab1badb2fe18c2944cf847e1f47ecc596a6f81fd2')
    print('PTY G1 256', 'first N', first, 'last N', n, 'peak read before ACK', largest,
          'offered', offered, 'unique ACKed', acked, 'seconds', round(elapsed, 6),
          'offered B/s', round(offered/elapsed), 'ACKed B/s', round(acked/elapsed))
    assert resends == int(fault) and not restored
    print('PASS 256 unique G1, exact coordinates, replays', resends)


def wrap_moves(fd, frame, n, buf):
    """Cross the 16-bit binary sequence once and then repeat N15 with different X."""
    assert n == 15
    old = frame
    previous = None
    clock = time.monotonic()
    polls = moves = 0
    for pos in range(15, 65553):
        wire = pos & 65535
        assert wire == n, (pos, n, frame.hex())
        poll = decode(frame)[2] == 105
        if poll:
            # Periodic M105 takes a real history slot, even during startup.
            assert frame[:2] == b'\x83\0' and pos not in (15, 65536, 65551)
            print('M105 at', pos)
            polls += 1
        else:
            x = .25 if moves < 64000 else .5
            assert g1(frame) == (x, 0., 3600.), (pos, n, frame.hex())
            moves += 1
        if pos in (65536, 65551):
            assert not buf and not read(fd, .12)
            name = 'wrap' if not wire else 'reuse'
            if wire:
                assert old != frame and decode(old)[1] == n
                print('same number, original N15', old.hex())
            expected = 65536 if not wire else wire
            request = b'Error:Wrong checksum\r\n\r\nResend:%d\r\nok\r\n' % expected
            begin = time.monotonic()
            assert os.write(fd, request) == len(request)
            answer = b''
            while time.monotonic()-begin < 2:
                answer += read(fd, .02)
                if len(answer.lstrip(b'\0')) >= len(frame):
                    break
            latency = time.monotonic()-begin
            zeros = len(answer)-len(answer.lstrip(b'\0'))
            print(name, 'request', expected, 'response', answer.hex(), 'seconds', round(latency, 6))
            assert latency < 2 and zeros >= 31 and answer[zeros:] == frame
            assert not read(fd, .12)
            print(name, 'captured', expected, previous.hex(), frame.hex(), zeros)
        ack = b'ok %d\r\n' % wire
        assert os.write(fd, ack) == len(ack)
        previous = frame
        if poll:
            os.write(fd, b'T:21.0 /0 B:23.0 /0 @:0 B@:0\r\n')
        if pos == 65552:
            break
        deadline = time.monotonic()+2
        while not decode(buf) and time.monotonic() < deadline:
            buf += read(fd, .05)
        assert decode(buf), (pos, 'missing successor', buf.hex())
        frame, n, _ = decode(buf)
        buf = buf[len(frame):]
    assert polls+moves == 65538 and moves>64000
    print('PASS 65538 frames, G1', moves, 'M105', polls, 'ACK 0 and current N15 replay, seconds', round(time.monotonic()-clock, 3))


def respond(fd, proc, mode):
    due = time.monotonic() + (30 if mode == 'gap' else 14)
    buf = b''
    started = False
    last = None
    identified = False
    while time.monotonic() < due:
        assert proc.poll() is None, ('host exit', proc.returncode)
        buf += read(fd, .1)
        if not started and not buf and due-time.monotonic() < 11:
            os.write(fd, b'start\r\n')
            started = True
        buf = buf.lstrip(b'\0\r\n')
        message = decode(buf)
        if message is None:
            if mode == 'gap' and identified and not buf and time.monotonic() - idle > 1.05:
                os.write(fd, b'wait\r\n')
                idle = time.monotonic()
            continue
        idle = time.monotonic()
        frame, n, m = message
        buf = buf[len(frame):]
        print('host', frame.hex(), 'N', n, 'M', m)
        started = True
        ack = b'ok' + (b' %d' % n if n is not None and m != 110 else b'') + b'\r\n'
        if mode != 'single' and identified and g1(frame):
            if mode == 'wrap':
                return wrap_moves(fd, frame, n, buf)
            return stream_moves(fd, frame, n, buf, mode)
        if (mode == 'single' and identified and last is not None and
                n == last+1 and frame[0] & 128 and m == 221):
            assert not buf and not read(fd, .12), 'extra data before request'
            request = b'Error:Wrong checksum\r\n\r\nResend:%d\r\nok\r\n' % n
            start = time.monotonic()
            assert os.write(fd, request) == len(request)
            answer = b''
            while time.monotonic()-start < 2:
                answer += read(fd, .03)
                if len(answer.lstrip(b'\0')) >= len(frame):
                    break
            latency = time.monotonic()-start
            print('response', answer.hex(), 'seconds', round(latency, 6))
            zeros = len(answer)-len(answer.lstrip(b'\0'))
            assert zeros >= 31 and answer[zeros:] == frame and latency < 2
            assert not read(fd, .12), 'next command before true ACK'
            os.write(fd, ack)
            buf = read(fd, 2)
            deadline = time.monotonic()+1
            while not decode(buf) and time.monotonic() < deadline:
                buf += read(fd, .05)
            print('after ACK', buf.hex())
            assert decode(buf) and decode(buf)[1] == n+1
            print('single captured', n, previous.hex(), frame.hex(), zeros)
            print('PASS one outstanding, byte-identical replay, sync zeros', zeros)
            return
        os.write(fd, ack)
        if m == 115:
            os.write(fd, M115)
            identified = True
        if m == 114:
            os.write(fd, b'X:0.00 Y:0.00 Z:0.00 E:0.00\r\n')
        if m == 105:
            os.write(fd, b'T:21.0 /0 B:23.0 /0 @:0 B@:0\r\n')
        previous = frame
        last = n if frame[0] & 128 and m != 110 else None
    raise AssertionError(('no binary replay target', buf[:64].hex()))


def main():
    assert os.geteuid() and Path('/.dockerenv').exists()
    assert [r.split(':')[0].strip() for r in Path('/proc/net/dev').read_text().splitlines()[2:]] == ['lo']
    assert not any(STORE.iterdir())
    server = ROOT/'bin/RepetierServer'
    assert hashlib.sha256(server.read_bytes()).hexdigest() == '2e0f5e39e2c2982f75a4c28bb3d8bd2c2dd86c8b63771e24490f3d4aa9649950'
    master, slave = pty.openpty()
    tty.setraw(slave)
    device = os.ttyname(slave)
    assert device.startswith('/dev/pts/')
    printer = (ROOT/'extra/projects/projectprinter.xml').read_text()
    printer = printer.replace('project-printer', 'RFX').replace('projectprinter', 'rfx')
    printer = printer.replace('VirtualCartesian', device).replace('>Marlin<', '>Repetier-Firmware<')
    assert all(t in printer for t in (device, '<pingPong>true', '<baudrate>250000', '<inputBufferSize>127'))
    mode, = sys.argv[1:]
    print('mode', mode)
    assert mode in ('single', 'stream', 'short', 'gap', 'damaged', 'wrap')
    config = ROOT/'etc/RepetierServer.xml'
    if mode == 'gap':
        # The stock printer event runs after the initialization sequence.
        moves = '\n'.join(f'G1 X{n / 4:.2f} E{n / 64:.6f} F3600' for n in range(1,257))
        script = ''.join(f'<script name="{event}">{moves}</script>\n' for event in ('connect', 'connectReset'))
        printer = printer.replace('<scripts>', '<scripts>'+script)
        printer = printer.replace('<maxParallelCommands>0', '<maxParallelCommands>6')
        printer = printer.replace('<pingPong>true', '<pingPong>false')
    elif mode == 'wrap':
        assert 'G1 X0.5 E0 F3600' in (ROOT / 'firmware/repetier.xml').read_text()
    elif mode != 'single':
        text = (ROOT / 'firmware/repetier.xml').read_text()
        assert ('G1 X0.0625 E0.00390625 F4500' if mode == 'short' else 'G1 X0.25 E0.015625 F3600') in text
        printer = printer.replace('<pingPong>true', '<pingPong>false')
    (STORE/'configs').mkdir()
    (STORE/'configs/rfx.xml').write_text(printer)
    with open('output', 'w') as log:
        proc = subprocess.Popen([server, '-c', config],
                                stdout=log, stderr=subprocess.STDOUT)
        try:
            respond(master, proc, mode)
        except Exception:
            for path in [Path('output'), *STORE.rglob('*.log')]:
                for line in path.read_text(errors='replace').splitlines()[-70:]:
                    if re.search('error|fatal|exception|port|serial|rfx|device|pts|printer|connect|firmware|script', line, re.I) and not re.search('key|password|token|secret|license', line, re.I):
                        print('diagnostic', line[:180])
            raise
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            os.close(slave)
            os.close(master)


def check_receiver(observations, experiment):
    """Reuse the frozen C++ harness in a temporary directory, no edits in-tree."""
    import tempfile
    fixture = Path(__file__).with_name('task0032_server_receiver.inc')
    with tempfile.TemporaryDirectory() as area:
        stage = Path(area)
        source = Path('reference/tests').resolve()
        (stage/'Repetier').symlink_to(source.parent/'Repetier')
        tests = stage/'tests'
        tests.mkdir()
        for inc in source.glob('serial-*.inc'):
            (tests/inc.name).symlink_to(inc)
        cpp = (source/'serial-protocol.cpp').read_text()
        entry = 'int main(int argc, char** argv) {'
        assert cpp.count(entry) == 1
        hook = '\n    if(argc==8) {UsbSerial::begin(); ServerReplay::check(argv); return 0;}'
        (tests/'serial-protocol.cpp').write_text(cpp.replace(entry, fixture.read_text()+'\n'+entry+hook))
        driver = (source/'serial-protocol.py').read_text()
        mark = '        subprocess.run([str(replay), "m3904-retired-wire"]'
        assert driver.count(mark) == 1
        # Run the existing extraction, instrumentation and compiler settings.
        # The task test invokes only the extra entry point on this separate build.
        driver = driver.split(mark)[0] + '        import shutil\n        shutil.copy(replay, "peer")\nmain()\n'
        (tests/'build.py').write_text(driver)
        subprocess.run([sys.executable, tests/'build.py'], cwd=stage, check=True)
        cases = {'recovery': ('single', 'damaged'), 'wrap': ('wrap', 'reuse'), 'events': ('gap',)}
        for mode in cases[experiment]:
            pattern = rf'^{mode} captured (\d+) ([0-9a-f]+) ([0-9a-f]+) (\d+)(?: (\d+) ([01]))?$'
            (line, prev, window, zeros, count, waited), = re.findall(pattern, observations, re.M)
            assert bool(count) == (mode in ('damaged', 'gap'))
            for packet in (prev, window):
                batch = bytes.fromhex(packet)
                while batch:
                    frame, _, _ = decode(batch)
                    assert frame[0] & 128
                    batch = batch[len(frame):]
            cmd = [stage/'peer', line, prev, window, zeros, count or '1', waited or '0']
            subprocess.run(cmd + [mode], check=True, timeout=5)
            if mode == 'reuse':
                old, = re.findall(r'^same number, original N15 ([0-9a-f]+)$', observations, re.M)
                assert old != window and decode(bytes.fromhex(old))[1] == int(line)
                subprocess.run(cmd + [old], check=True, timeout=5)


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == 'receiver':
        check_receiver(Path(sys.argv[2]).read_text(), sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == 'prepare':
        prepare(Path(sys.argv[2]))
    else:
        main()
