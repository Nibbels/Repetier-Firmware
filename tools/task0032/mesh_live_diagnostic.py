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
    p.add_argument('--credit',choices=('63','63-tail','127','overcredit'),help='one explicitly declared case; default full mesh-only matrix')
    p.add_argument('--measured',choices=('down','up'),help='one explicitly declared measured-slot case')
    p.add_argument('--active-cmp',choices=('down','partial-up'),help='one explicitly declared active CMP case')
    p.add_argument('--cmp-pair',action='store_true',help='one continuous DOWN/UP active CMP pair')
    p.add_argument('--powered',action='store_true',help='one explicitly declared positive heater case')
    p.add_argument('--accessory',choices=('X19 On','X44 Auto'),help='single-tool panel setting for --powered')
    p.add_argument('--short-reserve',type=int,choices=(4,6,7,8),help='one explicitly declared short queue tail case')
    p.add_argument('--powered-fault',choices=('M112','sticky-FE'),help='terminal admission with actual positive heater')
    p.add_argument('--fault',choices=('M112','sticky-FE'),help='one explicitly declared terminal admission case')
    p.add_argument('--control-order',choices=('early','late'),default='early')
    a=p.parse_args()
    if a.accessory and (not a.powered or a.board!='RF2000-X44'):
        p.error('--accessory requires --powered on the RF2000 single-tool build')
    if sum(v is not None for v in (a.credit,a.fault,a.measured,a.active_cmp,a.powered_fault,a.short_reserve))+int(a.powered)+int(a.cmp_pair)>1:p.error('choose at most one mesh case')
    # Do not publish a stale successful diagnostic when rerun fails.
    a.out.unlink(missing_ok=True)
    spec=importlib.util.spec_from_file_location('debt',Path(__file__).with_name('advance-debt-linked.py'))
    debt=importlib.util.module_from_spec(spec);spec.loader.exec_module(debt)
    el=debt.load_energy()
    from foreground_fixture import required_layout
    from dms_foreground import required_layout as dms_layout
    from command_foreground import required_layout as command_layout
    from planner_foreground import required_layout as planner_layout
    from mesh_live_linked import replay_mesh_live, replay_mesh_case, replay_mesh_overcredit, measured_profile_case
    from mesh_fault_linked import replay_fault_case
    from mesh_active_cmp import replay_active_cmp
    from mesh_cmp_pair import replay_cmp_pair
    from mesh_powered import replay_powered
    from mesh_short_reserve import replay_short_reserve, replay_short_reserve_matrix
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
        if a.short_reserve is not None:
            rows=replay_short_reserve(mod,img,bi,bt,a.short_reserve,a.control_order)
            a.out.write_text(json.dumps(rows))
            return
        if a.powered:
            rows=replay_powered(mod,img,bi,bt,a.control_order,accessory=a.accessory)
            a.out.write_text(json.dumps(rows))
            return
        if a.cmp_pair:
            rows=replay_cmp_pair(mod,img,bi,bt,a.control_order)
            a.out.write_text(json.dumps(rows))
            return
        if a.active_cmp is not None:
            rows=replay_active_cmp(mod,img,bi,bt,a.active_cmp,a.control_order)
            a.out.write_text(json.dumps(rows))
            return
        if a.measured is not None:
            rows=replay_mesh_case(mod,img,bi,bt,127,a.control_order,measured_profile_case(a.measured))
            a.out.write_text(json.dumps(rows))
            return
        if a.powered_fault is not None:
            rows=replay_fault_case(mod,img,bi,bt,a.powered_fault,a.control_order,powered=True)
            a.out.write_text(json.dumps(rows))
            return
        if a.fault is not None:
            rows=replay_fault_case(mod,img,bi,bt,a.fault,a.control_order)
            a.out.write_text(json.dumps(rows))
            return
        if a.credit is not None:
            tail=(6,100*16000) if a.credit=='63-tail' else None
            credit=63 if tail else None if a.credit=='overcredit' else int(a.credit)
            rows=replay_mesh_case(mod,img,bi,bt,credit,a.control_order,tail_release=tail)
            a.out.write_text(json.dumps(rows))
            return
        rows=replay_mesh_live(mod,img,bi,bt)
        measured=[]
        for direction in ('down','up'):
            profile=measured_profile_case(direction)
            early=replay_mesh_case(mod,img,bi,bt,127,'early',profile)
            measured.extend(early)
            if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in early):
                measured.extend(replay_mesh_case(mod,img,bi,bt,127,'late',profile))
        active=[]
        for direction in ('down','partial-up'):
            early=replay_active_cmp(mod,img,bi,bt,direction,'early')
            active.extend(early)
            if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in early):
                active.extend(replay_active_cmp(mod,img,bi,bt,direction,'late'))
        pair=replay_cmp_pair(mod,img,bi,bt,'early')
        if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in pair):
            pair.extend(replay_cmp_pair(mod,img,bi,bt,'late'))
        powered=replay_powered(mod,img,bi,bt,'early')
        if any(row['actualPeripherals']['actualTwi']['controlReadTies'] for row in powered):
            powered.extend(replay_powered(mod,img,bi,bt,'late'))
        negative=replay_mesh_overcredit(mod,img,bi,bt)
        faults=[];powered_faults=[]
        for powered_flag,results in ((False,faults),(True,powered_faults)):
            for mode in ('M112','sticky-FE'):
                early=replay_fault_case(mod,img,bi,bt,mode,'early',powered=powered_flag)
                results.extend(early)
                if any(row['controlReadTies'] for row in early):
                    results.extend(replay_fault_case(mod,img,bi,bt,mode,'late',powered=powered_flag))
        short=replay_short_reserve_matrix(mod,img,bi,bt)
    debt.write_report(a.out,dict(scope=__doc__,candidate_sha=sha,board=board,
        metadata=meta[board],meshLiveServiceCases=rows,meshOvercreditCases=negative,meshMeasuredProfileCases=measured,meshActiveCmpCases=active,meshContinuousPairCases=pair,meshPoweredCases=powered,meshFaultAdmissionCases=faults,meshPoweredFaultCases=powered_faults,meshShortReserveCases=short,releaseProof=False))


if __name__=='__main__':main()
