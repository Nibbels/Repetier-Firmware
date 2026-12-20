"""Linked junction comparison on the four canonical images, not release proof.

Supply #2962, test archive, exact candidate commit and ZIP SHA-256.
Append --shared-text only for the additional ten reviewed text changes.
Use PYTHONPATH=tools/task0032:tools/task0034. Only the reviewed rest
search and (after #304) the pinned admission filter may differ. Nothing here
establishes indirect register writes, a stack proof or a WCET.
"""
from hashlib import sha256
from pathlib import Path
from statistics import median
from unittest.mock import patch
from zipfile import ZipFile
import json
import os
import sys
import h3_flow as h3
import irq_pending

REFERENCE = '7b837f331805219ab5162a3d00baf919281d3099'
BASE = 'bd70c66991aa5f4f55c595b81de1572428250aca973e1caeadeabd481f559b6a'
SOURCE = '340eaeb706825da4275c78063973696fdb613cce0c5bb9d477d716f210ede14f'
JUNCTION = ('64d550f107d5b18dbac521a303d33ff234848ae8','1fa3f5aab97491c408dea578ddb31a28df020e7a')
INITIAL = 'c5d305a9933cf1bf74c1e3f3795f944eed978b88'
EARLY_REFILL = '55a223425c069efd233bc2d09a13604f26657381cb99b0dd90b72fe684589ad9'
REFILL = '25f5957888483770590cc475dc13225904043516a58a13e0f2ca88307bf506f6'
REFILL_REVISIONS = ('a7355261de652fdf140f37fff2fe000dc4ca0934','3f93190bb518096c79cf6f79a84b6de1cb41835e')
PAIR = 'f9efe7185492cd7b98799c2176cec1596ab3bfb058699ede890cb94187e5d020'

SCAN_TEXT = {
    'BedMeshStorage.h': '022822baa9e3e8829983ef2f0062321af04d329fed157c042dc3376bfc112a42',
    'Communication.cpp': 'a56e3d7ee969e71d058223f65bdb2707a7a1565f945dcd1d523bb2c9e827567c',
    'Communication.h': '507501f6225dc959e5ab79b17e6c12ea0a71fcdabe55f231be9de52925ae027d',
    'GCodeMotion.cpp': '6d743e3b34adb6c287618bae5bf5384e94e4492d36e4da85813e82dc56ee28b6',
    'HeatBedScan.cpp': 'e6914c61ad26ab663441dfb59d0e37e2eb2a22aeaf0a38c987da7cdf8ba59111',
    'ScanProbe.cpp': '30680c910f67ac7afa35bac79aad961873769583d18aae6364d68f50aa9fe2f3',
    'ScanProbe.h': 'ea3f784d4fd3134c290e89dc8e2134f10dde0299a7fc24c2e42e98f73dbc3a9e',
    'UiActions.cpp': '29cb5d070da5f62c52f6065e40540a6b2b2773d157b38df0ac219accc5a0bb85',
    'UiSettings.cpp': '55ecf4eb02bc8c74bf4034bf2718eb2e69881aae6b76354d1accdbdfbbe98518',
    'ZOffsetScan.cpp': '96602a92cb41ad106c4aafe922be1c875cddc1e84f9afb12d0f4bdc90641d87d',
}


def inspect(z,sha):
    summary,gate,ramp = [json.loads(z.read(n+'.json')) for n in
                         ('summary','a73-linked','task0032/linked-ramp')]
    assert len(z.namelist()) == len(set(z.namelist()))
    assert sha==summary['sha']==gate['merge']==ramp['candidate_sha']
    assert not summary['failures'] and not gate['archiveFailures']
    assert set(ramp['boards'])==set(gate['boards'])==set(summary['targets'])==set(h3.ctl.BOARDS)
    p0=gate['p0SoftwareGate']
    checks=list(p0['sharedChecks'].values())+[v for b in p0['boardChecks'].values() for v in b.values()]
    print(sha,'P0',sum(checks),len(checks),'releaseProof',gate['releaseProof'],flush=True)
    return summary['targets'],gate['boards'],ramp['boards']


def compare_caps(a,b):
    x,y = a['quantizedCaps'],b['quantizedCaps']
    assert len(x)==len(y)==135
    for p,q in zip(x,y):
        for k in ('input','resultBits','resultRate','clipped','specializedZeroAnchor'):
            assert p[k]==q[k],(k,p,q)
    for clipped in (False,True):
        costs = []
        for rows in (x,y):
            selected=[r for r in rows if r['clipped']==clipped]
            times=[r['cycles'] for r in selected]
            costs.append([len(times),min(times),median(times),max(times),sum(times),
                          max(r['stack'] for r in selected),max(r['maxMaskedCycles'] for r in selected)])
        print('clipped',clipped,'count/min/median/max/total/stack/masked',costs,flush=True)


