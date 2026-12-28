"""Cross-check all six routes against level and report signed Timer1 headroom."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch
from solo_due_check import trace,controls,endpoint,checks
import solo_due_check as prior
from solo_level_budget import budget,test_windows
from solo_level_run import IMAGES,WetTie,group

SITES={'levelreuse':(0x17150,0x14454),'levelinline':(0x10e64,0x2b832)}
RECORDS={
    'levelreuse':'1fc85c985ffdcae7780bd31c770d23bfd1f16a77363b728e677537993c13f6ac',
    'levelinline':'8f025fef815e24548accd95f044fb541c6d164c62d2caee7e8d8fb9c0224f14d',
}


def baseline(objdump,folder,records,candidate,name):
    with patch.dict(checks.EXTRA,prior.IMAGES),patch.dict(checks.SITES,prior.SITES),patch.dict(checks.RECORDS,prior.RECORDS):
        checks.sites(objdump,folder,'level')
        checks.bind('level',[records])
    def source(root):
        tree=root/'source/Repetier'
        return {p.relative_to(tree).as_posix():sha256(p.read_bytes()).digest()
                for p in tree.rglob('*') if p.is_file()}
    before,after=source(folder),source(candidate)
    assert before.keys()==after.keys()
    changes={'HAL.cpp','PrintJob.h'} if name=='levelinline' else {'HAL.cpp'}
    assert {k for k in before if before[k]!=after[k]}==changes
    d=checks.read(records)
    result=checks.long_route(d)
    result.update(checks.intervals(d,result))
    print('BASE',json.dumps(budget(d,result)),flush=True)
    return result


def ramps(records,name):
    for case in ('dry','wet','split'):
        d=checks.read(records,'ramp' if case=='wet' else case)
        assert 'failed' not in d
        if name=='levelreuse' and case=='wet':
            tie=d['tie']
            assert tie['at']==WetTie.at_clock
            assert (tie['old'],tie['counter'],tie['ocr'])==(182,183,185)
            assert [tie[k]-tie['at'] for k in ('previous','change','clear','next')]==[-32768,22,24,192]
            # The flag was already sticky. Both orders clear the previous
            # pending event. Only event-wins retains the new compare.
            prior_clear=dict(bit=2,firstPending=tie['previous'],cycle=tie['at'],reason='W1C')
            second_clear=dict(bit=2,firstPending=tie['at'],cycle=tie['clear'],reason='W1C')
            assert tie['histories']==[[prior_clear],[prior_clear,second_clear]]
            print('CONVERGED',json.dumps(tie),flush=True)
        else:
            assert 'tie' not in d
        print('RAMP',json.dumps(checks.audit(d,case,1)),flush=True)


def detail(d):
    from bisect import bisect_right
    x=[t for t,axis,s,r,*_ in d['pulses'] if t>d['commands'][7] and not axis and r]
    pos=0
    before=[]
    for t,sign,r,n in d['extruder']:
        if not r:
            continue
        if sign==-1:
            before.append((pos,bisect_right(x,t)))
        pos+=sign
    assert pos==896
    # First 1,402 X steps move back. Counts include those steps.
    ends=[1402-checks.position(15)+checks.position(n) for n in (44,237,239,270)]
    assert ends==[2286,8168,8229,9174] and len(x)==ends[-1]
    retired,=[t for t,old,new,pc in d['depths'] if new<old and bisect_right(x,t)==ends[1]]
    publish,=[t for t,n,*_ in d['rateTrace']['pub'] if n==240]
    leads=[]
    prior=0
    updates=[r for r in d['eLog']['writes'] if r[2] in (0xa37,0xa38)]
    for hi,lo in zip(updates[::2],updates[1::2],strict=True):
        assert (hi[2],lo[2])==(0xa38,0xa37) and not hi[3]
        i=bisect_right(x,lo[0])
        if 2266<=i<=2286 or 8214<=i<=8229:
            leads.append([i,prior,lo[3]])
        prior=lo[3]
    assert not prior
    return dict(reverse=before,lead=leads,pub240minusRetire237=publish-retired,
                gaps=[x[i]-x[i-1] for i in (ends[2]-1,ends[2])])


def check(objdump,folder,records,booking,base_folder,base_records):
    with patch.dict(group.HEX,{key:v[0] for key,v in IMAGES.items()}):
        name=group.identify(folder)
    assert name in IMAGES
    test_windows()
    old=baseline(objdump,base_folder,base_records,folder,name)
    with patch.dict(checks.EXTRA,IMAGES),patch.dict(checks.SITES,SITES),patch.dict(checks.RECORDS,RECORDS):
        linked=checks.sites(objdump,folder,name)
        checks.bind(name,[records])
    ramps(records,name)
    d=checks.read(records)
    assert 'tie' not in d
    report=checks.long_route(d)
    report.update(checks.intervals(d,report))
    print('LONG',json.dumps(report),flush=True)
    print('FLOOR',json.dumps(budget(d,report)),flush=True)
    delta={k:report['core'][k]-old['core'][k] for k in ('own','free','time','speed')}
    delta['speed']=round(delta['speed'],3)
    for k in ('entry','tail'):
        delta[k]=report[k]-old[k]
    assert delta['entry']+delta['tail']==delta['own']
    print('DELTA',json.dumps(delta),flush=True)

    board=folder/group.joint_auto.BOARD
    entry,=re.findall(r'^([0-9a-f]+) 00000040 [tT] ExtrusionOutput::drain\(\).*$',(board/'symbols.txt').read_text(),re.M)
    pc=int(entry,16)+32
    assert re.search(rf'^\s*{pc-4:x}:\s+80 93 43 0a\s+sts\s+0x0A43, r24', (board/'disassembly.txt').read_text(),re.M)
    endpoint.terms(booking)
    timing=json.loads(booking.read_bytes())['timing']
    ref=checks.read(records,'feed')
    for ms in (0,275):
        d=checks.read(records,'pause275') if ms else ref
        assert 'tie' not in d and 'failed' not in d
        assert all(not (s['lines'] or s['queued'] or s['terminal'] or s['loss'] or s['e']) for s in d['states'])
        summary=checks.inspect(d,ms,ref,**linked)
        edges=detail(d)
        assert len(edges['reverse'])==summary['reverse']
        old_edges=detail(checks.read(base_records,'pause275' if ms else 'feed'))
        print('BACKSTEPS',json.dumps(dict(level=old_edges,candidate=edges)),flush=True)
        print('FEED',json.dumps(summary),flush=True)
        print('RATE',json.dumps(checks.test(d,summary)),flush=True)
        result=trace(d,d['eLog'],pc,timing)
        result['controls']=controls(d,d['eLog'],pc,timing)
        print('E',json.dumps(result),flush=True)
        window=checks.scan(d)
        checks.dense(d,window)
        print('WINDOW',json.dumps(window),flush=True)
    print(name,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:
        raise SystemExit('Supply OBJDUMP build-dir completed-routes booking.json level-build level-routes')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
