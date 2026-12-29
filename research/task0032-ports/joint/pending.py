"""Reproduce the exact X44 residual masks for subsequent independent checks."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import recheck, run, timer_retire, verify

cache = run.cache
LABELS = verify.finish.LABELS
DIGEST = '859c253a7840ab101ffbdb837daacf12ddbaa579dcb72b7e9ad83efb748757c3'


def select(case,split,caps,prior,now):
    rows = [r for r in prior['timerBounds']['byPair'] if r[:2] not in now['closed']]
    keys = [(int(pc,16),int(p,16)) for pc,p,*_ in rows]
    assert len(set(keys))==len(keys)==now['open'][0]
    before = {key:case[3][key] for key in keys}
    case = run.base.audit.replace(case,before)
    masks,report = run.front.summarize(case,split,verify=True,
                                       evaluate=timer_retire.Proof(caps).rectangles)
    run.fewer(masks,before)
    assert run.base.uart.counts(masks)==now['open']
    assert cache.encode(report['byPair'])==cache.encode(rows)
    return cache.pack(run.base.audit.replace(case,masks))


def group(args):
    record,split,caps,prior,now = args
    assert prior['model']==now['model']==list(record[0][:3])==list(record[1][:3])
    return [select(case,split,caps,prior[label],now[label])
            for label,case in zip(LABELS,record,strict=True)]


def project(cases,split,caps,base,end,jobs):
    def index(data):
        rows = {tuple(row['model']):row for row in data['models']}
        assert len(rows)==len(data['models']) and rows.keys()==cases.keys()==cache.CASES
        return rows
    prior,now = index(base),index(end)
    args = [(cases[k],split,caps,prior[k],now[k]) for k in sorted(cases)]
    if jobs==1:
        records = list(map(group,args))
    else:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            records = list(pool.map(group,args))
    return cache.encode([records,{p:sorted(rows) for p,rows in split.items()},caps])


def restore(raw):
    if sha256(raw).hexdigest()!=DIGEST:
        raise ValueError('Different X44 residual masks or timelines')
    def thaw(x):
        if isinstance(x,list):
            return tuple(map(thaw,x))
        if isinstance(x,dict):
            return {int(k):thaw(v) for k,v in x.items()}
        return x
    def unpack(case):
        pairs = {(pc,p):int(bits,16) for pc,p,bits in case[3]}
        return (*case[:3],pairs,*case[4:])
    records,split,caps = thaw(json.loads(raw))
    result = {}
    for key,pair in zip(sorted(cache.CASES),records,strict=True):
        assert len(pair)==2 and all(case[:3]==key for case in pair)
        result[key] = tuple(map(unpack,pair))
    return result,split,caps


def read(path):
    if path.stat().st_size>cache.LIMIT:
        raise ValueError('Oversized residual checkpoint')
    stream = zlib.decompressobj()
    raw = stream.decompress(path.read_bytes(),cache.LIMIT)
    if not stream.eof or stream.unused_data or stream.unconsumed_tail:
        raise ValueError('Invalid residual checkpoint')
    return restore(raw)


def prepare(root,observer,arduino,native,directory,reference,*,jobs=4,refresh=False):
    """Reuse the reviewed projection only after checking both parent results."""
    if not __debug__ or not 1<=jobs<=12:
        raise ValueError('Run with assertions enabled and 1 to 12 workers')
    inputs = root,observer,arduino,native,directory
    end = json.loads(verify.verify(*inputs,reference,jobs=jobs))
    path = directory/(DIGEST+'.pending')
    if not refresh and path.exists():
        return read(path)
    base = recheck.verify((directory/(recheck.RESULT+'.joint.json')).read_bytes(),run.sources())
    binding = cache.inputs(root,observer,arduino)
    records,split,clock,fp = run.read_cases(*inputs,binding,run.txready.models(reference))
    cases = {k:(fp.restrict(reg),fp.restrict(run.base.z_clocks(raw)))
             for k,(reg,raw,*_) in records.items()}
    raw = project(cases,split,clock.caps,base,end,jobs)
    result = restore(raw)
    if end!=json.loads(verify.verify(*inputs,reference,jobs=jobs)):
        raise ValueError('Changed parent results')
    cache.atomic(path,zlib.compress(raw))
    return result
