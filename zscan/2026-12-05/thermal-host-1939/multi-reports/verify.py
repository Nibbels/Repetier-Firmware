#!/usr/bin/env python3
"""Verify and optionally extract archived CI multi-heater JSON witnesses."""
import argparse, base64, gzip, hashlib, json
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--extract',type=Path,default=None)
    a=p.parse_args()
    root=Path(__file__).resolve().parent
    manifest=json.loads((root/'manifest.json').read_text())
    count=0
    for board in manifest['boards']:
        bundle=json.loads((root/(board['name']+'.json')).read_text())
        assert bundle['run']==manifest['run'] and bundle['executed_commit']==manifest['executed_commit']
        assert bundle['board']==board['name'] and bundle['job']==board['job']
        masks=set()
        for item in bundle['reports']:
            raw=gzip.decompress(base64.b64decode(item['gzip_base64'],validate=True))
            assert len(raw)==item['raw_bytes'] and hashlib.sha256(raw).hexdigest()==item['raw_sha256']
            j=json.loads(raw)
            assert j['board']==board['name'] and j['source_sha']==manifest['source']
            assert j['heat_mask'] not in masks and j['rx_ring_peak']==127 and j['rx_ring_at_stop']==122
            assert len(j['active_channels'])==len(j['all_channel_endpoints'])
            assert all(len(e)==2 for e in j['all_channel_endpoints'].values())
            assert item['name']==f"mask-{j['heat_mask']}.json"
            masks.add(j['heat_mask'])
            count+=1
            if a.extract:
                path=a.extract/board['name']/item['name']
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(raw)
        assert masks==set(range(1,board['count']+1))
    assert count==20
    print(f"Verified {count} original CI reports")

if __name__=='__main__':main()
