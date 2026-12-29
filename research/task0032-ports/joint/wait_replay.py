"""One load per X44 image for all prepared Z, E, heater and RX checks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_grant_pair as pair, wait_overlap, wait_erx, wait_eprev

CHECKS = dict(grant=pair.g.evaluate,erx=wait_erx.evaluate,overlap=wait_overlap.evaluate,
              previous=wait_eprev.evaluate)
PINS = dict(grant='0c18403d6a32db8e4c436e5f629bc608930e2b02809133d9f1943a30dbeb66f7',
            erx='70126dd0369f4fb76da9ad4766fda5005d6600ddd9aad18559baca6f46c53a38',
            overlap='f1213d713919855bf4022a51b04b90fdbf6e6197c47d11446853e2727d96f65e')


def digest(row):
    return sha256((json.dumps(row,sort_keys=True)+'\n').encode()).hexdigest()


def evaluate(root,inputs):
    # Inspect each fetch against the reference before admitting it to the set.
    used = inputs[1].code.used
    assert not used
    rows = {}
    union = set()
    for name,run in CHECKS.items():
        result = run(root,inputs)
        assert used
        rows[name] = result,sorted(used)
        union.update(used)
        used.clear()
    used.update(union)
    return rows


def summary(rows):
    assert len(rows)==len(pair.ORDER) and all(v==rows[0] for v in rows)
    first,pcs = rows[0]
    assert set(first)==set(CHECKS)
    assert sorted(set().union(*(p for data,p in first.values())))==pcs
    grant = pair.compare([data['grant'] for data,_ in rows])
    erx = wait_erx.merge([data['erx'] for data,_ in rows])
    wire,fetch = first['overlap']
    common = dict(builds=list(pair.ORDER),runHistory=False,physicalAcceptance=False,releaseProof=False)
    overlap = dict(**common,distinctFetchedAddresses=len(fetch),perImage=wire,prepared=True,
                   conditional=True,firstGapOnly=True)
    prior,sites = first['previous']
    assert {0xd8cc,0xda80,0xd996,0xd99a,0xda16}.issubset(sites)
    assert [v['ocr'] for v in prior['rows']]==list(wait_erx.COMPARE)
    assert [v['nextFlag'] for v in prior['rows']]==[832,1856]
    assert prior['conditional'] and not any(prior[k] for k in ('runHistory','physicalAcceptance','releaseProof'))
    hashes = dict(grant=digest(grant),erx=digest(erx),overlap=digest(overlap))
    assert hashes==PINS
    outcomes = {key:len(sample['positions']['dropped']) for key,sample in wire.items()}
    for tx in (74,84):
        for slot in (1,2):
            bounds = [outcomes[f'{tx}-before-RX{slot}-{kind}'] for kind in ('read','event')]
            assert bounds==([tx-44,tx-43] if slot==1 else [0,0])
    return dict(**common,conditional=True,firstGapOnly=True,prepared=True,
                distinctFetchedAddresses=len(pcs),digests=hashes,previous=prior['rows'],
                droppedByOrder=outcomes,modelLossReproduced=True)


def check(root,*paths,jobs=4):
    return summary(pair.collect(root,*paths,jobs=jobs,evaluate=evaluate))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    args = parser.parse_args()
    print(json.dumps(check(args.source,*args.images,jobs=args.jobs),sort_keys=True))
