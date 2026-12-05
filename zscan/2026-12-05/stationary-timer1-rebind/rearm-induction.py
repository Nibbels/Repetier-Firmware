#!/usr/bin/env python3
"""Conditional stationary rearm, ADC cadence, and OVF admission bound.

The response proof distinguishes OCR0B rearm from completion of COMPB.
It uses exact healthy idle T1 own work, a prefix bound including all
disjoint lease flag patterns, and the linked aggregate foreground work.
It is an induction from an established chronology, not initialization or
whole scan qualification.
"""
import base64,gzip,hashlib,json,pathlib,sys,zipfile
from run import members,BOARDS,ROOT
from fit_link_equivalence import Image as VerifiedImage

HERE=pathlib.Path(__file__).resolve().parent
T=3001; Q=4096; E=15; FLAG=64; T1FLAG=2; ADC=1792
CHANNELS=dict(zip(BOARDS,(2,4,4,3)))
def sha(raw): return hashlib.sha256(raw).hexdigest()
def decode(folder,name):
    p=HERE/folder
    m=json.loads((p/'manifest.json').read_text())[name]
    raw=gzip.decompress(base64.b64decode((p/(name+'.gz.b64')).read_text()))
    assert sha(raw)==m['sha256'] and len(raw)==m['bytes']
    return json.loads(raw)

def linked_prefixes(repo,archive,tested,digest):
    import subprocess
    old=ROOT/'zscan/2026-12-04/optimizer-pr133/native-preflight/timer1-transition-native.zip'
    assert subprocess.check_output(['git','-C',str(ROOT),'hash-object',str(old)],text=True).strip()=='404deaaf9af23dec6c11ade0edf1fe4fd91a6698'
    with zipfile.ZipFile(old) as z:
        raw=z.read('timer1-cycles.py')
        assert sha(raw)==json.loads(z.read('manifest.json'))['timer1-cycles.py']
    src=raw.decode()
    patches=[
        ('from artifact import BOARD_NAMES, add_identity_args, check_helpers, verify',''),
        ('def diagnostic(img, constants, allow_remainder, prefix_only=False, inherited_remainder=None, active_guard=False):','def diagnostic(img, constants, allow_remainder, prefix_only=False, inherited_remainder=None, active_guard=False, flags=0, mask=0):'),
        ('known[0x6e] = 5','known[0x6e] = 5\n    known[0x71] = mask'),
        ('r[int(args[0][1:])] = 0\n            rv','r[int(args[0][1:])] = flags\n            rv'),
    ]
    for a,b in patches:
        assert src.count(a)==1,a
        src=src.replace(a,b)
    ns={'__name__':'archived_cfg'}
    exec(compile(src,'archived/timer1-cycles.py','exec'),ns)
    sys.setrecursionlimit(20000)
    imp=ns['import_path']
    linked=imp('linked_motion',repo/'tools/avr-motion-diagnostics/linked_motion.py')
    constants=imp('avr_constant',repo/'tools/task0034/avr_constant.py')
    out={}
    with zipfile.ZipFile(archive) as z:
        for b in BOARDS:
            verified=VerifiedImage(z,b,tested)
            img=linked.Image(archive,b)
            img.code={pc:ins for pc,ins in img.code.items() if pc in verified.inst and len(verified.inst[pc][0])==ins[0] and verified.inst[pc][1]==ins[1]}
            layout=members(z.read(b+'/build/Repetier.ino.elf'),{
                'MoveQueue':('active_','count_'),'PrintLine':('task',),
                'ZMotion':('correctionTarget_','appliedCorrection_','scanInProgress_'),
                'ExtrusionOutput':('pendingSteps_','leadSteps_')})
            q,d,zm,e=(layout[k] for k in ('MoveQueue','PrintLine','ZMotion','ExtrusionOutput'))
            offsets={'stepperWait':tuple(range(4)),'PrintLine::queue':tuple(range(q['active_'],q['active_']+2))+(q['count_'],),
                'PrintLine::direct':(d['task'],),'Printer::zMotion':tuple(range(zm['correctionTarget_'],zm['correctionTarget_']+4))+tuple(range(zm['appliedCorrection_'],zm['appliedCorrection_']+4))+(zm['scanInProgress_'],),
                'Printer::extrusionOutput':tuple(range(e['leadSteps_'],e['leadSteps_']+2))+tuple(range(e['pendingSteps_'],e['pendingSteps_']+2)),
                'Printer::blockAll':(0,)}
            for sym,off in offsets.items(): assert len(set(off))==len(off) and max(off)<img.sizes[sym]
            ns['MASK_STATE']=offsets
            cases=[];worst=None
            for mask in range(0,16,2):
                for flag in range(0,16,2):
                    if flag&mask:continue
                    for extra in (0,1,32,33):
                        f=flag|extra
                        r=ns['diagnostic'](img,constants,False,True,flags=f,mask=mask)
                        cases.append([f,mask,r['timer1_own_body_upper_cycles']])
                        assert not r['nested_instruction_sites']
                        if worst is None or r['timer1_own_body_upper_cycles']>worst['timer1_own_body_upper_cycles']:worst=r
            out[b]={'cases':cases,'worst':worst,'layout':layout,'image_hashes':verified.hashes}
            print('PREFIX',b,worst['timer1_own_body_upper_cycles'],flush=True)
    return out

