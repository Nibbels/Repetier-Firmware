"""Run the original 20 kB/s finite control with observed vector spans."""
import json
from pathlib import Path
import sys
from nested_e_linked import replay_joint_sustained_rx
from g1_stream_linked import load_inputs

if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source, archive, board, case, output = sys.argv[1:]
    assert case == 'wire'
    mod, img, _, irq, transport, provenance = load_inputs(Path(source), Path(archive), board)
    rows = replay_joint_sustained_rx(mod, img, irq, transport)
    assert rows
    Path(output).write_text(json.dumps(rows))
    print(board, case, len(rows), flush=True)
