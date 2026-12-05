#!/usr/bin/env python3
"""Read-only, exact-image stationary Timer1 own-cycle diagnostic.

Reuses the archived conditional CFG walker, but validates its memory
specialization against this ELF's DWARF instead of copying layout offsets.
No assumption that ZMotion::scanInProgress() is true at a stationary fit.
This is not a transition, global IRQ admission or release proof.
"""
import argparse, io, json, pathlib, sys, zipfile, hashlib
from elftools.elf.elffile import ELFFile
from elftools.dwarf.dwarf_expr import DWARFExprParser
from elftools.dwarf.descriptions import describe_form_class

ROOT = pathlib.Path(__file__).resolve().parents[3]
OLD = ROOT/'zscan/2026-12-04/stationary-fit-service-9c1a9fda/service-proof.zip'
PREV = ROOT/'zscan/2026-12-05/integrated-service-44dc8d50'
sys.path.insert(0,str(PREV))
from fit_link_equivalence import Image as VerifiedImage

BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
OLD_SHA='16a33995c5a2bd94b0b74e90381ff1c3c10e329b393b8148ba483e660ce9fee3'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def members(raw, wanted):
    elf=ELFFile(io.BytesIO(raw))
    assert elf.has_dwarf_info(), 'missing DWARF'
    dw=elf.get_dwarf_info()
    parser=DWARFExprParser(dw.structs)
    result={k:{m:set() for m in v} for k,v in wanted.items()}
    for cu in dw.iter_CUs():
        for die in cu.iter_DIEs():
            name=die.attributes.get('DW_AT_name')
            if die.tag not in ('DW_TAG_class_type','DW_TAG_structure_type') or not name:
                continue
            cls=name.value.decode()
            if cls not in wanted: continue
            for child in die.iter_children():
                name=child.attributes.get('DW_AT_name')
                loc=child.attributes.get('DW_AT_data_member_location')
                if child.tag!='DW_TAG_member' or not name or not loc: continue
                m=name.value.decode()
                if m not in wanted[cls]: continue
                if describe_form_class(loc.form)=='constant':
                    off=loc.value
                else:
                    ops=parser.parse_expr(loc.value)
                    assert len(ops)==1 and ops[0].op_name=='DW_OP_plus_uconst',(cls,m,ops)
                    off=ops[0].args[0]
                result[cls][m].add(off)
    out={}
    for cls,fields in result.items():
        out[cls]={}
        for m,offsets in fields.items():
            assert len(offsets)==1, (cls,m,offsets)
            out[cls][m]=next(iter(offsets))
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=pathlib.Path,required=True)
    p.add_argument('--archive',type=pathlib.Path,required=True)
    p.add_argument('--sha',required=True)
    p.add_argument('--digest',required=True)
    p.add_argument('--out',type=pathlib.Path,required=True)
    a=p.parse_args()
    assert __debug__ and sha(OLD)==OLD_SHA and sha(a.archive)==a.digest
    sys.setrecursionlimit(20000)
    with zipfile.ZipFile(OLD) as old:
        src=old.read('analysis/scan-fit-timer1-idle.py').decode()
    # The original zero-TIFR3 premise is refined: model all disjoint
    # enabled compare and stale compare-flag patterns on healthy paths.
    # Other Timer3 vectors are not enabled by this contract. The two
    # unrelated TIFR3 bits are masked by TIMSK3, not assumed clear.
    for original,replacement in [
        ('def diagnostic(img, constants):','def diagnostic(img, constants, flags, mask):'),
        ('known[0x6e] = 5','known[0x6e] = 5\n    known[0x71] = mask'),
        ('r[int(args[0][1:])] = 0\n            rv','r[int(args[0][1:])] = flags\n            rv'),
    ]:
        assert src.count(original)==1, original
        src=src.replace(original,replacement)
    ns={'__name__':'archived_cfg'}
    exec(compile(src,'archived/scan-fit-timer1-idle.py','exec'),ns)
    linked=ns['import_path']('linked_motion',a.repo/'tools/avr-motion-diagnostics/linked_motion.py')
    constants=ns['import_path']('avr_constant',a.repo/'tools/task0034/avr_constant.py')
    irq=None
    rows={}
    with zipfile.ZipFile(a.archive) as z:
        irq=json.loads(z.read('task0032/irq-cpu.json'))
        assert irq['testedMerge']==a.sha
        for board in BOARDS:
            verified=VerifiedImage(z,board,a.sha)
            img=linked.Image(a.archive,board)
            # Every traversed instruction must match exact application HEX.
            img.code={pc:ins for pc,ins in img.code.items()
                      if pc in verified.inst and len(verified.inst[pc][0])==ins[0]
                      and verified.inst[pc][1]==ins[1]}
            layout=members(z.read(board+'/build/Repetier.ino.elf'),{
                'MoveQueue':('active_','count_'),
                'PrintLine':('task',),
                'ZMotion':('correctionTarget_','appliedCorrection_','scanInProgress_'),
                'ExtrusionOutput':('pendingSteps_','leadSteps_'),
            })
            print(board,'layout',layout,flush=True)
            q,d,zm,e=(layout[k] for k in ('MoveQueue','PrintLine','ZMotion','ExtrusionOutput'))
            # pendingSteps_ is zero at admission as well as lead; the
            # old proof already specialized the lead. Include both.
            offsets={
                'stepperWait':tuple(range(4)),
                'PrintLine::queue':tuple(range(q['active_'],q['active_']+2))+(q['count_'],),
                'PrintLine::direct':(d['task'],),
                'Printer::zMotion':tuple(range(zm['correctionTarget_'],zm['correctionTarget_']+4))
                    +tuple(range(zm['appliedCorrection_'],zm['appliedCorrection_']+4))
                    +(zm['scanInProgress_'],),
                'Printer::extrusionOutput':tuple(range(e['leadSteps_'],e['leadSteps_']+2))
                    +tuple(range(e['pendingSteps_'],e['pendingSteps_']+2)),
                'Printer::blockAll':(0,),
            }
            for sym,off in offsets.items():
                assert len(set(off))==len(off) and max(off)<img.sizes[sym],(sym,off,img.sizes[sym])
            ns['MASK_STATE']=offsets
            worst=None
            counts=[]
            # Compare bits A/B/C. Including C on a board without C is
            # conservative for the nonexpiry path. TIMSK3 has no
            # overflow/capture enables. TIFR3 may contain unrelated flags.
            for mask in range(0,16,2):
                for flag in range(0,16,2):
                    if flag&mask:continue
                    for extra in (0,1,32,33):
                        f=flag|extra
                        r=ns['diagnostic'](img,constants,f,mask)
                        counts.append([f,mask,r['timer1_own_body_upper_cycles']])
                        if worst is None or r['timer1_own_body_upper_cycles']>worst['timer1_own_body_upper_cycles']:
                            worst=r
            body=worst['timer1_own_body_upper_cycles']
            rr=irq['boards'][board]
            phase=rr['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']
            assert phase['compareSpacingCycles']==4096 and phase['visibleFlagToNextEqualityCycles']==4032
            lower=max(rr[str(i)]['ownCpuBodyCycles']+15 for i in [23,25,26,32])
            pwm=phase['phaseRestrictedPeakBodyCycles']+15
            r1=5+max(lower,pwm)+body+15
            rb=5+lower+pwm+3*(body+15)
            rows[board]={
                'exact_image_hashes':verified.hashes,'layout':layout,
                'specialized_offsets':offsets,'cases':counts,'worst_cfg':worst,
                'body_cycles':body,'conditional_r1_cycles':r1,
                'conditional_compb_cycles':rb,
                'conditional_response_pass':r1<3001 and rb<4032,
                'premises':['healthy no expiry, no transport/motion fault',
                    'no queued or direct motion, no stale Timer1 remainder',
                    'zero correction target/applied, scan movement flag false',
                    'zero E lead and debt, OCIE0A disarmed; TIMSK0=5',
                    'steady Timer1 minimum spacing 3001, chronological COMPB schedule',
                    'no other enabled sources, previous response/phase premises'],
            }
            print(board,'body',body,'T1',r1,'COMPB',rb,'cases',len(counts),flush=True)
    a.out.write_text(json.dumps({'tested_sha':a.sha,'artifact_digest':a.digest,
        'conditional_only':True,'release_proof':False,'transition_proved':False,
        'boards':rows},indent=2)+'\n')

if __name__=='__main__':main()
