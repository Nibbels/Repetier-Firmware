"""Compare complete integer and float endpoints of paired source fixtures, including nonzero predecessor entry."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def run(tree):
    test=(tree/'tests/task0032-queue-junction.py').read_text()
    root='ROOT=Path(__file__).resolve().parents[1]'
    assert test.count(root)==1
    test=test.replace(root,'ROOT=Path('+repr(str(tree.resolve()))+')')
    needle='        MotionPlanner::prepareStepProfile(p);\n        Printer::extrusionOutput.enabled=i&1;'
    assert test.count(needle)==1
    test=test.replace(needle,'''        // Half the seeds retain the ordinary stopped entry. Others supply a
        // known assigned predecessor entry, as if an earlier pair prepared it.
        if (i&2) p.lookahead.startSpeed=p.fullSpeed*(float(i%32)/32.0f);
'''+needle)
    needle='        check(p,n,a,b);'
    assert test.count(needle)==1
    emit='''        for(const PrintLine* slot:{&p,&n}) {
            const auto& sp=slot->stepProfile;
            std::printf("pair %a,%a,%a,%u,%u,%u,%u,%u,%d,%d,%d\\n",
                double(slot->lookahead.startSpeed),double(slot->lookahead.endSpeed),
                double(slot->lookahead.maxJunctionSpeed),unsigned(sp.vMax),unsigned(sp.vStart),unsigned(sp.vEnd),
                unsigned(sp.accelSteps),unsigned(sp.decelSteps),slot->ready,slot->startFixed,slot->endFixed);
        }
'''
    test=test.replace(needle,emit+needle)
    with tempfile.TemporaryDirectory() as tmp:
        script=Path(tmp)/'probe.py'
        script.write_text(test)
        result=subprocess.run([sys.executable,script],capture_output=True,check=True)
    rows=[s for s in result.stdout.splitlines(keepends=True) if s.startswith(b'pair ')]
    assert len(rows)==40000
    return b''.join(rows)


if __name__=='__main__':
    parent,candidate=(run(Path(p)) for p in sys.argv[1:3])
    assert parent==candidate
    print(json.dumps(dict(pairStates=20000,checkedSlots=40000,sha256=sha256(parent).hexdigest())))
