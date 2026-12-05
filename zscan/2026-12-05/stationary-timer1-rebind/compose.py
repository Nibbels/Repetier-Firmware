#!/usr/bin/env python3
"""Bind numerical fit to current image and export exact IRQ event data.

Also evaluate a strengthened conditional service lemma: at most one
stationary T1 invocation can precede a continuously pending COMPB.
This requires the old R1 bound, no nesting, steady min-spacing and
bounded resumed foreground admission; it is not the scan transition.
"""
import json, pathlib, sys, zipfile, re
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'integrated-service-44dc8d50'))
from fit_link_equivalence import Image, compare, sha, BOARDS

OLD='44dc8d50902e4fa9a407a44ef7a8fd157806455e'
NEW='2d3b164321a34e41ec2d3a1ee325ec5fda55a82e'
def main():
    old,new,t1,out=map(pathlib.Path,sys.argv[1:])
    t=json.loads(t1.read_text())
    assert t['tested_sha']==NEW and t['artifact_digest']==sha(new.read_bytes())
    rows={}
    with zipfile.ZipFile(old) as a, zipfile.ZipFile(new) as b:
        irq=json.loads(b.read('task0032/irq-cpu.json'))
        assert irq['testedMerge']==NEW
        for board in BOARDS:
            x,y=Image(a,board,OLD),Image(b,board,NEW)
            fit=compare(x,y)
            r=irq['boards'][board]
            ev=r['22']['eventCostDiagnostic']
            phase=ev['phaseAndRearmDiagnostic']
            body=t['boards'][board]['body_cycles']
            lower=max(r[str(i)]['ownCpuBodyCycles']+15 for i in (23,25,26,32))
            pwm=phase['phaseRestrictedPeakBodyCycles']+15
            r1=5+max(lower,pwm)+body+15
            # At the first T1 return the next T1 release is at least
            # 3001-R1 cycles away. A continuously pending COMPB wins
            # within the bounded resumed foreground window before it.
            # Charge another full 15 cycles after return conservatively.
            assert 3001-r1>20
            admit=64+5+lower+body+15+20
            peak=admit+pwm
            assert peak<4096
            # Export all actual direct ADC-control references in the
            # linked PWM vector for manual/exact CFG endpoint review.
            vec=[(pc,name) for pc,name in y.labels.items() if name=='__vector_22']
            assert len(vec)==1,vec
            start=vec[0][0]
            stop=min(pc for pc in y.labels if pc>start)
            refs=[(hex(pc),op,args) for pc,(raw,op,args) in y.inst.items()
                  if start<=pc<stop and re.search(r'0x0*7a\b',args,re.I)]
            rows[board]={'fit':fit,'event_cost':ev,'conditional_response':{
                'old_r1':r1,'post_return_separation':3001-r1,
                'equality_to_compb_entry_allowance':admit,'equality_to_return':peak,
                'adc_restart_to_next_check_without_prefix_credit':4096-peak,
                'additional_adc_endpoint_credit_needed':max(0,1792-(4096-peak))},
                'adc_control_refs':refs,'irq_cost':{str(i):r[str(i)]['ownCpuBodyCycles'] for i in (23,25,26,32)}}
            print(board,json.dumps({k:v for k,v in rows[board].items() if k!='fit'},sort_keys=True),flush=True)
            print(board,'fit equivalent',fit['mapped_instruction_count'],flush=True)
    out.write_text(json.dumps({'tested_sha':NEW,'archive_sha256':sha(new.read_bytes()),'boards':rows,'release_proof':False},indent=2)+'\n')
if __name__=='__main__':main()
