#!/usr/bin/env python3
"""Verify archived exact #2036 measurements and derive the Q18 retirement witness."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
TESTED = '6b94be422e3e922e3e1fdd0ab95865434218e68f'
ZIP_SHA = '292b66ef725e6f89c2da355ffe92b0bf11e44a12aeae5be91eb4e21749961289'
REPORT_SHA = '918ba55f04ca2805233f6fddbbe24de815efa4ab12560a35a77a76aba2b25702'
HEADER_SHA = 'ea4b21654366260b3d219038374c3a4d611896fea5f914419771f02bbe8098c8'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify(path):
    with path.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==ZIP_SHA
    with ZipFile(path) as z:
        assert z.testzip() is None and len(z.namelist())==1644
        summary=json.loads(z.read('summary.json'))
        raw=z.read('task0032/linked-advance-debt.json')
        assert sha(raw)==REPORT_SHA
        report=json.loads(raw)
        assert summary['sha']==report['candidate_sha']==TESTED and not summary['failures']
        assert set(summary['targets'])==set(report['boards'])==set(BOARDS)
        result={}
        for b in BOARDS:
            digest=sha(z.read(b+'/build/Repetier.ino.elf'))
            assert digest==summary['targets'][b]['elf_sha256']==report['metadata'][b]['elf_sha256']
            board=report['boards'][b]
            parts=board['g1CostPartition']; assert {k:len(v) for k,v in parts.items()}=={'jointPlannerCases':2,'jointPlannerExtrusionCases':4,'jointSustainedRxCases':2}
            for k,rows in parts.items():
                for r,case in zip(rows,board[k]):
                    assert r['detailed'] and not r['releaseProof'] and r['queueCountBefore']==1
                    slices=case['actualForeground']['foregroundSlices']
                    own=lambda a,b:sum(max(0,min(y,b)-max(x,a)) for x,y in slices)
                    assert all(x[1]<=y[0] for x,y in zip(slices,slices[1:]))
                    nodes=r['callTree']; assert nodes[0]['kind']=='Commands::executeGCode('
                    for v in nodes:
                        assert own(v['start'],v['end'])==v['ownCycles']
                    assert sum(r['exclusiveObservedCycles'].values())==r['executionOwnCycles']
                    assert r['observedDisjointOwnCycles']==r['executionOwnCycles']+r['completeFrameOwnCycles']+r['ackPublicationOwnCycles']
                    assert r['targetBudgetCycles']==800*r['frameBytes']
            rows=parts['jointSustainedRxCases']; a=rows[0]; costs=a['exclusiveObservedCycles']
            assert all(r['frameBytes']==18 and r['exclusiveObservedCycles']==costs for r in rows)
            result[b]=dict(total=a['observedDisjointOwnCycles'],checkedMove=costs['MotionPlanner::prepareCheckedMove('],xyz=costs['Printer::prepareDestinationSteps('],prepareSteps=costs['ExtrusionPlanner::prepareSteps('],queueResidual=costs['PrintLine::prepareQueueMove('],peakPending=max(r['maximumAtomicPending'] for r in board['jointSustainedRxCases']),peakAge=max(r['maximumOutstandingAgeCycles'] for r in board['jointSustainedRxCases']))
            prefix=b+'/build/sketch/'
            fields=[];compute=[];scaled=[]
            for n in z.namelist():
                if n.startswith(prefix) and n.endswith(('.cpp','.h','.ino','.c','.S','.hpp')):
                    for line in z.read(n).decode('utf-8').splitlines():
                        item=(n.removeprefix(prefix),line.strip())
                        if 'fAcceleration' in line: fields.append(item)
                        if 'ComputeV' in line: compute.append(item)
                        if 'scaledAcceleration(' in line: scaled.append(item)
            assert len(fields)==3 and {p for p,_ in fields}=={'Motion.cpp','Motion.h','MotionPlanner.cpp'}
            assert all(('=' in l and 'stepProfile.fAcceleration' in l) or 'uint32_t fAcceleration;' in l for _,l in fields)
            assert len(compute)==4 and {p for p,_ in compute}=={'Motion.h','MotionPlanner.cpp','HAL.h'}
            assert len(scaled)==2 and {p for p,_ in scaled}=={'MotionNumericDomain.h','MotionPlanner.cpp'}
            header=z.read(prefix+'MotionNumericDomain.h');assert sha(header)==HEADER_SHA
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'Repetier').mkdir();(root/'Repetier/MotionNumericDomain.h').write_bytes(header)
            source=Path(__file__).with_name('q18-retirement.cpp')
            subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all','-I',str(root),str(source),'-o',str(root/'q18')],check=True)
            subprocess.run([str(root/'q18')],check=True)
        print(json.dumps(result,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);verify(p.parse_args().archive)
