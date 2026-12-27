"""Reproduce the N106 RX loss on the local two-opening RF2000-X44 build.

Run with the four joint_z inputs and the parent of RF2000-X44 from
joint_gate.prepare + build_p0_candidate. Stop after the loss observation
window. Never count an expected loss as a passing transport test.
"""
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

import joint_extra
import joint_fault
import joint_z
import packet_phase as pp
from timer3_prefix import CANDIDATE, IMAGES

PACKET = 91
EXTRA = 13024


def choose(host, now, begin):
    assert pp.case == (PACKET, None) and pp.child is None
    assert len(host.scheduled) == PACKET and host.frame_period == 14080
    assert len(host.rx.frames) == 22 * PACKET and host.credit == 127
    assert 22 <= host.outstanding <= 110
    ack = host.received[PACKET - 5]
    assert ack["wireComplete"] == 11134016 < ack["receivedAt"] <= now == 11136000
    assert begin == 11136001 and begin >= host.scheduled[-1]["wireStart"] + 14080
    start = begin + EXTRA
    print("SPLIT", now, begin, start, host.outstanding, flush=True)
    edges = [447, 443, 444, 493, 494, 516, 517, 518]
    for d in edges + [n for n in range(640) if n not in edges]:
        rd, wr = os.pipe()
        pid = os.fork()
        if not pid:
            os.close(rd)
            joint_fault.observe(host.rx, start, d, wr, index=22 * PACKET,
                                since=11156300, cutoff=11161300, limit=11167300)
            return start + d
        os.close(wr)
        _, code = os.waitpid(pid, 0)
        with os.fdopen(rd, "rb") as f:
            assert code == 0, (d, code)
            row = json.load(f)
        print("WITNESS", d, json.dumps(row), flush=True)
    raise pp.Complete


def run():
    assert IMAGES[sys.argv[4]] is CANDIDATE
    joint_extra.local_root = Path(sys.argv.pop()).resolve()
    with patch.object(pp, "choose", choose):
        joint_z.run(8, 0, 14528, sweep="local-sweep", local_packet=PACKET)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 6:
        raise SystemExit("Supply firmware, observer, archive, SHA-256 and two-opening build root")
    run()