def resources(z,name,target,gate):
    sym=[s.split(None,3) for s in z.read(name+'/symbols.txt').decode().splitlines()]
    size,=[int(v[1],16) for v in sym if len(v)==4 and v[3].startswith('MotionNumericDomain::limitRestProfileSpeed(')]
    return [size,target['flash_bytes'],target['global_sram_bytes'],gate['conditionalFreeBytes']]


def scan_shape(ref,board,ranges):
    # Derive the new fingerprint from the pinned reference and exactly
    # two reviewed sets of relative offsets, never from candidate data.
    ctl=h3.ctl
    read=lambda n:ref.read(board+'/'+n)
    img=ctl.CRT['elf_text'](read('build/Repetier.ino.elf'))
    ins,tables,labels=ctl.FG.decode_linked(read('disassembly.txt').decode(),board,img)
    cert=ctl.SWITCH['prove_tables'](ins,tables,labels,ctl.FG.target)
    rows=ctl.shape_rows(cert,ranges,ins,labels)
    assert ctl.shape_digest(rows)==ctl.SHAPE[board]
    scan=[r for r in rows if r[0]=='dispatchScanWork(bool)']
    assert [r[1:5] for r in scan]==[['u8',10,-16,-3206],['u8',21,-16,-162]]
    scan[0][4:]=[-2652,[24,146,214,390,408,478,518,582,3438,3558]]
    scan[1][4:]=[248,[186,300,314,440,510,690,980,1136,1146,1156,1222,
                      1232,1246,1252,1274,52,1774,1846,1850,2358,2486]]
    return ctl.shape_digest(rows)


def compare(ref,path,sha,digest,scan_text):
    assert sha256(ref.read_bytes()).hexdigest()==BASE
    assert sha256(path.read_bytes()).hexdigest()==digest
    irq_pending.main(path,merge=sha,digest=digest)
    with ZipFile(ref) as old, ZipFile(path) as new:
        t0,a0,r0=inspect(old,REFERENCE)
        t,a,r=inspect(new,sha)
        for group in ('REVOKE','CLOCKS','TIMER01','PORTS'):
            os.environ['H3_'+group]='1'
        h3.ctl.SWITCH['self_test']()
        for name in h3.ctl.BOARDS:
            u,v=h3.sources(old,name),h3.sources(new,name)
            assert len(u)==200 and u.keys()==v.keys()
            expected = {} if sha==REFERENCE else {'MotionNumericDomain.h':SOURCE}
            if sha!=REFERENCE and sha not in JUNCTION:
                if sha==INITIAL:
                    expected['MotionPlanner.cpp']=EARLY_REFILL
                elif sha in REFILL_REVISIONS:
                    expected['MotionPlanner.cpp']=REFILL
                else:
                    expected['MotionPlanner.cpp']=PAIR
            if scan_text:
                assert expected.get('MotionPlanner.cpp')==PAIR
                expected.update(SCAN_TEXT)
            assert {k for k in u if u[k]!=v[k]}==set(expected)
            for key,source in expected.items():
                assert sha256(v[key].split(b'\n',1)[1]).hexdigest()==source
            print(name,'search bytes/flash/static/conditional free',
                  resources(old,name,t0[name],a0[name]),resources(new,name,t[name],a[name]),flush=True)
            compare_caps(r0[name],r[name])
            shapes={}
            if scan_text:
                shapes[name]=scan_shape(old,name,a0[name]['verifiedSwitchTableRanges'])
            with patch.dict(h3.ctl.SHAPE,shapes):
                h3.ctl.check_board(new,name,a[name],t[name])
            before=h3.scan(old,name,False)
            # Pinned candidate archive + exact reviewed source delta.
            # scan recomputes ELF, source fingerprint and write identities.
            with patch.object(h3,'ELF',{name:t[name]['elf_sha256']}), \
                 patch.object(h3,'FLOW',a[name]['sourceOwnershipFingerprint']):
                # Only the two named X44 owners move back to 1206/1207
                # on the paired-G1 image, as they did in the junction PR.
                renumbered=sha in JUNCTION or (expected.get('MotionPlanner.cpp')==PAIR and not scan_text)
                clones=None if sha==REFERENCE else ({'RF2000-X44':(1213,1206)} if renumbered else {})
                if scan_text:
                    clones={'RF1000':(1196,1197),'RF2000':(1227,1228),'RF2000v2':(1227,1228),'RF2000-X44':(1213,1207)}
                after=h3.scan(new,name,False,clones)
            if before!=after:
                print('removed',before-after,'added',after-before,flush=True)
            h3.check(before,after)
            site=next(k for k in after if k[-1])
            for i,wrong in enumerate(('unknown',site[1]+2,'other','mov','0000',False)):
                changed=after.copy()
                del changed[site]
                changed[site[:i]+(wrong,)+site[i+1:]]=1
                h3.ctl.reject(h3.check,before,changed)
            print(name,'117 direct sites, 6 controls, releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    shared = sys.argv[5:]==['--shared-text']
    if not shared and len(sys.argv)!=5:
        raise SystemExit(__doc__)
    compare(Path(sys.argv[1]),Path(sys.argv[2]),*sys.argv[3:5],shared)
