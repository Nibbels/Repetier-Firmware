"""Exercise the checkout's pair discovery/fetch/digest shell fragment through its real entry."""
from pathlib import Path
import hashlib, subprocess, tempfile, textwrap, os, sys
workflow=Path(sys.argv[1]).read_text()
start=workflow.index('          fetch_artifact_api()')
end=workflow.index('          python3 -c',start)
script=textwrap.dedent(workflow[start:end])
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    env=dict(os.environ,RUNNER_TEMP=tmp,GITHUB_REPOSITORY='owner/name',GITHUB_SHA='a'*40,
             DIGEST=hashlib.sha256(b'complete').hexdigest(),PATH=tmp+':'+os.environ['PATH'])
    def exe(name,code):
        p=d/name
        p.write_text('#!/usr/bin/env bash\n'+code)
        p.chmod(0o755)
    exe('sleep','exit 0\n')
    exe('gh',"""set -e
if [[ "$*" == *'/zip'* ]]; then name=download; else name=list; fi
n=1
if [[ -f "$RUNNER_TEMP/$name.count" ]]; then n=$((1+$(cat "$RUNNER_TEMP/$name.count"))); fi
echo "$n" > "$RUNNER_TEMP/$name.count"
if [[ "$MODE" == "permanent-$name" || ("$MODE" == retry && "$n" -eq 1) ]]; then printf partial; exit 1; fi
if [[ "$name" == list ]]; then
  printf '[{"id":9,"digest":"sha256:%s","created_at":"x"}]' "$DIGEST"
elif [[ "$MODE" == corrupt ]]; then printf different; else printf complete; fi
""")
    for mode,rc,counts in [('success',0,(1,1)),('retry',0,(2,2)),('corrupt',1,(1,1)),
                           ('permanent-list',1,(3,0)),('permanent-download',1,(1,3))]:
        for p in d.glob('*.count'):p.unlink()
        out=subprocess.run(['bash','-e','-o','pipefail','-c',script],env={**env,'MODE':mode},capture_output=True)
        actual=tuple(int((d/(k+'.count')).read_text()) if (d/(k+'.count')).exists() else 0 for k in ('list','download'))
        assert (out.returncode,actual)==(rc,counts),(mode,out.stderr,actual)
        if rc==0:assert (d/'canonical.zip').read_bytes()==b'complete'
        print(mode,rc,actual)
