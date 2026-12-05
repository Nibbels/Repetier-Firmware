#!/usr/bin/env python3
"""Conditional stationary-fit service arithmetic; NOT a whole-program bound.
See README for admission premises. Exact linked IRQ costs, prior-reviewed
729-cycle idle T1 cap retained as an UNPROVED premise on this image.
"""
import argparse, json, zipfile
from pathlib import Path
from fit_link_equivalence import TARGET, sha

CHANNELS={'RF1000':2,'RF2000':4,'RF2000v2':4,'RF2000-X44':3}
HZ=16_000_000; Q=4096; FLAG=64; TICK=391*Q; ADC_WARM=1792
MASK=5; ENTRY=15; T1_PERIOD=3001; T1_BODY=729
AGE=6250*256; QUANT=256; LEASE=12500*256

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('fit_bounds',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
 bounds=json.loads(a.fit_bounds.read_text());digest=sha(a.archive.read_bytes());assert bounds['tested_sha']==TARGET and bounds['archive_sha256']==digest
 with zipfile.ZipFile(a.archive) as z:
  irq=json.loads(z.read('task0032/irq-cpu.json'));a73=json.loads(z.read('a73-linked.json'));summary=json.loads(z.read('summary.json'))
 assert irq['testedMerge']==a73['merge']==summary['sha']==TARGET
 rows={}
 for b,ch in CHANNELS.items():
  r=irq['boards'][b];ev=r['22']['eventCostDiagnostic'];phase=ev['phaseAndRearmDiagnostic'];assert phase['compareSpacingCycles']==Q and phase['visibleFlagToNextEqualityCycles']==Q-FLAG
  lower=max(r[str(i)]['ownCpuBodyCycles']+ENTRY for i in [23,25,26,32]);pwm=phase['phaseRestrictedPeakBodyCycles']+ENTRY
  t1_response=MASK+max(lower,pwm)+T1_BODY+ENTRY
  # One carry-in plus <=2 releases over 4032 cycles at period 3001.
  compb_response=MASK+lower+pwm+3*(T1_BODY+ENTRY)
  admissible_t1=(Q-FLAG-1-MASK-lower-pwm)//3-ENTRY
  assert t1_response<T1_PERIOD and compb_response<Q-FLAG
  own=bounds['boards'][b]['bound_own_cycles']['advanceFit']
  def total(w):
   t1=w//T1_PERIOD+2; n=w//Q+2
   pw=n*(ev['baseBodyCycles']+ENTRY)
   for e,v in ev['eventSurchargeCycles'].items():
    s=ev['candidateMinAverageSpacingInvocations'][e];pw+=((n+s-1)//s+1)*v
   return own+t1*(T1_BODY+ENTRY)+pw+(w//16384+3)*(r['23']['ownCpuBodyCycles']+ENTRY)+(w//640+3)*(r['25']['ownCpuBodyCycles']+ENTRY)+64*(r['26']['ownCpuBodyCycles']+ENTRY)
  w=own
  for _ in range(1000):
   nxt=total(w)
   if nxt==w:break
   assert nxt>w and nxt<LEASE;w=nxt
  else:raise AssertionError('no fixed point')
  # Equality-to-return <= Q, no lost compares. Warm conversion guaranteed
  # complete by the second compare's ADC check, since 2Q-Q >=1792.
  gap=2*Q*32*ch+Q; max_age=2*Q*32*(ch+1)+Q
  # Lateness relative to the nominal 391st compare equality, NOT relative
  # to flag consumption. Strict inequality permits adversarial endpoint order.
  fresh_lateness=TICK-gap-1; consume_margin=AGE-max_age-QUANT
  rows[b]={'idle_t1_body_premise_cycles':T1_BODY,'sufficient_max_t1_body_for_compb_cycles':admissible_t1,'conditional_t1_response_cycles':t1_response,'conditional_compb_response_from_flag_cycles':compb_response,'conditional_fit_elapsed_cycles':w,'conditional_fit_elapsed_ms':w/HZ*1000,'warm_adc_same_channel_publication_gap_cycles':gap,'warm_adc_max_age_at_reservation_cycles':max_age,'freshness_sufficient_previous_reservation_lateness_cycles':fresh_lateness,'freshness_sufficient_previous_reservation_lateness_ms':fresh_lateness/HZ*1000,'reserve_to_consume_allowance_cycles':consume_margin,'reserve_to_consume_allowance_ms':consume_margin/HZ*1000,'empty_rx_ring_usable_bytes':127,'empty_rx_ring_fill_ms_at_wire_rate':127*640/HZ*1000,'wire_arrivals_in_bound_with_carry_allowance':w//640+3}
 a.out.write_text(json.dumps({'tested_sha':TARGET,'archive_sha256':digest,'release_proof':False,'stationary_t1_premise_rebound':False,'whole_foreground_proof':False,'boards':rows},indent=2)+'\n')
 print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
