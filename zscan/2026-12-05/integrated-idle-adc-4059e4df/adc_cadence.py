#!/usr/bin/env python3
"""Conditional healthy stationary COMPB/ADC bound on exact canonical image.

Relies on independently reviewed stationary Timer1 induction, canonical
COMPB nonnesting and phased event cost premises. No bound on arbitrary
foreground masks, transition, thermal caller or release qualification.
"""
import argparse, heapq, hashlib, json, re, zipfile
from pathlib import Path
from idle_bound import SHA, BOARDS, parse_hex, signed, sha

P=4096; FLAG=64; T1_PERIOD=3001; MASK=5; ENTRY=15
ADC_WARM=14*128; TEMP_TICK=391*P; T3_TICK=256; MAX_AGE=6250*T3_TICK

def prefix(z,b):
    p=b+'/';flash=parse_hex(z.read(p+'build/Repetier.ino.hex')); labels={}; inst={}; active=False
    for l in z.read(p+'disassembly.txt').decode().splitlines():
        m=re.match(r'^([0-9a-f]+) <(.*)>:$',l)
        if m:
            if active:break
            if m[2]=='__vector_22':root=int(m[1],16);active=True
            continue
        if not active:continue
        m=re.match(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )*[0-9a-f]{2})\s+([a-z][a-z0-9_.]*)\b(.*)$',l)
        if m:
            a=int(m[1],16);raw=bytes.fromhex(m[2]);op=m[3];assert all(flash.get(a+i)==v for i,v in enumerate(raw));inst[a]=(raw,op,m[4].strip())
    reads=[a for a,(r,op,_) in inst.items() if op=='lds' and len(r)==4 and int.from_bytes(r[2:4],'little')==0x7a]
    writes=[a for a,(r,op,_) in inst.items() if op=='sts' and len(r)==4 and int.from_bytes(r[2:4],'little')==0x7a]
    assert len(reads)==2 and len(writes)==1 and reads[0]<reads[1]<writes[0]
    check,restart_read=reads;restart,=writes
    # Shortest path to the *start* of the control read. Treat every call as
    # instantaneous callee with ordinary return; even unreachable branches
    # are included. Each instruction consumes >=1 clock. More exact minimum
    # costs are used only for well-known fixed-width AVR instructions.
    def edges(a):
        r,op,arg=inst[a];w=int.from_bytes(r[:2],'little');n=a+len(r)
        if op in ('ret','reti'):return []
        if op in ('call','rcall'):return [(n,1)]
        if op in ('jmp','rjmp'):
            dst=2*(((w&0x01f0)<<13)|((w&1)<<16)|int.from_bytes(r[2:4],'little')) if op=='jmp' else n+2*signed(w&0xfff,12)
            return [(dst,1)]
        if op.startswith('br'):
            assert (w&0xfc00) in (0xf000,0xf400);return [(n,1),(n+2*signed((w>>3)&0x7f,7),1)]
        if op in ('cpse','sbrc','sbrs','sbic','sbis'):return [(n,1),(n+len(inst[n][0]),1)]
        assert op not in ('ijmp','eijmp','icall','eicall','sei'),(b,hex(a),op)
        return [(n,2 if op in ('push','pop','lds','sts','ld','ldd','st','std','adiw','sbiw','mul','sbi','cbi') else 1)]
    heap=[(0,root)];dist={root:0};parent={}
    while heap:
        d,a=heapq.heappop(heap)
        if d!=dist[a]:continue
        if a==check:break
        assert a in inst,(b,hex(a))
        for q,w in edges(a):
            if d+w<dist.get(q,10**20):dist[q]=d+w;parent[q]=a;heapq.heappush(heap,(d+w,q))
    assert check in dist
    path=[];a=check
    while a!=root:path.append(a);a=parent[a]
    path.append(root);path.reverse()
    return {'entry':hex(root),'control_read':hex(check),'restart_write':hex(restart),'min_check_prefix_cycles':dist[check],'shortest_path':[hex(a) for a in path]}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('idle',type=Path);p.add_argument('out',type=Path);a=p.parse_args();h=sha(a.archive.read_bytes());idle=json.loads(a.idle.read_text());assert idle['tested_sha']==SHA and idle['archive_sha256']==h
    rows={}
    with zipfile.ZipFile(a.archive) as z:
        irqs=json.loads(z.read('task0032/irq-cpu.json'));assert irqs['testedMerge']==SHA
        for b in BOARDS:
            irq=irqs['boards'][b];row=prefix(z,b);ev=irq['22']['eventCostDiagnostic'];phase=ev['phaseAndRearmDiagnostic'];assert not irq['22']['interruptOpenSites'] and phase['compareSpacingCycles']==P and phase['visibleFlagToNextEqualityCycles']==P-FLAG
            assert set(phase['excludedEventCombination'])=={'heaterFrame','keyScan'}
            C1=idle['boards'][b]['timer1_body_upper_cycles']+ENTRY
            lower=max(irq[str(i)]['ownCpuBodyCycles']+ENTRY for i in [23,25,26,32]);Cb=phase['phaseRestrictedPeakBodyCycles']+ENTRY
            # Both healthy stationary vectors keep I clear. T1 has higher
            # priority, so it may block COMPB admission but never preempt it.
            # Include one carry-in and one release during the start window.
            R1=MASK+max(Cb,lower)+C1;Wb=MASK+lower+2*C1;Rb=Wb+Cb
            assert R1+128+1<T1_PERIOD and Wb<T1_PERIOD and Rb<P-FLAG
            # With no publication, charge all other simultaneously possible
            # event costs, excluding the proven heater-frame/key overlap.
            event=ev['eventSurchargeCycles'];assert set(event)=={'heaterFrame','compensation','adcPublication','keyScan'}
            ordinary=ev['baseBodyCycles']+event['compensation']+max(event['heaterFrame'],event['keyScan'])+ENTRY
            ordinary_end=FLAG+Wb+ordinary;any_end=FLAG+Rb
            next_check_after_ordinary=P+row['min_check_prefix_cycles']-ordinary_end
            second_check_after_any=2*P+row['min_check_prefix_cycles']-any_end
            assert second_check_after_any>ADC_WARM
            # If every ordinary conversion finishes by the next check, only
            # the just-published batch's first conversion can need two ticks.
            one_skip=next_check_after_ordinary>ADC_WARM
            per_batch=33 if one_skip else 64
            symbols=z.read(b+'/symbols.txt').decode().splitlines();ch,=[int(l.split()[1],16) for l in symbols if 'temperatureAdcChannels' in l];assert ch in (2,3,4)
            gap=per_batch*P*ch+any_end
            age=per_batch*P*(ch+1)+any_end
            row.update({'t1_own_cycles':C1-ENTRY,'t1_response_upper_cycles':R1,'compb_start_wait_upper_cycles':Wb,'compb_return_upper_from_flag_cycles':Rb,'compb_equal_to_end_upper_cycles':any_end,'compb_rearm_slack_cycles':P-FLAG-Rb,'ordinary_compb_equal_to_end_upper_cycles':ordinary_end,'ordinary_restart_to_next_check_min_cycles':next_check_after_ordinary,'any_restart_to_second_check_min_cycles':second_check_after_any,'warm_adc_phase_conversion_upper_cycles':ADC_WARM,'ordinary_next_conversion_guaranteed':one_skip,'max_compares_per_32_sample_batch':per_batch,'adc_channels':ch,'same_channel_publication_gap_upper_cycles':gap,'sample_batch_start_age_upper_cycles':age,'max_previous_reservation_lateness_cycles':TEMP_TICK-gap-1,'reserve_to_consume_allowance_cycles':MAX_AGE-age-T3_TICK})
            rows[b]=row;print(b,{k:v for k,v in row.items() if isinstance(v,(int,bool))},flush=True)
    a.out.write_text(json.dumps({'tested_sha':SHA,'archive_sha256':h,'boards':rows,'release_proof':False,'scope':'Healthy steady stationary epoch; no prior pending compare, no extra enabled IRQs, 5-cycle fit mask bound, intact timer/ADC, valid event-spacing and phase bounds. Does not cover transition or interslice foreground.'},indent=2)+'\n')
if __name__=='__main__':main()
