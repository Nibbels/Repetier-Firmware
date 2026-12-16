"""Probe the vendor's free Linux host via an isolated PTY, never a printer.

The firmware peer is synthetic. Use the private task workflow with no
network, empty volatile storage and no attached devices. No installation,
persistent settings, activation, host API, serial hardware or binary uploads.
"""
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


def respond(fd, proc):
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
        if identified and last is not None and n == last+1 and frame[0] & 128 and m in (355, 360, 539):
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
    (STORE/'configs').mkdir()
    (STORE/'configs/rfx.xml').write_text(printer)
    with open('output', 'w') as log:
        proc = subprocess.Popen([server, '-c', ROOT/'etc/RepetierServer.xml'],
                                stdout=log, stderr=subprocess.STDOUT)
        try:
            respond(master, proc)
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
