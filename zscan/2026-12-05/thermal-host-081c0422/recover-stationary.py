#!/usr/bin/env python3
"""Recover the actual prior archived analysis scripts, without modifying pins or executing them."""
import argparse, base64, hashlib, io, json, tarfile
from pathlib import Path
PACKAGES={
'stationary':('stationary-service-d9424b51','proof-delta.tar.xz.b64.*',True,'b819eee29e05036382c4fcaa14a4c6a9a394e368e15d85de79a5f1a76ef03971'),
'adc':('adc-cadence-62893332','proof.tar.xz.b64.*',True,'f003f8b4ae7a6381246dcc09255368a8fc608a14e1edb57693a1f7355df16147'),
'transition':('transition-fd6e7a5d','proof.tar.xz.part*',False,'ed52abcb85277536e91a32a97f810c809d655bc452e2fedfffa5fcf2aa2d02b2')}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive_root',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    manifest={}
    for key,(folder,pattern,encoded,digest) in PACKAGES.items():
        parts=sorted((a.archive_root/folder).glob(pattern)); assert parts
        raw=b''.join(x.read_bytes() for x in parts)
        if encoded:raw=base64.b64decode(b''.join(raw.split()),validate=True)
        assert hashlib.sha256(raw).hexdigest()==digest,(key,len(raw))
        items={}
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:xz') as t:
            for m in t:
                if not m.isfile() or not m.name.endswith('.py'):continue
                name=Path(m.name).name
                assert name not in items
                data=t.extractfile(m).read()
                compile(data,name,'exec') # syntax only, never execute here
                out=a.output/key/name;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(data)
                items[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        assert items
        manifest[key]={'package_sha256':digest,'scripts':items}
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2))
if __name__=='__main__':main()
