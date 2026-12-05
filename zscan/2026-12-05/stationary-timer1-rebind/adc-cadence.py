#!/usr/bin/env python3
"""Strengthen the conditional stationary ADC cadence, never a caller proof.

Read the exact canonical artifact and archived complete CFG/fit reports.
A healthy one-Timer1 interference lemma requires a continuous stationary
state, an ordered compare schedule, and the stated resumed-foreground mask
budget at every relevant boundary. It is not established by the elapsed fit
bound or by selected LCD replays.
"""
import base64, gzip, hashlib, json, pathlib, sys, zipfile

HERE=pathlib.Path(__file__).resolve().parent
Q=4096; E=15; FLAG=64; T=3001; ADC=1792; AGE=6250*256
CHANNELS={'RF1000':2,'RF2000':4,'RF2000v2':4,'RF2000-X44':3}
def sha(b): return hashlib.sha256(b).hexdigest()
def archived(name):
    p=HERE/'reports-2d3b1643'
    meta=json.loads((p/'manifest.json').read_text())[name]
    raw=gzip.decompress(base64.b64decode((p/(name+'.gz.b64')).read_text()))
    assert sha(raw)==meta['sha256'] and len(raw)==meta['bytes']
    return json.loads(raw)
def lemma(body, lower, pwm, nonpub, mask):
    # T1 is nonnested in this state. At most one lower-priority
    # carry-in and two foreground mask/admission episodes before T1
    # return. Charge both, even when they cannot co-occur.
    r1=2+max(lower,pwm)+body+E+2*(mask+E)
    post=mask+E
    one_t1=r1+post<T
    # Once COMPB is continuously pending, no further lower vector
    # can be selected. Charge at most one carried lower handler,
    # one higher T1, and three mask/admission episodes (overcount).
    a=FLAG+lower+body+E+3*(mask+E)
    return dict(mask_cycles=mask,t1_equality_to_return=r1,
        t1_next_release_slack=T-r1,post_return_admission=post,
        one_t1_before_compb=one_t1,
        compb_equality_to_entry=a,
        compb_equality_to_return=a+pwm,
        nonpublication_equality_to_return=a+nonpub,
        next_adc_ready_slack=Q-a-nonpub-ADC,
        no_lost_compb=one_t1 and a+pwm<Q,
        nonpublication_next_adc_ready=one_t1 and a+nonpub+ADC<Q)
def main():
    archive,out=map(pathlib.Path,sys.argv[1:])
    t=archived('stationary-timer1.json')
    c=archived('compose.json')
    digest=sha(archive.read_bytes())
    assert t['tested_sha']==c['tested_sha'] and t['artifact_digest']==c['archive_sha256']==digest
    with zipfile.ZipFile(archive) as z:
        a73=json.loads(z.read('a73-linked.json'))
        irq=json.loads(z.read('task0032/irq-cpu.json'))
        assert a73['merge']==irq['testedMerge']==t['tested_sha']
        rows={}
        for board,ch in CHANNELS.items():
            r=irq['boards'][board]; ev=r['22']['eventCostDiagnostic']
            assert ev==c['boards'][board]['event_cost']
            p=ev['phaseAndRearmDiagnostic']
            assert p['compareSpacingCycles']==Q and p['compareFlagDelayCycles']==FLAG
            assert p['visibleFlagToNextEqualityCycles']==Q-FLAG
            b=t['boards'][board]['body_cycles']
            assert b==729 and t['boards'][board]['conditional_response_pass']
            assert c['boards'][board]['fit']['mapped_instruction_count']==2290
            pwm=p['phaseRestrictedPeakBodyCycles']+E
            # Deliberately keep even the excluded heaterFrame+keyScan
            # combination in the nonpublication upper envelope.
            nonpub=max(v['bodyCycles'] for v in ev['pathClasses'] if 'adcPublication' not in v['events'])+E
            lower=max(r[str(i)]['ownCpuBodyCycles']+E for i in [23,25,26,32])
            fg=a73['boards'][board]['foregroundMask']
            m=fg['continuousForegroundHeaterResponseCycles']
            proof=lemma(b,lower,pwm,nonpub,5)
            assert proof['no_lost_compb'] and proof['nonpublication_next_adc_ready'], (board,proof)
            maxmask=max(n for n in range(3001) if lemma(b,lower,pwm,nonpub,n)['no_lost_compb']
                        and lemma(b,lower,pwm,nonpub,n)['nonpublication_next_adc_ready'])
            assert not lemma(b,lower,pwm,nonpub,maxmask+1)['nonpublication_next_adc_ready'] or not lemma(b,lower,pwm,nonpub,maxmask+1)['no_lost_compb']
            # A nonpublication restarts the warm ADC early enough that
            # the very next equality sees it complete. A publication
            # may miss the next invocation; the second subsequent one
            # is guaranteed because return is before the next equality.
            # Exactly 32 successful conversions per channel batch.
            # In a gap spanning ch full batches, at most ch skipped
            # compares follow a publication, hence <=33*ch spacings.
            gap=33*Q*ch+Q
            age=33*Q*(ch+1)+Q
            lateness=391*Q-gap-1
            consumption=AGE-age-256
            row=dict(fit_lemma=proof,whole_foreground_mask=m,
                general_mask_diagnostic=lemma(b,lower,pwm,nonpub,m),
                sufficient_mask_max=maxmask,channels=ch,
                publication_gap_cycles=gap,publication_gap_ms=gap/16000,
                sample_age_cycles=age,previous_reservation_lateness_cycles=lateness,
                previous_reservation_lateness_ms=lateness/16000,
                reserve_to_consume_cycles=consumption,reserve_to_consume_ms=consumption/16000,
                # This is NOT a result for the full scan. In particular,
                # the consecutive reservation window crosses fit calls.
                requires_lemma_over_entire_publication_window=True,
                global_foreground_mask_closed=not fg['unresolvedContexts'] and
                    not fg['changedReturnIContexts'] and fg['maskedCalleesAllClosed'])
            rows[board]=row
            print(board,json.dumps(row,sort_keys=True),flush=True)
    out.write_text(json.dumps(dict(tested_sha=t['tested_sha'],archive_sha256=digest,boards=rows,
        release_proof=False,transition_proved=False,whole_foreground_proof=False),indent=2)+'\n')
if __name__=='__main__':main()