def compose(prefix,body,pwm,write,L,B,ch,tail):
    # T1: while its flag is pending, no lower vector can be newly selected.
    # A lower carry and the initial/resumed foreground work are allowed.
    H=body+E
    t1_write=T1FLAG+max(pwm+E,L)+B[2]+E+prefix
    # After the temporary TOP commit, the final TOP is >= TCNT1+128
    # (or nominal 3000); the independently measured/proved tail must fit.
    t1_slack=T-t1_write
    assert t1_slack>0 and tail<128
    # COMPB case A: no lower ISR running at flag visibility. At most
    # one old T1 job plus two T1 releases in a Q-long horizon.
    # Case B: lower ISR other than previous COMPB carried. At its
    # selection there was no visible pending T1, and its duration <=L.
    # Case C: previous COMPB carried. Same priority observation, but
    # charge only its remaining time; previous equality + S + pwm.
    # Count from at most two clocks before lower ISR selection.
    assert 2*T>Q+L+T1FLAG and 2*T>Q+pwm+E+T1FLAG
    F=B[4] # in-flight + up to three post-RETI ordinary instructions
    a=FLAG+3*H+F+E
    b=FLAG+L+2*H+F+E
    S=max(a,b)
    carry_recurrence=pwm+2*H+F+E
    R=S+pwm
    rearm=S+write
    # If carry C persists at visibility, delay from current equality
    # through its return <= S+pwm-Q, including flag phase. The recurrence
    # is inductive when carry_recurrence <= Q.
    assert S<Q and carry_recurrence<=Q and rearm<Q and R<2*Q
    # Each successful ADC service restarts the warm converter before
    # return. The second following equality is sufficiently late even
    # when the first occurs while the preceding body is running.
    adc_slack=2*Q-R-ADC
    assert adc_slack>0
    gap=2*Q*32*ch+R
    age=2*Q*32*(ch+1)+R
    return dict(t1_temporary_top_response=t1_write,t1_slack=t1_slack,
        compb_case_no_lower_carry=a,compb_case_other_lower_carry=b,
        compb_previous_carry_recurrence=carry_recurrence,compb_induction_slack=Q-carry_recurrence,
        compb_equality_to_body_entry=S,compb_equality_to_rearm=rearm,
        compb_rearm_slack=Q-rearm,compb_equality_to_return=R,
        second_adc_check_slack=adc_slack,channels=ch,
        publication_gap_cycles=gap,publication_gap_ms=gap/16000,
        sample_age_cycles=age,previous_reservation_lateness_cycles=391*Q-gap-1,
        previous_reservation_lateness_ms=(391*Q-gap-1)/16000,
        reserve_to_consume_cycles=6250*256-age-256,
        reserve_to_consume_ms=(6250*256-age-256)/16000)

