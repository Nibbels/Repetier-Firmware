#!/usr/bin/env python3
"""Compose a sufficient per-tick thermal liveness contract; no new linked WCET.

Inputs are cycle bounds on a single exact image under a healthy, stationary
ADC/IRQ epoch. All event times refer to nominal COMPB equalities, not a
foreground wall-clock polling time. A budget is NOT an observed latency.
The script does not infer a foreground bound from a sum of unrelated maxima.
"""
import argparse, json, hashlib, random
from pathlib import Path
CPU_HZ = 16_000_000
P = 391 * 4096
Q = 256
AGE = 6250 * Q
LEASE = 12500 * Q
GUARD = 4 * Q
# Conservative strict equality ordering and one timer tick quantization.
GAP_LIMIT = LEASE - GUARD - Q - 1
PIN = 'f92f669bb8194ec1ef8c6edde355e3cec989eee9'
TREE = '2028146ad51ed09c168a3e4a4c394c0505256ef7'
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')

def budgets(gap, age):
    assert 0 < gap <= age < AGE
    return {'latest_reservation_from_tick':P-gap-1,
            'reservation_to_consume':AGE-age-Q,
            'latest_grant_snapshot_from_tick':GAP_LIMIT-P,
            'latest_progress_snapshot_from_tick':GAP_LIMIT-P,
            'latest_take_tick_clear':P-1}

def verify(row, b):
    # The provided bounds must cover actual events, including the final
    # guarded checks, not just call entry. Watchdog check in positive grant
    # also refers to the previous successful progress snapshot.
    fields=('take_tick_clear','reservation','consume_after_reservation',
            'grant_snapshot','last_old_progress_check','progress_snapshot')
    assert set(row)==set(fields) and all(type(row[x])==int and row[x]>=0 for x in fields)
    limits={'take_tick_clear':b['latest_take_tick_clear'],
            'reservation':b['latest_reservation_from_tick'],
            'consume_after_reservation':b['reservation_to_consume'],
            'grant_snapshot':b['latest_grant_snapshot_from_tick'],
            'last_old_progress_check':b['latest_progress_snapshot_from_tick'],
            'progress_snapshot':b['latest_progress_snapshot_from_tick']}
    return {f:{'bound':row[f],'limit':limits[f],'slack':limits[f]-row[f],
               'sufficient':row[f]<=limits[f]} for f in fields}

def self_test():
    # Check the arithmetic at exact boundaries, including worst-case clock
    # quantization. No attempt to model or prove AVR device execution.
    # A sequence of samples with publication gap <= G always contains one
    # new publication in a strictly longer interval. Exhaust small integer
    # analogues of two-tick lateness windows for adversarial endpoint order.
    for tick in range(3,24):
        for g in range(1,tick):
            limit=tick-g-1
            for prev in range(limit+1):
                assert tick-prev>g
            assert tick-(limit+1)==g
    # Each Timer3/5 reading counts ticks; test every possible starting phase
    # around the strict 4-tick guard, including the counter wrap.
    for phase in range(Q):
        ticks=(phase+GAP_LIMIT)//Q
        assert ticks < 12500-4
        for base in (0,65535,65530):
            old=(base+12500)&65535
            now=(base+ticks)&65535
            assert 4 < ((old-now)&65535) <= 12500
    b=budgets(582007,721271)
    keys={'take_tick_clear':'latest_take_tick_clear','reservation':'latest_reservation_from_tick',
          'consume_after_reservation':'reservation_to_consume','grant_snapshot':'latest_grant_snapshot_from_tick',
          'last_old_progress_check':'latest_progress_snapshot_from_tick','progress_snapshot':'latest_progress_snapshot_from_tick'}
    v={k:b[x] for k,x in keys.items()}
    assert all(x['sufficient'] for x in verify(v,b).values())
    for k in v:
        bad=dict(v);bad[k]+=1
        assert not verify(bad,b)[k]['sufficient']

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('adc_report',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--historical-control',action='store_true',help='allow old report only as a regression control, never current proof')
    p.add_argument('--foreground',type=Path,help='explicit measured/proved upper bounds for all six endpoints; omit for budget-only result')
    a=p.parse_args();self_test();adc=json.loads(a.adc_report.read_text())
    src=adc['tested_sha'];assert src==PIN or a.historical_control,('wrong production image',src)
    assert set(adc['boards'])==set(BOARDS)
    fg=json.loads(a.foreground.read_text()) if a.foreground else None
    if fg:
        assert fg['tested_sha']==src and fg['archive_sha256']==adc['archive_sha256']
        assert set(fg['boards'])==set(BOARDS)
    result={'tested_sha':src,'requested_sha':PIN,'requested_tree':TREE,
            'archive_sha256':adc['archive_sha256'],'adc_report_sha256':hashlib.sha256(a.adc_report.read_bytes()).hexdigest(),
            'historical_control_only':src!=PIN,'tick_cycles':P,'sample_age_cycles':AGE,
            'strict_consecutive_lease_snapshot_gap_limit_cycles':GAP_LIMIT,
            'scope':'Conditional arithmetic only. Requires one healthy nonnested regular pass per tick; established ADC publication/age, unique grant reservations, valid continuously active clock continuity, no rail/fault, intact Timer3/5 and safe commit tail. No claim for first grant, all-off wrap recovery, moving-to-stationary entry or host/display outer timing.',
            'releaseProof':False,'boards':{}}
    for name in BOARDS:
        r=adc['boards'][name];b=budgets(r['publication_gap_cycles'],r['max_batch_start_age_cycles'])
        fit=r['fit_full_rx_bound_cycles'];quiet=r['fit_quiet_bound_cycles']
        row={'budgets_cycles':b,'budgets_ms':{k:v/16000 for k,v in b.items()},
             'outer_reservation_budget_after_fit_full_rx_cycles':b['latest_reservation_from_tick']-fit,
             'outer_reservation_budget_after_fit_no_rx_cycles':b['latest_reservation_from_tick']-quiet,
             'foreground_endpoint_checks':verify(fg['boards'][name],b) if fg else None}
        result['boards'][name]=row
    a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:{'reservation_ms':v['budgets_ms']['latest_reservation_from_tick'],'consume_ms':v['budgets_ms']['reservation_to_consume'],'progress_ms':v['budgets_ms']['latest_progress_snapshot_from_tick'],'remaining_fit_ms':v['outer_reservation_budget_after_fit_full_rx_cycles']/16000} for k,v in result['boards'].items()},indent=2))
if __name__=='__main__':main()
