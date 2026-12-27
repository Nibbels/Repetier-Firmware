"""Reproduce the prefix bound on zero17 with one extra ACK poll before N138."""
from pathlib import Path
import sys
from unittest.mock import patch

import joint_auto
import joint_dated
import joint_extra
import joint_packet_log as logs
import joint_z
import packet_phase as pp
from joint_reach_capture import validate
from timer3_prefix import CANDIDATE, IMAGES

ACK, POLL, START, CRITICAL = 14150848, 14154560, 14154727, 14155047


def run():
    archive = Path(sys.argv.pop())
    folder = Path(sys.argv.pop())
    validate(folder, archive)
    assert IMAGES[sys.argv[4]] is CANDIDATE
    print("ARDUINO SOLO", joint_dated.ELF, flush=True)
    original = pp.choose

    def choose(host, now, first):
        assert pp.case == (123, None) and host.outstanding == 110
        ack = host.received[118]
        assert (ack['wireComplete'], ack['receivedAt']) == (ACK, POLL)
        assert POLL <= now < first <= START and first == now+1
        assert host.scheduled[-1]['wireStart'] == 14064001
        print("CREDIT138", ACK, POLL, now, first, START-first, flush=True)
        return original(host, now, START)

    with patch.dict(joint_auto.PINS, joint_dated.PINS), patch.object(joint_auto, 'local_root', folder), \
         patch.object(joint_extra, 'replace_inputs', joint_auto.replace_inputs), patch.object(pp, 'choose', choose):
        joint_z.run(17, None, None, sweep='local-sweep', local_packet=123, local_poll=POLL)


def audit(path, entry_pc="0x955c"):
    lines = path.read_text().splitlines()
    receipt, = [l for l in lines if l.startswith('CREDIT138 ')]
    ack, poll, queued, first, delay = map(int, receipt.split()[1:])
    assert (ack, poll) == (ACK, POLL) and poll <= queued < first == queued+1
    assert delay >= 0 and first+delay == START
    row = (17, 123, ack, poll, queued, first, delay)
    with patch.dict(logs.SWEEPS, N138=row), patch.object(logs, 'IMAGE', joint_dated.FLASH):
        result = logs.audit('N138', lines, entry=entry_pc)
        logs.controls('N138', lines, entry=entry_pc)
    assert CRITICAL-START == 320 and CRITICAL+616 == 14155663
    cut, = [l for l in lines if l.startswith('READS 320 ')]
    assert int(cut.split()[2]) == 14156700+33
    print('N138', result, 'prefix age', 14156700+33-14155663, 'controls', 5,
          'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (2, 7):
        raise SystemExit('Supply FW OBS CI2992 SHA2992 prepared-Solo-dir CI2994, or one output log')
    if len(sys.argv) == 2:
        audit(Path(sys.argv[1]))
    else:
        run()
