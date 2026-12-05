#!/usr/bin/env python3
"""Re-evaluate #1953 stationary/re-entry and thermal certificates on #1984.

All previous certificates remain immutable. Reconstruct the previously
reviewed analyses from pinned archive inputs, change only image/source pins
for the new qualified revision, and compare the actual recomputed budgets.
Never silently accept changes to control paths or scalar proof conclusions.
"""
import argparse,hashlib,json,lzma,runpy,subprocess,sys,zipfile
from pathlib import Path
OLD='acbca7e8a2a9438274995afefa1d8274ec37ad54'
NEW='157251bf1d01988f58a43f5f9a2b301d6e75ff38'
TREE='aee9f376760b8545cdc574a6c92d1a64b9d8b249'
OLDZIP='154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0'
NEWZIP='b2a2489869517af60c65be32043243ac30543a4fd245dff6d1ee9aa2135d7914'
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def checked(path,h,compressed=False):
    data=path.read_bytes()
    if compressed:data=lzma.decompress(data)
    assert sha(data)==h,(path,sha(data),h)
    return data
def replace(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)
def patch(s,changes):
    for a,b in changes:
        assert a in s,a
        s=s.replace(a,b)
    return s
def execute(script,args):
    subprocess.run([sys.executable,str(script),*map(str,args)],check=True)
