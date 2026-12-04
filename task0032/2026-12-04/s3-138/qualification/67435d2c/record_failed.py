"""Record the complete application build and the independently failing hosted workflow."""
from pathlib import Path
import hashlib
import json
from zipfile import ZipFile
root=Path(__file__).resolve().parent.parent
runs=json.loads((root/'workflows.json').read_bytes())
identity=runs['commit']
run_by_number={r['number']:r for r in runs['runs']}
assert run_by_number[1905]['conclusion']=='failure' and all(run_by_number[i]['conclusion']=='success' for i in (341,861))
assert run_by_number[1905]['jobs'][0]['failedSteps']==['Linked production motion and transport replays on the same four images']
boards={}
with ZipFile(root/'canonical.zip') as z, ZipFile(root/'native.zip') as n, ZipFile(root/'base-canonical.zip') as b:
    def doc(z,name):return json.loads(z.read(name))
    candidate=doc(z,'summary.json');native=doc(n,'summary.json');base=doc(b,'summary.json')
    a73=doc(z,'a73-linked.json')
    assert native['sha']==candidate['sha']==identity and not native['failures'] and not candidate['failures']
    assert a73['merge']==identity and not a73['archiveFailures']
    assert 'task0032/linked-advance-debt.json' not in z.namelist() and 'task0032/joint-chain-window.json' not in z.namelist()
    diff=doc(n,'build-comparison.json')
    for board,current in candidate['targets'].items():
        def size(t):
            return dict(flash=t['flash_bytes'],rawFlash=t['recovery_layout_retry']['probe_used'],
                        appFree=253952-t['flash_bytes'],recoveryPad=t['recovery_verification']['padding_bytes'],
                        staticRAM=t['global_sram_bytes'])
        new,old=size(current),size(base['targets'][board])
        elf=hashlib.sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()
        assert elf==current['elf_sha256'] and diff['boards'][board]['allDifferencesResolved']
        cm=doc(n,'cmake-reports/'+board+'.json')
        assert cm['sha']==identity and not cm['failures'] and cm['targets'][board]['image_sha256']==native['targets'][board]['image_sha256']
        assert new['appFree']>=256 and new['recoveryPad']>=256
        boards[board]=dict(current=new,previous=old,delta={k:new[k]-old[k] for k in new},
                    canonicalELF=elf,nativeELF=native['targets'][board]['elf_sha256'],canonicalImages=current['image_sha256'],
                    nativeImages=native['targets'][board]['image_sha256'],cmakeNativeImagesIdentical=True,
                    a73ConditionalFreeBytes=a73['boards'][board]['conditionalFreeBytes'])
print(json.dumps(dict(revision=identity,parent=base['sha'],hostedCanonicalConclusion='failure',
        observedFailure=dict(model='SingleShotAds.byte',byteIndex=2,byteStart=2079296,conversionReady=2080000,byteEnd=2080736),
        absentHostedReports=['linked-advance-debt.json','joint-chain-window.json'],releaseProof=False,boards=boards),indent=2))
