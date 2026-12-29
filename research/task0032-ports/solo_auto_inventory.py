"""One independent X/Z pass per linked image, all mutation controls retained.

Use #2995 #1431 or #2997 #1433, optionally followed by a reviewed new pair. Both new
images must differ from their own references only at the M115 day digit.
"""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import solo_auto_memory as mem
import solo_auto_writes as writes
import solo_auto_thermal as thermal
import solo_auto_motion as motion
import solo_auto_rest as rest
import solo_auto_finalxz as extra
import solo_auto_scanxz as scan
import solo_auto_eepromxz as eeprom
import solo_auto_motionxz as motion_xz
import solo_auto_profilexz as profile_xz
import solo_auto_libxz as lib_xz
import solo_auto_outputxz as output_xz
import solo_auto_tracexz as trace_xz
import solo_auto_logxz as log_xz
import solo_auto_limitsxz as limits_xz
import solo_auto_cooldown as cooldown

irq,st = mem.irq,mem.st
DURABLE = ('c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61',
           '811db3bf902b9e6ddee4b51e8bfe77f30b800e5fb6398bee209967a8ed2effde')
BASES = {DURABLE:'1b16d0320fe91624862b47eaf07987b5c74c0f00',
         tuple(p[0] for p in irq.PINS):irq.REV}
ARCHIVES = {
    ('a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a',
     '3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc'):
        'c48c392c0f0d8cd2fa074e57079126c48d5ed70c',
    ('89a9f33fd0f6ddb6fd2af646b6d9e241b2c0cdb64abf734c56a715b786f4c53c',
     'fb67070bf5470024e1b296220677f1f10f22a5baa4600b0bc959ea19644fda1d'):
        '0cc14d0c98ac39f9cb485eed60b928e80371f322',
}
IMAGES = (
    ('1a8fe4e72721cbf3cc5e54ac4f015d4e6c3c36e6ca6a27d0244fae9ab7183d09',
     '3de4a0f144044c5385150710b21f6a1a7e65c8d986fa68a847a01de28314a89c'),
    ('ab0c8b875f973f58bbffd356c7d37c1c7d4387ad4ccd1222fb4dbe8ca1c56ae6',
     '4805741a9bc46c7045b69656be4b73e8dc7c3e08040b3f5061acf5d00893fc5e'),
)


def compare(old,new):
    with ZipFile(old) as a, ZipFile(new) as b:
        elf = irq.BOARD+'/build/Repetier.ino.elf'
        symbols = irq.BOARD+'/symbols.txt'
        assert a.read(symbols)==b.read(symbols)
        first,last = a.read(elf),b.read(elf)
        i = 148+0x1191
        assert first[i-5:i+6]==b'Dec 27 2026'
        assert first[:i]+b'8'+first[i+1:]==last


def pending(code,remaining,symbols):
    """Report source labels for triage only. Never infer object ownership from them."""
    ranges = [(int(m[1],16),int(m[2],16),m[3]) for m in re.finditer(
              r'^([0-9a-f]+) ([0-9a-f]+) [tT] (.+)$',symbols,re.M)]
    groups = {}
    for p in sorted(remaining):
        label = tuple(sorted((hex(a),name) for a,n,name in ranges if a<=p<a+n))
        row = groups.setdefault(label,dict(labels=label,stores=[],loads=[]))
        row['stores' if irq.word(code,p)&512 else 'loads'].append(hex(p))
    result = sorted(groups.values(),key=lambda g:(-len(g['stores']),-len(g['loads']),g['labels']))
    assert len(remaining)==sum(len(g['stores'])+len(g['loads']) for g in result)
    assert remaining=={int(x,16) for g in result for x in g['stores']+g['loads']}
    return result


