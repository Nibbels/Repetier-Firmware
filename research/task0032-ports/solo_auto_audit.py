"""Small deltas after linked reset, UART and Timer1 analyses for #2995."""
from hashlib import sha256
import json
from pathlib import Path

import solo_auto_cache as cache
import solo_auto_cost as cost
import solo_auto_reentry as reentry
import solo_auto_uart as uart

EXPECTED = 'f3f6d02bfea0a3b6d4a9f52a048e292ac99d9f19ee3ffabdc656fd3e7420354f'


def key(binding):
    modules = (cost,uart,reentry)
    scripts = {m.__name__:sha256(Path(m.__file__).read_bytes()).hexdigest() for m in modules}
    return cache.builds.fingerprint(dict(parent=binding,scripts=scripts,expected=EXPECTED))


def replace(case,pairs):
    return (*case[:3],pairs,*case[4:])


def delta(original,remaining):
    assert all(v and not v & ~original[k] for k,v in remaining.items())
    return [[pc,p,hex(bits ^ remaining.get((pc,p),0))]
            for (pc,p),bits in sorted(original.items()) if bits != remaining.get((pc,p),0)]


def apply(original,changes):
    result = dict(original)
    for pc,p,mask in changes:
        bits = int(mask,16)
        assert bits and not bits & ~result[pc,p]
        result[pc,p] ^= bits
        if not result[pc,p]:
            del result[pc,p]
    assert delta(original,result)==changes
    return result


def generate(cases,root,archive):
    link = reentry.Audit()
    check = uart.prepare(archive,root,observe=link)
    records = []
    for model,case in sorted(cases.items()):
        rest,stats = check.refine(*case)
        current = replace(case,rest)
        regular = link.refine(current)
        z15 = link.refine(current,z15=True)
        assert all(not bits & ~regular[k] for k,bits in z15.items())
        records.append(dict(model=list(model),uart=stats,regular=delta(case[3],regular),
                           z15=delta(regular,z15)))
        print('RX_AUDIT', *model, uart.counts(regular), uart.counts(z15),flush=True)
    return cache.encode(records)


def restore(data,cases):
    if sha256(data).hexdigest()!=EXPECTED:
        raise ValueError('unreviewed UART/Timer1 delta')
    result = {}
    for item in json.loads(data):
        model = tuple(item['model'])
        case = cases[model]
        regular = apply(case[3],item['regular'])
        z15 = apply(regular,item['z15'])
        assert item['uart']['before']==uart.counts(case[3]) and model not in result
        result[model] = (replace(case,regular), replace(case,z15), item['uart'])
    assert result.keys()==cases.keys()
    return result


def prepare(cases,binding,root,archive,directory,*,refresh=False):
    if not __debug__:
        raise RuntimeError('enabled assertions required')
    assert binding['checkpoint']==cache.EXPECTED
    stamp = key(binding)
    path = directory / (stamp+'.audit')
    if not refresh and path.exists():
        if path.stat().st_size>cache.LIMIT:
            raise ValueError('oversized audit')
        return restore(path.read_bytes(),cases),True
    data = generate(cases,root,archive)
    assert stamp == key(binding)
    print('RX_AUDIT_CHECKPOINT',len(data),sha256(data).hexdigest(),flush=True)
    result = restore(data,cases)
    cache.atomic(path,data)
    return result,False
