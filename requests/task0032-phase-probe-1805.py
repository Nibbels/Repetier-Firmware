"""One-shot phase-only diagnostic on the already qualified #1805 images.
No build and no substitute for canonical checks. Reuse the linked interpreter.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

BASELINE = "da0e29e638a9ce7083bc99d806a31870acbc1fb2"
PROBE = "14b6c358d05db36b90c81de48a4099c2b5e2862e"
ARTIFACT = 15672759720
DIGEST = "e4d947cc7f24ed5fd51f30f5a36aef0a1c62a316b3cad480110dbc246263565e"
REPO = "Nibbels/Repetier-Firmware"
source = Path("probe-source").resolve()
assert subprocess.check_output(["git","-C",str(source),"rev-parse","HEAD"],text=True).strip()==PROBE
directory=source/"tools/task0032"
sys.path.insert(0,str(directory))
from nested_e_linked import trial, replay_initial_timer_phase
from advance_chain_linked import MotionPathCharge

def sha(data):
    return hashlib.sha256(data).hexdigest()

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/"evidence"
    original=subprocess.check_output(["gh","api",f"repos/{REPO}/actions/artifacts/{ARTIFACT}/zip"])
    assert sha(original)==DIGEST
    archive=Path(tmp)/"original.zip"
    archive.write_bytes(original)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        summary=json.loads(z.read("summary.json"))
        assert summary["sha"]==BASELINE and not summary["failures"]
        for board,t in summary["targets"].items():
            for n,d in {"Repetier.ino.elf":t["elf_sha256"],"firmware.map":t["map_sha256"],**t["image_sha256"]}.items():
                assert sha(z.read(board+"/build/"+n))==d
        z.extractall(root)
    spec=importlib.util.spec_from_file_location("energy",directory/"current-direct-energy-linked.py")
    el=importlib.util.module_from_spec(spec);spec.loader.exec_module(el)
    el.FAST_PROFILE=el.COMPACT=el.QUEUE_ENERGY=True
    el.sl.LAYOUT["ExtrusionOutput"]=(17,{"pendingSteps_":0,"leadSteps_":2,
        "relaxTicks_":4,"stepInterval_":5,"cooldownRemaining_":9,
        "direction_":13,"draining_":14,"advanceEnabled_":15,"inhibitMask_":16})
    mod=el.load_interpreter(root)
    subset=Path(tmp)/"firmware.zip"
    tested,metadata=el.sl.evidence(root,subset)
    assert tested==BASELINE
    irq=json.loads((root/"task0032/irq-cpu.json").read_text())
    assert irq["testedMerge"]==tested
    prior=json.loads((root/"task0032/linked-advance-debt.json").read_text())
    result=dict(baselineSha=tested,probeSha=PROBE,originalArchiveSha256=DIGEST,
                originalArtifact=ARTIFACT,boards={},releaseProof=False)
    out=Path("phase-probe-results.json")
    for board in el.sl.lt.BOARDS:
        img=mod.Image(subset,board)
        q=irq["boards"][board]
        assert q["17"]["conditionalOwnCpuBudget"]["elfSha256"]==metadata[board]["elf_sha256"]
        old,=[x for x in prior["boards"][board]["stableCmpChainCases"]
              if x["maximum"]==5000 and x["stableCmpTarget"]==-32 and not x["deferSregRestore"]]
        baseline=trial(mod,img,MotionPathCharge(q),((192,192,1,1310),)*3,5000,
                       419430/(1<<23),True,40 if board=="RF2000v2" else 36,False,-32,
                       phase_probe=True)
        for k in ("elapsedCycles","maximumCompareResponseCycles","maximumAtomicPending",
                  "physicalRises","completedSlots","cmpPhysicalRises","nestedEInvocations"):
            assert baseline[k]==old[k],(board,k,baseline[k],old[k])
        a=baseline["observedRxNoSelectionGaps"]["longestNoSelectionOpportunity"]
        b=old["observedRxNoSelectionGaps"]["longestNoSelectionOpportunity"]
        assert all(a[k]==b[k] for k in ("start","end","cycles","vectorEntry")),(board,a,b)
        result["boards"][board]=replay_initial_timer_phase(mod,img,q,[baseline])
        out.write_text(json.dumps(result,indent=2)+"\n")
        print(board,[(x["initialPhase"],x["gap"]["cycles"],x["gap"]["timer1OwnCycles"],
                       x["gap"]["nestedEOwnCycles"]) for x in result["boards"][board]["cases"]],flush=True)