def inspect(job):
    path,revision,pins = job
    # The existing decoder reads its revision from a module global.
    # Limit that binding to this one decoder in this worker. Each archive
    # has its own exact ZIP, ELF and HEX identities and actual source SHA.
    with patch.object(irq,'REV',revision):
        code = irq.image(path,pins)
    st.prior.objects(path)
    objects = mem.axis.allocation(path)
    data = thermal.initial(path)
    graph,_ = st.local.check(code)
    remaining = mem.previous(code,graph,objects)
    groups = []
    def add(rows,controls,expected):
        assert rows.keys()<=remaining
        remaining.difference_update(rows)
        assert mem.counts(code,remaining)==expected
        groups.append((rows,controls))

    commands,seed,interrupts = mem.verify(code,graph,objects,remaining)
    n = mem.controls(code,graph,objects,remaining,commands,seed,interrupts)
    assert n==12
    add(commands,n,(189,975))
    args = code,graph,objects,remaining
    n = writes.controls(*args)
    assert n==14
    add(writes.verify(*args),n,(151,975))
    args = code,graph,objects,data,interrupts,remaining
    n = thermal.controls(*args)
    assert n==20
    add(thermal.verify(*args),n,(106,857))
    uses,_ = st.collect(code,graph)
    args = code,graph,objects,interrupts,remaining,uses
    n = motion.controls(*args)
    assert n==22
    add(motion.verify(*args),n,(88,599))
    n = rest.controls(*args)
    assert n==23
    add(rest.verify(*args),n,(63,330))
    n = extra.controls(*args)
    assert n==21
    add(extra.verify(*args),n,(30,247))
    n = scan.controls(*args)
    assert n==26
    add(scan.verify(*args),n,(20,210))
    storage = code,graph,eeprom.with_recovery(path,objects),interrupts,remaining,uses
    n = eeprom.controls(*storage)
    assert n==32
    add(eeprom.verify(*storage),n,(11,127))
    n = motion_xz.controls(*args,data)
    assert n==26
    add(motion_xz.verify(*args,data),n,(11,66))
    n = profile_xz.controls(*args)
    assert n==29
    add(profile_xz.verify(*args),n,(8,44))
    n = lib_xz.controls(*args)
    assert n==22
    add(lib_xz.verify(*args),n,(4,32))
    n = output_xz.controls(code,graph,objects,commands,remaining)
    assert n==20
    add(output_xz.verify(code,graph,objects,commands,remaining),n,(4,30))
    n = trace_xz.controls(*args)
    assert n==20
    add(trace_xz.verify(*args),n,(4,20))
    n = log_xz.controls(*args)
    assert n==22
    add(log_xz.verify(*args),n,(1,13))
    n = limits_xz.controls(*args,data)
    assert n==25
    add(limits_xz.verify(*args,data),n,(0,0))
    result = mem.counts(code,remaining)
    with ZipFile(path) as z:
        todo = pending(code,remaining,z.read(irq.BOARD+'/symbols.txt').decode())
    stats = [(mem.counts(code,g),n) for g,n in groups]
    assert sum(a for (a,b),n in stats)+result[0]==193
    assert sum(b for (a,b),n in stats)+result[1]==1448
    return groups,remaining,stats,result,cooldown.verify(code,graph,interrupts),todo


def run(paths,jobs=4,*,report=False):
    if not __debug__ or len(paths) not in (2,4):
        raise SystemExit(__doc__)
    base = tuple(sha256(p.read_bytes()).hexdigest() for p in paths[:2])
    if base not in BASES:
        raise ValueError('unreviewed or swapped reference pair')
    batch = [(p,BASES[base],(h,*pins[1:]))
             for p,h,pins in zip(paths[:2],base,irq.PINS,strict=True)]
    if len(paths)==4:
        pair = tuple(sha256(p.read_bytes()).hexdigest() for p in paths[2:])
        if pair not in ARCHIVES:
            raise ValueError('unreviewed or swapped archive pair')
        for index,(old,new) in enumerate(zip(paths[:2],paths[2:],strict=True)):
            compare(old,new)
            batch.append((new,ARCHIVES[pair],(pair[index],*IMAGES[index])))
    with ProcessPoolExecutor(max_workers=min(jobs,len(batch))) as pool:
        results = list(pool.map(inspect,batch))
    assert all(r==results[0] for r in results)
    for (p,rev,pins),(_,left,stats,remaining,wait,todo) in zip(batch,results,strict=True):
        print('X44_XZ',p.name,rev,pins,stats,remaining,flush=True)
    assignments = sorted((pc,sorted(slots)) for rows,_ in results[0][0]
                         for pc,slots in rows.items())
    assert len({pc for pc,slots in assignments if slots})==len(assignments)==1641-sum(remaining)
    encoded = json.dumps(assignments,separators=(',',':')).encode()
    print('X44_XZ_TARGETS',len(assignments),sha256(encoded).hexdigest(),flush=True)
    if report:
        print('X44_PENDING',json.dumps(todo,separators=(',',':'),sort_keys=True))
    assert wait==(((0,36,40),2470),11)
    print('X44_E_WAIT',len(results),wait,'releaseProof=False')
    print('X44_XZ_MATCH',len(results),'controlsPerImage',sum(n for _,n in stats),
          'remaining',remaining,'releaseProof=False')
    return remaining


if __name__=='__main__':
    report = sys.argv[1:2]==['--pending']
    run([Path(x).resolve() for x in sys.argv[1+int(report):]],report=report)
