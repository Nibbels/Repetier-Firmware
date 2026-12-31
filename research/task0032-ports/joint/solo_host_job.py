"""Portable input and receiver for the RF2000-X44 server comparison."""
from functools import reduce
from operator import xor
from pathlib import Path
import struct
import sys

if __package__:
    from . import solo_contour_job as job
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import solo_contour_job as job

MOVES=tuple(job.path(3317))
M115=(b'FIRMWARE_NAME:Repetier_2.04.00 COMPILED:Dec 27 2026 '
      b'FIRMWARE_URL:https://github.com/Nibbels/Repetier-Firmware '
      b'PROTOCOL_VERSION:1.0 MACHINE_TYPE:RF2000 EXTRUDER_COUNT:1 REPETIER_PROTOCOL:3\r\n')


def commands():
    for axis,value,e in MOVES:
        extra='' if e is None else f' E{e/64:.6f}'
        yield f'G1 {axis}{value/100:.2f}{extra} F{300 if axis=="Z" else 5880}'
    yield from ('M400','M114','M104 S0')


def expected(i):
    axis,value,e=MOVES[i]
    fields=8<<'XYZ'.index(axis)
    payload=struct.pack('<f',value/100)
    if e is not None:
        fields|=64
        payload+=struct.pack('<f',e/64)
    return 0x185|fields,payload+struct.pack('<f',300 if axis=='Z' else 5880)


def verify_move(frame,n,i):
    """Check all numerical fields after conversion by the server, not just N."""
    flags,data=expected(i)
    for version,header in ((1,struct.pack('<HHB',flags,n,1)),
                           (2,struct.pack('<HHHH',flags|4096,0,n,1))):
        body=header+data
        if frame[:-2]==body:
            a=sum(body)%255
            b=sum(j*v for j,v in enumerate(reversed(body),1))%255
            if frame[-2:]==bytes((a,b)):
                return version
    raise ValueError('Different G1',i+1,n,frame.hex(),flags,data.hex())


def format_name(frame):
    if frame[0]&128:
        return 'V2' if frame[1]&16 else 'V1'
    body,check=frame.rstrip(b'\r\n').rsplit(b'*',1)
    if reduce(xor,body,0)!=int(check):
        raise ValueError('Bad ASCII checksum')
    return 'ASCII'