def ovf_cover(r,pwm,B,L):
    # A continuously pending OVF has no new lower-priority arrivals.
    # Use a fixed deadline horizon W and count all higher ISR jobs
    # intersecting it (including carry-ins), not utilization.
    R=r['compb_equality_to_return']
    peak=pwm['phaseAndRearmDiagnostic']['phaseRestrictedPeakBodyCycles']
    extra=pwm['eventSurchargeCycles']
    H=729+E
    def cover(W):
        nt=W//T+2
        np=(W+R)//Q+1
        n=1+1+nt+np
        if n>=len(B):return None
        # Intersecting PWM jobs form a contiguous sequence; event
        # spacings 128,62,32 and two consecutive key scans in each four.
        counts={'heaterFrame':(np+127)//128,'compensation':(np+61)//62,
                'adcPublication':(np+31)//32,'keyScan':2*(np//4)+min(np%4,2)}
        assert pwm['candidateMinAverageSpacingInvocations']==dict(heaterFrame=128,compensation=62,adcPublication=32,keyScan=2)
        pw=min(np*(peak+E),np*(pwm['baseBodyCycles']+E)+sum(extra[k]*v for k,v in counts.items()))
        c=64+L+nt*H+pw+B[n]+E
        return dict(horizon=W,t1_jobs=nt,pwm_jobs=np,foreground_allowance=n,pwm_cycles=pw,
                    pwm_event_counts=counts,response_to_vector_entry=c,slack=W-c)
    # Strictly less than the next /64 overflow (256 ticks).
    result=cover(16383)
    assert result is not None
    if result['slack']<0:
        return dict(proved=False,deadline_case=result)
    # A smaller horizon is a stronger conservative sufficient cover.
    for w in range(1,16384):
        q=cover(w)
        if q and q['slack']>=0:return dict(proved=True,deadline_case=result,earliest_cover=q)
    raise AssertionError('no cover')

def main():
    repo,archive,fgfile,out=map(pathlib.Path,sys.argv[1:])
    digest=sha(archive.read_bytes()); fg=json.loads(fgfile.read_text())
    t=decode('reports-2d3b1643','stationary-timer1.json')
    pwm=decode('transition-and-lcd-2d3b1643','pwm-carry.json')
    tested=t['tested_sha']
    assert fg['tested_sha']==tested and fg['archive_sha256']==t['artifact_digest']==digest
    assert pwm['tested_sha']==tested if 'tested_sha' in pwm else True
    prefixes=linked_prefixes(repo,archive,tested,digest)
    rows={}
    with zipfile.ZipFile(archive) as z:
        a73=json.loads(z.read('a73-linked.json'))
        irq=json.loads(z.read('task0032/irq-cpu.json'))
        tail=json.loads(z.read('task0032/compare-tail.json'))
        assert a73['merge']==irq['testedMerge']==tail['candidate_sha']==tested
        for b in BOARDS:
            tr=t['boards'][b]; p=pwm['boards'][b]['direct_idle_path']; ph=p['phaseAndRearmDiagnostic']
            assert tr['body_cycles']==729
            assert ph['compareSpacingCycles']==Q and ph['compareFlagDelayCycles']==FLAG
            assert ph['entryCyclesExcluded']
            rr=irq['boards'][b]
            assert not any(rr[str(i)]['interruptOpenSites'] for i in [22,23,25,26,32])
            L=max(rr[str(i)]['ownCpuBodyCycles']+E for i in [23,25,26,32])
            w=fg['boards'][b]['work']
            B=[x['upperCycles'] for x in w['timer3WrapCorrelated']]
            P=ph['phaseRestrictedPeakBodyCycles']; A=ph['bodyThroughOcr0bWriteUpperCycles']
            f=prefixes[b]['worst']['timer1_own_body_upper_cycles']
            c=compose(f,tr['body_cycles'],P,A,L,B,CHANNELS[b],tail['boards'][b]['max_cycles'])
            d=ovf_cover(c,p,B,L)
            rows[b]={'stationary':c,'overflow':d,'prefix':prefixes[b],'pwm_body':P,'pwm_write_prefix':A,'lower_carry':L,
                     'aggregate_foreground_unrestricted':[x['upperCycles'] for x in w['unrestricted']],
                     'aggregate_foreground_wrap_correlated':B}
            print('STATIONARY',b,json.dumps(c,sort_keys=True),'OVF',json.dumps(d,sort_keys=True),flush=True)
    out.write_text(json.dumps(dict(tested_sha=tested,archive_sha256=digest,boards=rows,release_proof=False,
        scope='Continuous healthy stationary ownership, no extra vector or per-vector masking of T1/COMPB/OVF, ordered compare and overflow chronology, valid clock and object ownership. Not whole scan, caller deadline, or hardware proof.'),indent=2)+'\n')
if __name__=='__main__':main()
