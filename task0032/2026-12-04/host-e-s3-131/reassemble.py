#!/usr/bin/env python3
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
manifest=json.loads((root/'package-parts.json').read_text())
chunks=[]
for part in manifest['parts']:
    data=(root/part['name']).read_bytes()
    assert len(data)==part['bytes'] and hashlib.sha256(data).hexdigest()==part['sha256']
    chunks.append(data)
data=b''.join(chunks)
assert len(data)==manifest['bytes'] and hashlib.sha256(data).hexdigest()==manifest['sha256']
out=root/manifest['fileName']
assert not out.exists() or out.read_bytes()==data, 'Refuse replacing different existing ZIP'
out.write_bytes(data)
print(out)
