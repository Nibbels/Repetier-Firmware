#!/usr/bin/env python3
"""Finite-window fit demand and conditional stationary admission sensitivity.
Not a release proof. The 320-cycle foreground admission premise is NOT
established by A73's whole-foreground mask diagnostic. It includes all
mandatory resumed instructions, interrupt-disabled spans and recognition
delays before selection of the highest priority pending vector. See README.
"""
import argparse,json,zipfile
from pathlib import Path
from idle_bound import SHA,BOARDS,sha
from adc_cadence import P,FLAG,T1_PERIOD,ENTRY,ADC_WARM,TEMP_TICK,T3_TICK,MAX_AGE

REF_OWN=373424

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('adc',type=Path);p.add_argument('equivalence',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
 h=sha(a.archive.read_bytes());adc=json.loads(a.adc.read_text());eq=json.loads(a.equivalence.read_text())
 assert adc['archive_sha256']==eq['archive_sha256']==h and adc['tested_sha']==eq['tested_sha']==SHA
 assert eq['reference_sha']=='44dc8d50902e4fa9a407a44ef7a8fd157806455e' and eq['reference_archive_sha256']=='db0d6beb15298dba03227a9035e7d57a1fef13c9da163e17d0bd2f07dac0efc4'
 rows={}
 with zipfile.ZipFile(a.archive) as z:
  irqs=json.loads(z.read('task0032/irq-cpu.json'));a73=json.loads(z.read('a73-linked.json'));assert irqs['testedMerge']==a73['merge']==SHA
  for b in BOARDS:
   assert eq['boards'][b]['mapped_instruction_count']==2290 and eq['boards'][b]['source_header_equal']
   v=adc['boards'][b];irq=irqs['boards'][b];ev=irq['22']['eventCostDiagnostic'];phase=ev['phaseAndRearmDiagnostic'];C1=v['t1_own_cycles']+ENTRY;Cb=phase['phaseRestrictedPeakBodyCycles']+ENTRY;lower=max(irq[str(i)]['ownCpuBodyCycles']+ENTRY for i in [23,25,26,32])
   def fixed(rx):
    w=REF_OWN
    for _ in range(1000):
     n=w//P+2; costs=ev['eventSurchargeCycles'];spacing=ev['candidateMinAverageSpacingInvocations'];pw=n*(ev['baseBodyCycles']+ENTRY)+sum(((n+spacing[k]-1)//spacing[k]+1)*costs[k] for k in costs)
     nxt=REF_OWN+(w//T1_PERIOD+2)*C1+pw+(w//16384+3)*(irq['23']['ownCpuBodyCycles']+ENTRY)+(w//640+3)*(irq['25']['ownCpuBodyCycles']+ENTRY)*rx+64*(irq['26']['ownCpuBodyCycles']+ENTRY)
     if nxt==w:return w
     assert nxt>w and nxt<3200000;w=nxt
    raise AssertionError('no fixed point')
   ordinary=ev['baseBodyCycles']+ev['eventSurchargeCycles']['compensation']+max(ev['eventSurchargeCycles']['heaterFrame'],ev['eventSurchargeCycles']['keyScan'])+ENTRY
   # Conditional nonnested priority induction: while T1 is pending, at
   # most one already-admitted lower-priority ISR completes. R1 covers
   # release -> return, with +1 below for equality/visibility ordering.
   # If R1+B+1<T, a pending COMPB can be admitted after one T1 returns
   # before the next T1 release. Charge B separately for each resume.
   def admission(B):
    R1=B+max(Cb,lower)+C1;Wb=lower+2*B+C1;Rb=Wb+Cb
    g1=P+v['min_check_prefix_cycles']-(FLAG+Wb+ordinary)
    g2=2*P+v['min_check_prefix_cycles']-(FLAG+Rb)
    ok=R1+128+1<T1_PERIOD and R1+B+1<T1_PERIOD and Rb<P-FLAG and g1>ADC_WARM and g2>ADC_WARM
    return {'admission_cycles':B,'t1_response_cycles':R1,'compb_wait_cycles':Wb,'compb_response_cycles':Rb,'ordinary_restart_to_check_min':g1,'second_check_min':g2,'sufficient':ok}
   # 320 is an intentionally rounded down sufficient contract for all
   # four boards, not a measured/qualified property of scan foreground.
   wide=admission(320);assert wide['sufficient']
   assert wide['compb_wait_cycles']<=v['compb_start_wait_upper_cycles'] and wide['compb_response_cycles']<=v['compb_return_upper_from_flag_cycles']
   maxB=max(B for B in range(1001) if admission(B)['sufficient'])
   t=fixed(1);m=a73['boards'][b]['foregroundMask'];st=a73['boards'][b];row={'own_fit_bound_cycles_carried':REF_OWN,'fit_wall_bound_full_rx_cycles':t,'fit_wall_bound_no_rx_or_carry_cycles':fixed(0),'conditional_budget_after_full_rx_fit_cycles':v['max_previous_reservation_lateness_cycles']-t,'b320_contract':wide,'max_sufficient_B_in_one_t1_model':maxB,'a73_conditional_whole_foreground_response_cycles':m['conditionalTimer3SnapshotRefinement']['conditionalContinuousForegroundCycles'],'a73_largest_healthy_scope_not_proved_to_fit_B':True,'a73_static_free_bytes':st['staticFree'],'a73_generic_foreground_bytes':st['foreground']['diagnosticBytes'],'a73_conditional_interrupt_bytes':st['conditionalInterruptBytes'],'a73_conditional_free_bytes':st['conditionalFreeBytes']}
   rows[b]=row;print(b,json.dumps(row),flush=True)
 a.out.write_text(json.dumps({'tested_sha':SHA,'archive_sha256':h,'boards':rows,'release_proof':False,'admission320_established_for_whole_scan':False,'scope':'Healthy stationary epoch, exact-image event costs and spacing contracts, no prior missed compare. Fit bound uses bounded valid numerical state and no TX publisher. Full wire demand is not loss-free UART. Alternative conditional B=320 induction requires nonnested ISR priorities and B bound on every outside-ISR admission, including every resume; not demonstrated across thermal calls or all foreground.'},indent=2)+'\n')
if __name__=='__main__':main()
