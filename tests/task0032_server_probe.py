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


def settings():
    """For the second test only, extend connection commands in volatile storage."""
    site = Path('/tmp/site')
    site.mkdir()
    for path in ROOT.iterdir():
        if path.name != 'firmware':
            (site / path.name).symlink_to(path)
    fw = site / 'firmware'
    fw.mkdir()
    for path in (ROOT / 'firmware').iterdir():
        if path.name != 'repetier.xml':
            (fw / path.name).symlink_to(path)
            continue
        xml = path.read_text()
        assert xml.count('</connectionCommands>') == 1
        moves = [f'G1 X{n / 4:.2f} E{n / 64:.6f} F3600' for n in range(1, 257)]
        (fw / path.name).write_text(xml.replace('</connectionCommands>',
                                                '\n'.join(moves) + '\n</connectionCommands>'))
    src = (ROOT / 'etc/RepetierServer.xml').read_text()
    cfg = Path('/tmp/fixture.xml')
    cfg.write_text(src.replace(f'>{ROOT}/<', f'>{site}/<'))
    return cfg


def g1(frame):
    """Recognize the fixture's numbered X/E/F motion and verify its fields."""
    if frame[0] & 128:
        import struct
        f = int.from_bytes(frame[:2], 'little')
        if f == 0x1cd and frame[4] == 1:
            return struct.unpack('<fff', frame[5:-2])
        if f == 0x11cd and frame[2:4] == b'\0\0' and frame[6:8] == b'\1\0':
            return struct.unpack('<fff', frame[8:-2])


def stream_moves(fd, frame, n, buf, gap):
    """ACK immediately on a PTY. No actual 250000 baud wire or AVR delays here."""
    first = n
    start = time.monotonic()
    largest = offered = acked = 0
    resends = 0
    previous = None
    for i in range(1, 257):
        assert n == first+i-1 and g1(frame) == (i/4, i/64, 3600.), (i, n, frame.hex())
        largest = max(largest, len(frame)+len(buf))
        offered += len(frame)
        if i == 33 and gap:
            # Drop a complete command at the peer and present the successor.
            # No USART flags: physical errors have a separate terminal policy.
            deadline = time.monotonic()+.12
            while time.monotonic() < deadline:
                buf += read(fd, .01)
            sent = frame + buf
            print('non-ACKed bytes before gap', len(sent))
            assert 0 < len(buf) and len(sent) <= 127
            largest = max(largest, len(sent))
            covered = 0
            rest = sent
            while rest:
                original, number, _ = decode(rest)
                assert number == n+covered
                assert g1(original) == ((i+covered)/4, (i+covered)/64, 3600.)
                rest = rest[len(original):]
                covered += 1
            assert covered >= 2
            ask = b'\r\nResend:%d\r\nok\r\n' % n
            began = time.monotonic()
            assert os.write(fd, ask) == len(ask)
            answer = b''
            while time.monotonic()-began < 2:
                answer += read(fd, .02)
                if len(answer.lstrip(b'\0')) >= len(frame):
                    break
            latency = time.monotonic()-began
            zeros = len(answer)-len(answer.lstrip(b'\0'))
            print('gap response', answer.hex(), 'seconds', round(latency, 6))
            assert latency < 2 and zeros >= 31 and answer[zeros:].startswith(frame)
            print('gap captured', n, previous.hex(), sent.hex(), zeros, covered)
            resends += 1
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
    print('PTY G1 256', 'first N', first, 'last N', n, 'peak read before ACK', largest,
          'offered', offered, 'unique ACKed', acked, 'seconds', round(elapsed, 6),
          'offered B/s', round(offered/elapsed), 'ACKed B/s', round(acked/elapsed))
    assert resends == int(gap)
    print('PASS 256 unique G1, exact coordinates, gap replays', resends)


def respond(fd, proc, mode):
    due = time.monotonic() + 24
    buf = b''
    started = False
    last = None
    identified = False
    while time.monotonic() < due:
        assert proc.poll() is None, ('host exit', proc.returncode)
        buf += read(fd, .1)
        if not started and not buf and due-time.monotonic() < 21:
            os.write(fd, b'start\r\n')
            started = True
        buf = buf.lstrip(b'\0\r\n')
        message = decode(buf)
        if message is None:
            continue
        frame, n, m = message
        buf = buf[len(frame):]
        print('host', frame.hex(), 'N', n, 'M', m)
        started = True
        ack = b'ok' + (b' %d' % n if n is not None and m != 110 else b'') + b'\r\n'
        if mode != 'single' and identified and g1(frame):
            return stream_moves(fd, frame, n, buf, mode == 'gap')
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
    assert mode in ('single', 'stream', 'gap')
    config = ROOT/'etc/RepetierServer.xml'
    if mode != 'single':
        config = settings()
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
                    if re.search('error|fatal|exception|port|serial|rfx|device|pts|printer', line, re.I) and not re.search('key|password|token|secret|license', line, re.I):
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


if __name__ == '__main__':
    main()
