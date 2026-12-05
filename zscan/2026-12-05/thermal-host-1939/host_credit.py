#!/usr/bin/env python3
"""Conditional healthy UART credit bound for a stationary fit-to-service window.
This is a conservation model, not an actual host driver or silicon proof.
"""
from collections import deque
import json


def exhaustive(cap, consume_limit):
    # p: sent but not read from UDR, r: UDR read but not consumed,
    # u: consumed but not credited at the sender; permits ACK one byte at a
    # time (a relaxation of complete-frame ACK). Reads and spends are relative
    # to the window. Any healthy state within the outstanding-credit limit
    # may be its left endpoint.
    starts = [(p,r,u,0,0) for p in range(cap+1) for r in range(cap+1-p)
              for u in range(cap+1-p-r)]
    seen=set(starts); todo=deque(starts)
    highest=0
    while todo:
        p,r,u,spent,reads=todo.popleft()
        assert min(p,r,u)>=0 and p+r+u<=cap and r<=cap
        assert 0<=spent<=consume_limit and reads<=cap+spent
        highest=max(highest,reads)
        nxt=[]
        if p+r+u<cap: nxt.append((p+1,r,u,spent,reads))
        if p: nxt.append((p-1,r+1,u,spent,reads+1))
        if r and spent<consume_limit: nxt.append((p,r-1,u+1,spent+1,reads))
        if u: nxt.append((p,r,u-1,spent,reads))
        for state in nxt:
            if state not in seen:seen.add(state);todo.append(state)
    assert highest==cap+consume_limit
    return len(seen),highest


def main():
    cases=[]
    for cap in range(1,9):
        for budget in range(cap+1):
            states,maximum=exhaustive(cap,budget)
            cases.append(dict(cap=cap,consume_budget=budget,states=states,max_udr_reads=maximum))
    # Two distinct boundary overlaps are allowed, although a single ISR
    # could be charged at both ends. Full-scale construction: with credit 127,
    # send/read 127, consume/credit 127, send/read 127 => 254 UDR reads.
    # Premature ACK or one byte beyond credit allows 128 outstanding bytes
    # with a 127-byte ring and no consumer, so those premises are essential.
    cap=127; window=1019528; cost=87
    # Independent negative controls on cumulative counters S,R,C,A.
    sent,read,consumed,acked=128,127,0,0
    assert sent-acked>cap and read-consumed==cap
    assert read+1-consumed>cap  # next UDR read cannot publish without loss
    sent,read,consumed,acked=127,127,0,1
    assert acked>consumed and sent-acked<cap
    assert sent+1-acked==cap and read+1-consumed>cap
    assert (cap+cap)==254
    full_wire=window//640+4
    rx_fit=cap+2
    rx_one_visit=cap+cap+2
    report=dict(scope='Healthy byte-credit relaxation only; excludes malformed/resend/duplicate handling and hardware RX overruns. No actual sender conformance assertion.',
        small_cases=len(cases),total_states=sum(x['states'] for x in cases),cases=cases,
        healthy_outstanding_byte_limit=cap,one_readFrame_consume_budget=cap,
        fit_only_rx_invocation_cap=rx_fit,fit_to_reservation_one_receive_visit_invocation_cap=rx_one_visit,
        carry_overlap_allowance=2,negative_controls=["over-credit one byte", "premature acknowledgement"],window_cycles=window,full_wire_invocation_cap=full_wire,
        per_rx_own_cycles=cost,full_wire_rx_own_cycles=full_wire*cost,
        credit_one_visit_rx_own_cycles=rx_one_visit*cost,
        conditional_own_cycles_saved=(full_wire-rx_one_visit)*cost,
        releaseProof=False)
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
