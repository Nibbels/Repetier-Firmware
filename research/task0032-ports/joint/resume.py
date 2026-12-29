"""Reconstruct the exact X44 #2995 continuation masks for the next checks."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import replay

e = replay.extend
cache,run = e.cache,e.run
DIGEST = 'ee39f6e2abce7f9ff740dfbf674252526b6f141ec4a77fd650eaefc15d74bed7'


def select(case,split,caps,now):
    rows = now['timerBounds']['byPair']
    keys = [(int(pc,16),int(p,16)) for pc,p,*_ in rows]
    assert len(set(keys))==len(keys)==now['open'][0]
    selected = run.base.audit.replace(case,{key:case[3][key] for key in keys})
    clock = e.zpath_split.Proof(caps)
    masks,bounds = run.front.summarize(selected,split,verify=True,
                                        evaluate=partial(e.rx_tail.rectangles,clock))
    run.fewer(masks,selected[3])
    assert run.base.uart.counts(masks)==now['open']
    assert cache.encode(bounds['byPair'])==cache.encode(rows)
    return run.base.audit.replace(selected,masks)


def group(args):
    record,split,caps,model = args
    assert model['model']==list(record[0][:3])==list(record[1][:3])
    return [select(case,split,caps,model[label])
            for label,case in zip(e.pending.LABELS,record,strict=True)]


def project(data,report,jobs):
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError("Enabled assertions and 1 to 12 workers required")
    cases,split,caps = data
    models = report['models']
    assert [tuple(row['model']) for row in models]==sorted(cases)==sorted(cache.CASES)
    args = [(cases[tuple(row['model'])],split,caps,row) for row in models]
    if jobs==1:
        records = list(map(group,args))
    else:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            records = list(pool.map(group,args))
    packed = [[cache.pack(case) for case in record] for record in records]
    raw = cache.encode([packed,{p:sorted(rows) for p,rows in split.items()},caps])
    if sha256(raw).hexdigest()!=DIGEST:
        raise ValueError('Different masks or timelines after the X44 continuation')
    return dict(zip(sorted(cases),records,strict=True)),split,caps


def prepare(*inputs,jobs=4,refresh=False):
    parent = json.loads(replay.replay(*inputs,jobs=jobs,refresh=refresh))
    data = e.pending.read(inputs[4]/(e.pending.DIGEST+'.pending'))
    return project(data,parent,jobs),parent
