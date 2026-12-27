"""Reproduce the N169 SRAM capture and reconcile the host credit at its cut.

Same arguments and output as solo_endpoint_trip.py. Only the exact modeled
sender is covered, not a physical USB bridge or its buffering.
"""
from hashlib import sha256
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import joint_trip
import solo_endpoint_trip

MOTION = '385f35ddc926048c26de0a21d728e27bb891c737e42550a2a3534425920970e3'


def packet(line):
    b = struct.pack('<HHHHfff', 4557, 0, line, 1, (line-14)/5, (line-14)/80, 5880)
    return b+bytes((sum(b)%255, sum((20-i)*x for i, x in enumerate(b))%255))


def check(host, cut):
    assert host.now == cut == 17354799
    assert host.credit == 127 and host.outstanding == 110
    acks = host.received
    sent = host.scheduled
    assert len(acks) == host.ack_line == 150 and not host.pending and not host.ack_byte
    assert len(sent) == 155 and len(host.frames) > 155
    assert acks[-1] == dict(line=150, wireComplete=17264000, receivedAt=17280000, bytes=22)
    assert [a['line'] for a in acks] == list(range(1, 151))
    assert [s['line'] for s in sent] == list(range(1, 156))
    assert all(a['bytes'] == 22 and a['wireComplete'] < a['receivedAt'] <= cut for a in acks)
    assert all(s['bytes'] == 22 and s['lastFrameComplete'] < cut for s in sent)
    assert sum(s['bytes'] for s in sent)-sum(a['bytes'] for a in acks) == host.outstanding
    assert sent[-1] == dict(line=155, queued=17280001, wireStart=17280002, bytes=22, lastFrameComplete=17294058)
    assert list(host.frames[150:156]) == [packet(n) for n in range(165, 171)]
    assert host.credit-host.outstanding == 17 < len(host.frames[155])
    rx = host.rx
    assert not rx.events and not rx.dropped
    assert len(rx.frames) == len(rx.reads) == 3410
    assert [u['id'] for u in rx.reads] == list(range(3410))
    assert bytes(u['value'] for u in rx.reads[-110:]) == b''.join(packet(n) for n in range(165, 170))
    assert [(u['id'], u['status']) for u in rx.reads[-110:] if u['status']] == [(3391, 8)]
    assert rx.reads[-1]['readComplete'] == 17294526 < cut
    assert all(a['complete'] == b['complete'] and a['value'] == b['value'] and
               a['complete'] < b['readComplete'] <= cut for a, b in zip(rx.frames, rx.reads, strict=True))
    print('HOST_CUT', cut, 'scheduled', len(sent), 'acknowledged', len(acks),
          'last_read', rx.reads[-1]['readComplete'], 'remaining_credit', host.credit-host.outstanding,
          'next_packet', len(host.frames[155]), 'releaseProof=False', flush=True)


def capture(path):
    original = joint_trip.configure

    def observe(host, begin, mode, done):
        def finish(report):
            if mode == 'dor':
                check(host, report['returned'])
            return done(report)
        return original(host, begin, mode, finish)

    root = Path(sys.argv.pop()).resolve()
    with patch.object(joint_trip, 'configure', observe):
        solo_endpoint_trip.capture(root, path)
    assert sha256(path.read_bytes()).hexdigest() == MOTION


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 7:
        raise SystemExit('Supply FW2992 OBS ZIP2992 SHA2992 prepared-Solo-dir new-SRAM-file')
    capture(Path(sys.argv.pop()).resolve())
