"""Append one ordinary, credited G1 to two Solo traces through its last UDR read."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

import joint_auto
import joint_dated
import joint_extra
import joint_packet_log as logs
import joint_three
import joint_z
import packet_phase as pp
from joint_reach_capture import validate
from uart_sweep import WIRE, append

# Final previous ACK, host receipt, first free byte completion, next RX slot.
CASES = {
    'phase29': (27545600, 27552000, 31850467, 31851612),
    'x45': (27369088, 27376000, 28966692, 28967749),
}


class Finished(Exception):
    pass


def extend(host, now, name):
    ack, poll, ready, slot = CASES[name]
    start = ready-616-320
    if pp.child is not None or now < start-4000:
        return
    assert start-4000 <= now < start
    assert host.credit == 127 and host.frame_period == 14080
    assert len(host.scheduled) == len(host.received) == 256 and not host.outstanding
    assert (host.received[-1]['wireComplete'], host.received[-1]['receivedAt']) == (ack, poll)
    assert poll < now and not host.pending
    assert sha256(b''.join(host.frames)).hexdigest() == WIRE[98]
    rx = host.rx
    assert rx.last_cycle <= now and len(rx.reads) == 5632
    assert not rx.fifo and not rx.shift and not rx.pending_read and not rx.events
    print('APPEND', name, ack, poll, now, start, flush=True)
    print('PACKET', 256, 'wireACK', ack, 'queued', now, 'first', start, 'delay', None, flush=True)
    worst, unique = [], set()
    for delay in range(640):
        rd, wr = os.pipe()
        pid = os.fork()
        if not pid:
            os.close(rd)
            pp.case = 256, delay
            pp.child = rx, start, delay, wr
            append(host, now, start+delay)
            assert host.outstanding == 22 and rx.next_event == start+delay
            return
        os.close(wr)
        _, code = os.waitpid(pid, 0)
        with os.fdopen(rd, 'rb') as f:
            assert code == 0, (name, delay, code)
            reads = tuple(json.load(f))
        assert len(reads) == 22 and all(a < b for a,b in zip(reads, reads[1:]))
        if delay == 320:
            assert reads[0] == slot+33
        unique.add(reads)
        slacks = [start+delay+616+640*i+1280-t for i,t in enumerate(reads)]
        assert 0 < min(slacks) and max(slacks) <= 1247
        worst.append((min(slacks), delay, 5632+slacks.index(min(slacks))))
        print('READS', delay, *reads, flush=True)
    print('SWEEP', 256, len(worst), len(unique), 'baseline', worst[0],
          'worst', min(worst), 'releaseProof=False', flush=True)
    raise Finished


def run(name):
    archive, folder = Path(sys.argv.pop()), Path(sys.argv.pop())
    validate(folder, archive)
    print('ARDUINO SOLO', joint_dated.ELF, flush=True)
    original = joint_z.observe

    @contextmanager
    def watch():
        from mesh_host_credit import CreditHost
        observe = CreditHost.observe

        def wire(host, now, tx):
            observe(host, now, tx)
            extend(host, now, name)

        with original() as epochs, pp.protect(), patch.object(CreditHost, 'observe', wire):
            yield epochs

    with patch.dict(joint_auto.PINS, joint_dated.PINS), patch.object(joint_auto, 'local_root', folder), \
         patch.object(joint_extra, 'replace_inputs', joint_auto.replace_inputs), patch.object(joint_z, 'observe', watch):
        try:
            joint_z.run(*joint_three.ALL_TRACES[name], sweep='local-whole')
        except Finished:
            assert pp.child is None
            return
    raise AssertionError('missing appended packet')


def audit(path, entry_pc="0x955c"):
    lines = path.read_text().splitlines()
    entry, = [l for l in lines if l.startswith('APPEND ')]
    name = entry.split()[1]
    ack, poll, queued, start = map(int,entry.split()[2:])
    a, p, ready, slot = CASES[name]
    assert (ack, poll, start) == (a,p,ready-936) and ack < poll < queued < start
    row = (joint_three.ALL_TRACES[name][0], 256, ack, poll, queued, start, 0)
    with patch.dict(logs.SWEEPS, N271=row), patch.object(logs, 'IMAGE', joint_dated.FLASH):
        result = logs.audit('N271', lines, entry=entry_pc)
        logs.controls('N271', lines, entry=entry_pc)
    cut, = [l for l in lines if l.startswith('READS 320 ')]
    assert int(cut.split()[2]) == slot+33
    print(name, 'N271', result, 'prefix age', slot+33-ready, 'controls', 5,
          'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (2, 8):
        raise SystemExit('Supply FW OBS CI2992 SHA2992 prepared-Solo-dir CI2994 phase29|x45, or one output log')
    if len(sys.argv) == 2:
        audit(Path(sys.argv[1]))
    else:
        key = sys.argv.pop()
        assert key in CASES
        run(key)