def write(path,s):
    path.write_text(s);print('SCRIPT',path.name,sha(path.read_bytes()),flush=True)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('evidence','repo','recovered','old','new','out'):p.add_argument(key,type=Path)
    a=p.parse_args()
    assert sha(a.old.read_bytes())==OLDZIP and sha(a.new.read_bytes())==NEWZIP
    a.out.mkdir(parents=True,exist_ok=True)
    zscan=a.evidence/'zscan/2026-12-05';src=zscan/'thermal-host-081c0422'
    git=lambda *args:subprocess.check_output(['git','-C',str(a.repo),*args],text=True).strip()
    assert git('rev-parse','HEAD')==NEW and git('rev-parse','HEAD:Repetier')==TREE
    expected={}
    for line in git('ls-tree','-r','HEAD','Repetier').splitlines():
        meta,path=line.split('\t',1)
        if path.endswith(('.c','.cpp','.h','.hpp','.ino','.S')):
            expected[path.removeprefix('Repetier/')]=meta.split()[2]
    assert len(expected)==174
    original=runpy.run_path(str(src/'rebind1953.py'))
    prepared=original['prepared']
    eqdir=zscan/'integrated-idle-adc-4059e4df'
    sys.path.insert(0,str(eqdir))
    eq=runpy.run_path(str(eqdir/'fit_equivalence.py'))
    changes={'Communication.cpp','TemperatureControl.cpp'}
    source_rows={}
    with zipfile.ZipFile(a.old) as old,zipfile.ZipFile(a.new) as new:
        for b in BOARDS:
            x,y=prepared(old,b),prepared(new,b)
            assert x.keys()==y.keys()
            assert {k:blob(v) for k,v in y.items()}==expected
            assert {k for k in x if x[k]!=y[k]}==changes
            fit=eq['compare'](eq['Image'](old,b,OLD),eq['Image'](new,b,NEW))
            assert fit['mapped_instruction_count']==2290
            source_rows[b]=dict(prepared_count=len(y),changed=sorted(changes),fit_equivalence=fit)
    (a.out/'fit-source-rebind.json').write_text(json.dumps(dict(tested_sha=NEW,production_tree=TREE,boards=source_rows,releaseProof=False),indent=2)+'\n')
    # Identical carry transformation as the previously green #1953
    # reproduction; no new graph cuts, cost changes or path exclusions.
    path=a.recovered/'transition/idle_carry_bound.py'
    s=checked(path,'c617c3d56c6e8ef1458f45648e219e0f44880001ca43256be7c226b9b65c1235').decode()
    s=replace(s,'    CUTS={"__vector_17": COMMON+MODE_CUTS[mode],**HELPERS}', '''    # Exact #1953 vector layout: inserted third NOP at old CLI offset.
    shifted=lambda off: off+2 if off>=0x1e0 else off
    CUTS={"__vector_17": [(shifted(off),op,shifted(dst),why) for off,op,dst,why in COMMON+MODE_CUTS[mode]],**HELPERS}''')
    s=replace(s,"    sample = root + (0x2e4 if mode=='validation' else 0x226)\n    final = root + (0x2fc if mode=='validation' else 0x23e)","    sample = root + shifted(0x2e4 if mode=='validation' else 0x226)\n    final = root + shifted(0x2fc if mode=='validation' else 0x23e)")
    s=replace(s,"    def raw(pc): return inst[pc][0].hex()","    def raw(pc): return inst[pc][0].hex()\n    assert [raw(root+i) for i in range(0x1da,0x1e4,2)]==['7894','0000','0000','0000','f894']")
    original['checked_write'](path,s,original['PATH_SHA'])
    s=checked(src/'stationary_rebind.py.xz','6d945583aa68e5b14004bf9b6d43bafa0a7021636ea40c0bbdad04111a0ce99d',True).decode()
    s=replace(s," '1949':('081c0422d16bba5119c3ca2b09a934d7e8b7cd8a','c09b8622088f30f593cb9e12136af735e3797262a965d3018c2ce8dbcc847dd0')}"," '1953':('acbca7e8a2a9438274995afefa1d8274ec37ad54','154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0')}")
    s=s.replace("PINS['1949'][0]","PINS['1953'][0]").replace('c617c3d56c6e8ef1458f45648e219e0f44880001ca43256be7c226b9b65c1235',original['PATH_SHA']).replace('==[721,762,655]','==[721,762,656]').replace("own['carry']+2*other","own['carry']+3*other")
    s=s[:s.index('def main():')]+'''def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('new',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    result=run(a.new,'1953')
    a.out.write_text(json.dumps({'new':result,'scope':'Same reviewed healthy stationary and clean final-validation premises; three bounded nested IRQ admission opportunities in carry; no general moving-entry, thermal grant, hardware or release proof.','releaseProof':False},indent=2)+'\\n')
if __name__=='__main__':main()
'''
    assert sha(s.encode())==original['WRAPPER_SHA']
    s=patch(s,[(OLD,NEW),(OLDZIP,NEWZIP)])
    wrapper=a.recovered/'stationary_rebind.py';write(wrapper,s)
    stationary=a.out/'stationary-rebind.json'
    execute(wrapper,[a.new,stationary])
    old_stationary=checked(src/'reentry-1953-reports/stationary-rebind.json.xz',original['STATIONARY_SHA'],True)
    ns=json.loads(stationary.read_bytes())['new'];os=json.loads(old_stationary)['new']
    assert ns['tested_sha']==NEW and ns['archive_sha256']==NEWZIP
    # Detailed graph witnesses include linked addresses, but all outer
    # budgets, recurrence and event-prefix numeric results must match.
    for b in BOARDS:
        n,o=ns['boards'][b],os['boards'][b]
        assert n.keys()==o.keys()
        for k in n:
            if k not in ('paths','adc_prefix'):
                assert n[k]==o[k],(b,k,n[k],o[k])
        print('STATIONARY',b,n['transition']['normalization_upper_cycles'],n['ordinary_adc_ready_slack_cycles'],n['reserve_budget_cycles'],flush=True)
    s=checked(src/'stationary_reentry_1951.py.xz','4343799541158e602170520ec8e12379f444ff9c504519e8715bf7a3381b9568',True).decode()
    s=s.replace("PIN='"+original['OLD']+"'","PIN='"+OLD+"'").replace("REF='081c0422d16bba5119c3ca2b09a934d7e8b7cd8a'","REF=PIN").replace("ZIP='"+original['OLD_ZIP']+"'","ZIP='"+OLDZIP+"'").replace("REF_ZIP='c09b8622088f30f593cb9e12136af735e3797262a965d3018c2ce8dbcc847dd0'","REF_ZIP=ZIP").replace("REPORT='71cb0a52214b959e133001b411081eadfaa40ee15b2dbd219a3b49a86a9bfa16'","REPORT='"+original['STATIONARY_SHA']+"'").replace(original['OLD_HAL'],original['NEW_HAL'])
    assert sha(s.encode())==original['REENTRY_SHA']
    s=patch(s,[(OLD,NEW),(OLDZIP,NEWZIP),(original['STATIONARY_SHA'],sha(stationary.read_bytes()))])
    reentry=a.recovered/'stationary_reentry.py';write(reentry,s)
    report=a.out/'stationary-reentry.json';execute(reentry,[a.new,a.new,stationary,report])
    old_reentry=json.loads(checked(src/'reentry-1953-reports/stationary-reentry.json.xz',original['REPORT_SHA'],True))
    nr=json.loads(report.read_bytes());assert nr['tested_sha']==NEW and nr['archive_sha256']==NEWZIP
    for b in BOARDS:
        n,o=nr['boards'][b],old_reentry['boards'][b]
        assert {k:v for k,v in n.items() if k!='image_sha256'}=={k:v for k,v in o.items() if k!='image_sha256'},b
        print('REENTRY',b,n['fresh_channel_publications_upper_from_validation_return'],n['post_entry_publication_to_first_DMS_lower_separation'],flush=True)
    # Exact new thermal own-work report already independently reproduced.
    th=a.recovered/'thermal.json'
    th.write_bytes(checked(src/'thermal-bound-1984.json.xz','eb3862212a5aab2ffa8fbddbd90b6bc0fdad44dcdaf60482df78b55e1f18247c',True))
    s=checked(src/'thermal_bound.py.xz','b5163cbc7c7311765ac2648b5220fe0de9eca6423a784a9811b49b8aaa1c1f84',True).decode()
    s=patch(s,[(OLD,NEW),(OLDZIP,NEWZIP),('d9eaf56762379f045327a3a9cfc3f059fd63208b4dc61a7ddf2e09e3b60ce44b','0548fb185ed74aa835e84c3de88f02da5d34669eb612e47f0ae8e090c09d59ca')])
    original['checked_write'](a.recovered/'thermal_bound.py',s,'86a6ede73c5c182144b48bd127f642b09d5a0d28eaad235061a60eea34edcddf')
    s=checked(src/'thermal-compose-1953.py.xz','0b491ac5ca4837ba330226307e72937fecda19b5ea6a55aff192370e5084d898',True).decode()
    s=patch(s,[('307b964cf625d17093883475a4bfd2d1adb61b1df9ab37c17217210195db4f55',sha(th.read_bytes())),(original['STATIONARY_SHA'],sha(stationary.read_bytes()))])
    compose=a.recovered/'thermal-compose-1984.py';write(compose,s)
    composition=a.out/'thermal-composition.json';execute(compose,[a.new,th,stationary,composition])
    old_comp=json.loads(checked(src/'thermal-composition-1953.json.xz','793b2310f133ba479ed83719a619f5838ae850b812328c1de1861564599866a8',True))
    nc=json.loads(composition.read_bytes());assert nc['source']==NEW
    for b in BOARDS:
        # Exact thermal graph can relocate, or contain an equal-cost
        # layout change. Do not ignore any numeric timing result.
        n,o=nc['boards'][b],old_comp['boards'][b]
        assert {k:v for k,v in n.items() if k!='reachable_thermal_nodes'}=={k:v for k,v in o.items() if k!='reachable_thermal_nodes'},b
    s=checked(src/'thermal-authorization-1953.py.xz','0c1cd8674a7dc04723dd14b73437660a793dc373f187f0ef91bed7dafb47e490',True).decode()
    s=patch(s,[(OLD,NEW),(OLDZIP,NEWZIP),('793b2310f133ba479ed83719a619f5838ae850b812328c1de1861564599866a8',sha(composition.read_bytes())),(original['STATIONARY_SHA'],sha(stationary.read_bytes()))])
    auth_script=a.recovered/'thermal-authorization-1984.py';write(auth_script,s)
    auth=a.out/'thermal-authorization.json';execute(auth_script,[a.new,composition,stationary,auth])
    old_auth=json.loads(checked(src/'thermal-authorization-1953.json.xz','0f0ea656fc143cfe08c44d9961c4d0217166eeff75e9f4a4ef7c282988809e66',True))
    na=json.loads(auth.read_bytes());assert na['source']==NEW
    for b in BOARDS:
        n,o=na['boards'][b],old_auth['boards'][b]
        # Local guard diagnostics may include instruction addresses.
        # Compare scalar guard values and all outer arithmetic.
        assert {k:v for k,v in n.items() if k!='local_guard'}=={k:v for k,v in o.items() if k!='local_guard'},b
        for k in ('verified','guardSatisfied','guardCycles','progressCheckToGrantCycles','pwmProgressToLastHighCycles','progressCheckToWdiCycles'):
            assert n['local_guard'][k]==o['local_guard'][k],(b,k)
        print('AUTHORIZATION',b,n['guard_headroom_ticks'],n['max_sample_age_through_consume_ticks'],flush=True)
    # Recovery arithmetic from prior all-off proof with *new* exact-image
    # inputs and independently verified new finite endpoints.
    old_recovery=json.loads(checked(src/'alloff-certificate.json.xz','fba25054385d1c7a75416d911d49f82a3827d8d1a57edffae1ebb6132c04439d',True))
    finite=json.loads(checked(src/'alloff-certificate-1984.json.xz','554f973717dca4390887780e4ace0992e32c0471edf4ef43ecfca1a763be78cd',True))
    assert finite['source']==NEW and finite['archive']==NEWZIP
    rows={};P=391*4096;Q=256
    for b in BOARDS:
        st=ns['boards'][b];re=nr['boards'][b];co=nc['boards'][b];au=na['boards'][b]
        J=st['compb_return_upper_from_equality'];rotation=re['post_reentry_complete_batch_rotation_upper']
        assert rotation==(64*(re['ADC_channels']+1)+1)*4096+2*J
        recovery=Q+J+rotation
        E=co['latest_service_entry_from_equality'];B=co['full_pass']['wall_upper']
        assert E+co['reserve']['wall_upper']<=st['reserve_budget_cycles']<P
        assert E+B<P and au['guard_headroom_ticks']>0 and au['new_publication_strict_slack']>0
        complete=recovery+P+E+B
        assert complete<65536*Q
        assert recovery==old_recovery['boards'][b]['allChannelsEligiblePublicationUpper']
        assert complete==old_recovery['boards'][b]['conditionalFirstCompleteGrantSetUpper']
        f=finite['boards'][b];assert not f['semanticDifferencesFrom1953']
        for case in f['cases']:
            assert case['firstAllEligiblePublication']-case['wrap']<=recovery
            assert case['lastInitialGrant']-case['wrap']<=complete
        rows[b]=dict(publications_upper=recovery,complete_grant_set_upper=complete,
                     verified_finite_cases=len(f['cases']),paired_grants=f['grantsPaired'])
        print('RECOVERY',b,recovery,complete,flush=True)
    (a.out/'alloff-recovery.json').write_text(json.dumps(dict(source=NEW,archive=NEWZIP,boards=rows,scope='same conditional healthy stationary all-off recovery premises as #1953; actual accepted service entry requirement still open; no production modification',releaseProof=False),indent=2)+'\n')
if __name__=='__main__':main()
