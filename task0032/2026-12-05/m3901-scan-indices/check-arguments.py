"""Compare the addressed field, width and bit pattern of both EEPROM patches."""
import argparse
import json
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('reference',type=Path);p.add_argument('candidate',type=Path)
a=p.parse_args()
ref=json.loads(a.reference.read_text());fixed=json.loads(a.candidate.read_text())
assert set(ref)==set(fixed)
out={}
for board,old in ref.items():
    before={(r['M'],r['case']):r for r in old['rows']}
    after={(r['M'],r['case']):r for r in fixed[board]['rows']}
    assert before.keys()==after.keys()
    rejected=retained=0
    for key,r in after.items():
        assert len(before[key]['persistenceArgs'])==2
        if r['persistenceArgs']:
            assert r==before[key] and not r['serial'];retained+=1
        else:
            assert r['serial']=='M3900/M3901: invalid settings\r\n';rejected+=1
    assert (retained,rejected)==(12,20)
    out[board]=dict(previousElf=old['elfSha256'],candidateElf=fixed[board]['elfSha256'],
                    unchangedValidArgumentPairs=retained,previouslyPersistedInvalidCommandsRejected=rejected)
print(json.dumps(out,indent=2))
