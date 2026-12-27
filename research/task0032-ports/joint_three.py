"""Solo traces, startup phase comparisons and two credited packet sweeps.

The CI archive supplies the reference inputs. All executed instructions
in the trial come from the automatically linked three-opening program.
Run a single case per process, with Python assertions enabled.
"""
from pathlib import Path
import sys
from unittest.mock import patch

import joint_z
import joint_extra
import joint_auto
import packet_phase as pp
from solo_chain import first_batch
from timer3_prefix import CANDIDATE, IMAGES

# (knot, B residue or None for initial zero, q, compensation phase)
TRACES = {f"zero{x}": (x, None, None, 0) for x in (17, 18, 19, 20, 45, 47)}
TRACES.update({
    "x8": (8, 0, 14528, 0),
    "x19": (19, 0, 14528, 0),
    "x19r": (19, 0, 15296, 0),
    "x45": (45, 768, 14528, 0),
    "x47": (47, 512, 14528, 0),
    "x47r": (47, 512, 15296, 0),
    "phase29": (19, 0, 14528, 29),
    "phase91": (19, 0, 14528, 91),
})

# Keep the original 14 traces intact. The uncalibrated boot has a
# different phase on the new link. Project this timing only, never a
# heater grant or a working PID configuration from an uncalibrated boot.
RECOVERY_TRACES = {"cold19": (19, 0, 15040, 0), "cold47": (47, 512, 15040, 0)}
ALL_TRACES = TRACES | RECOVERY_TRACES

# Actual wire ACK, poll completion, enqueue and first available clock
# for each changed history. Keep the 13024 cycles of additional host
# delay for N106. N169 now queues one clock after its host poll.
SWEEPS = {
    "N106": (8, 91, 11135680, 11136000, 11136000, 11136001, 13024),
    "N169": (19, 154, 17264000, 17280000, 17280001, 17280002, 0),
}


def check_origins():
    # Reject disagreement between the timer projection and the E/ADC
    # observer before starting the long instruction replay.
    for _, prior, q, _ in ALL_TRACES.values():
        origin = joint_z.projection(prior, q) if prior is not None else 0
        assert first_batch(origin) == ((q-4160) if q else 0, 4096-(prior or 0))


def run(name):
    check_origins()
    with patch.object(joint_extra, "replace_inputs", joint_auto.replace_inputs):
        if name in ALL_TRACES:
            joint_z.run(*ALL_TRACES[name], sweep="local-whole")
            return
        knot, packet, ack, poll, queued, first, pause = SWEEPS[name]
        original = pp.choose

        def select(host, now, begin):
            assert pp.case == (packet, None)
            assert host.outstanding == 110 and (now, begin) == (queued, first)
            credit = host.received[packet-5]
            assert (credit["wireComplete"], credit["receivedAt"]) == (ack, poll)
            print("CREDIT", now, begin, host.outstanding, credit, "EXTRA", pause, flush=True)
            return original(host, now, begin + pause)

        with patch.object(pp, "choose", select):
            joint_z.run(knot, 0, 14528, sweep="local-sweep", local_packet=packet)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 7 or sys.argv[-1] not in ALL_TRACES | SWEEPS:
        raise SystemExit("Supply #2992 firmware, observer, archive, SHA-256, build root, "
                         "and one of " + ", ".join(ALL_TRACES | SWEEPS))
    assert IMAGES[sys.argv[4]] is CANDIDATE
    name = sys.argv.pop()
    joint_auto.local_root = Path(sys.argv.pop()).resolve()
    run(name)
