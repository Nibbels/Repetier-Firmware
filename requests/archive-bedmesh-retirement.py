"""One-shot retention of original research archives; no firmware edits."""
import hashlib,json,os,subprocess,time,zipfile
from pathlib import Path
repo=os.environ["GITHUB_REPOSITORY"]
assert repo=="Nibbels/Repetier-Firmware"
root=Path("bedmesh/2026-12-02")
root.mkdir(parents=True,exist_ok=False)
rows=json.loads(Path("requests/bedmesh-retirement.json").read_text())
def gh(*args):
    for i in range(5):
        try: return subprocess.check_output(["gh","api",*args])
        except subprocess.CalledProcessError:
            if i==4: raise
            time.sleep(2**i)
def sha(b): return hashlib.sha256(b).hexdigest()
manifest=[]
for run,aid,digest in rows:
    info=json.loads(gh(f"repos/{repo}/actions/runs/{run}"))
    assert info["status"]=="completed" and info["conclusion"]=="success"
    a,=[v for v in json.loads(gh(f"repos/{repo}/actions/runs/{run}/artifacts"))["artifacts"] if v["id"]==aid]
    assert not a["expired"] and a["digest"]=="sha256:"+digest
    data=gh(f"repos/{repo}/actions/artifacts/{aid}/zip")
    assert sha(data)==digest
    path=root/f"{aid}.zip"
    path.write_bytes(data)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        hashes={i.filename:sha(z.read(i)) for i in z.infolist() if not i.is_dir()}
    manifest.append(dict(run=run,artifact=aid,name=a["name"],head=info["head_sha"],sha256=digest,path=str(path),memberSha256=hashes))
    print(aid,len(data),digest,flush=True)
(root/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
register=Path("BRANCH_RETIREMENT.md")
s=register.read_text().replace("SOURCE ARCHIVED; artifact retention pending.","DELETE-READY (exact recorded heads only); source histories and original artifacts archived and verified.").replace("Retire after archive verification","DELETE-READY").replace("The final archive job will publish verified original ZIPs and a retirement status.","[Verified original ZIPs and member hashes](bedmesh/2026-12-02/manifest.json).")
register.write_text(s)
