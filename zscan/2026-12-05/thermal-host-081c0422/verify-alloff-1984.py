#!/usr/bin/env python3
"""Verify #1984 raw replay bundles on actual #1984 linked symbol ranges.
Do not transfer the #1953 analytical stationary recovery bound.
"""
import base64,gzip,hashlib,json,lzma,re,runpy,sys,zipfile
from pathlib import Path
archive,root,out=map(Path,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
pin='157251bf1d01988f58a43f5f9a2b301d6e75ff38'
tree='aee9f376760b8545cdc574a6c92d1a64b9d8b249'
zip_sha='b2a2489869517af60c65be32043243ac30543a4fd245dff6d1ee9aa2135d7914'
run=47577456203
executed='8b81856467b3135b24965282b538490858952fb3'
assert sha(archive.read_bytes())==zip_sha
m=runpy.run_path(str(root/'alloff-certificate.py'))
check=m['check_report']
check.__globals__.update(PIN=pin,TREE=tree,ZIP=zip_sha)
old_raw=lzma.decompress((root/'alloff-certificate.json.xz').read_bytes())
assert sha(old_raw)=='fba25054385d1c7a75416d911d49f82a3827d8d1a57edffae1ebb6132c04439d'
old=json.loads(old_raw)
r=root/'alloff-1984-reports'
manifest=json.loads((r/'manifest.json').read_text())
assert (manifest['run'],manifest['executed_commit'],manifest['source'])==(run,executed,pin)
rows={}
with zipfile.ZipFile(archive) as z:
    summary=json.loads(z.read('summary.json'))
    assert summary['sha']==pin and not summary['failures']
    for b in manifest['boards']:
        board=b['board'];raw=(r/(board+'.json')).read_bytes()
        assert m['blob'](raw)==b['blob']
        bundle=json.loads(raw)
        assert (bundle['board'],bundle['job'],bundle['run'],bundle['executed_commit'])==(board,b['job'],run,executed)
        assert len(bundle['reports'])==b['count']
        lines=z.read(board+'/symbols.txt').decode().splitlines()
        def sym_range(prefix):
            xs=[x for line in lines if (x:=re.fullmatch(r'([0-9a-f]+) ([0-9a-f]+) [tT] (.*)',line)) and x[3].startswith(prefix)]
            assert len(xs)==1,(board,prefix)
            x=xs[0];start=int(x[1],16)
            return start,start+int(x[2],16)
        ranges=[sym_range(k) for k in ('HAL::HeaterSample::read(','HAL::setHeaterDuty(','HAL::HeaterSample::release()')]
        cases=[]
        for member in bundle['reports']:
            raw=gzip.decompress(base64.b64decode(member['gzip_base64'],validate=True))
            assert len(raw)==member['raw_bytes'] and sha(raw)==member['raw_sha256']
            case=check(json.loads(raw),board,*ranges)
            case['name']=member['name'];case['reportSha256']=member['raw_sha256']
            cases.append(case)
        old_cases={x['name']:x for x in old['boards'][board]['cases']}
        assert set(old_cases)=={x['name'] for x in cases}
        def semantic(x):return {k:v for k,v in x.items() if k!='reportSha256'}
        differences=[x['name'] for x in cases if semantic(x)!=semantic(old_cases[x['name']])]
        rows[board]=dict(cases=cases,grantsPaired=sum(len(x['endpoints']) for x in cases),
            maxObservedAgeTicks=max(x['maxReservedAge'] for x in cases),
            maxMeasuredWrapToFirstCompleteGrants=max(x['lastInitialGrant']-x['wrap'] for x in cases),
            semanticDifferencesFrom1953=differences)
        print(board,len(cases),rows[board]['grantsPaired'],rows[board]['maxMeasuredWrapToFirstCompleteGrants'],differences,flush=True)
assert sum(len(x['cases']) for x in rows.values())==28
assert sum(x['grantsPaired'] for x in rows.values())==90
out.write_text(json.dumps(dict(source=pin,archive=zip_sha,run=run,boards=rows,analyticalRecoveryTransferred=False,releaseProof=False),indent=2)+'\n')
