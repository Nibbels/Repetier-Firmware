"""Task-private exact-image mesh replay reproduction support.

Canonical CI still executes its unchanged full replay matrix. The small
source bundle is emitted BEFORE new live replay execution so a failure
retains its own interpreter and observer sources. The standalone command
is an optional local diagnostic, not CI acceptance or a release proof.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[2]


def bundle(evidence, tested_sha):
    assert json.loads((evidence/'summary.json').read_text())['sha']==tested_sha
    paths=sorted((ROOT/'tools/task0032').glob('*.py')) + [
        ROOT/'research/task0032-step-output/linked_timer1.py',
        ROOT/'tools/avr-motion-diagnostics/linked_motion.py',
        ROOT/'Repetier/Ui.h',
    ]
    assert len(paths)==len(set(paths)) and all(p.is_file() for p in paths)
    manifest=dict(testedMerge=tested_sha,files={})
    out=evidence/'task0032/mesh-live-source.zip'
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for path in paths:
            relative=path.relative_to(ROOT).as_posix()
            data=path.read_bytes()
            manifest['files'][relative]=hashlib.sha256(data).hexdigest()
            z.writestr(relative,data)
        z.writestr('mesh-live-source-manifest.json',json.dumps(manifest,indent=2)+'\n')
    print('Mesh live source bundle',tested_sha,hashlib.sha256(out.read_bytes()).hexdigest(),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence',required=True,type=Path)
    p.add_argument('--board',required=True,choices=('RF1000','RF2000','RF2000v2','RF2000-X44'))
    p.add_argument('--out',required=True,type=Path)
    a=p.parse_args()
    # Do not publish a stale successful diagnostic when rerun fails.
    a.out.unlink(missing_ok=True)
    spec=importlib.util.spec_from_file_location('debt',Path(__file__).with_name('advance-debt-linked.py'))
    debt=importlib.util.module_from_spec(spec);spec.loader.exec_module(debt)
    el=debt.load_energy()
    from foreground_fixture import required_layout
    from dms_foreground import required_layout as dms_layout
    from command_foreground import required_layout as command_layout
    from planner_foreground import required_layout as planner_layout
    from mesh_live_linked import replay_mesh_live
    evidence=a.evidence.resolve();board=a.board
    with tempfile.TemporaryDirectory() as d:
        archive=Path(d)/'firmware.zip'
        sha,meta=el.sl.evidence(evidence,archive)
        irq=json.loads((evidence/'task0032/irq-cpu.json').read_text())
        transport=json.loads((evidence/'task0032/linked-transport.json').read_text())
        assert irq['testedMerge']==transport['candidate_sha']==sha
        bi,bt=irq['boards'][board],transport['boards'][board]
        assert bi['17']['conditionalOwnCpuBudget']['elfSha256']==bt['elf_sha256']==meta[board]['elf_sha256']
        mod=el.load_interpreter(evidence)
        el.original_layout(evidence/board/'build/Repetier.ino.elf',
            {**required_layout(board),**dms_layout(),**command_layout(),**planner_layout()})
        img=mod.Image(archive,board)
        rows=replay_mesh_live(mod,img,bi,bt)
    debt.write_report(a.out,dict(scope=__doc__,candidate_sha=sha,board=board,
        metadata=meta[board],meshLiveServiceCases=rows,releaseProof=False))


if __name__=='__main__':main()
