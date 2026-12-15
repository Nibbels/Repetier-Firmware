"""Measure the second rest-envelope call in an already verified 96-G1 replay.

Use the same bound meter, archive, evidence directory and credit capture.
The probe must reproduce every reported field. The sum excludes call setup,
comparison cost and all nested IRQ time. No firmware change is assumed.
"""
from argparse import ArgumentParser, Namespace
from pathlib import Path
import hashlib
import json
import sys
import zlib

from g1_rx_credit import make_work


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    for key in ('meter','archive','evidence','capture'):
        arg.add_argument(key, type=Path)
    a = arg.parse_args()
    base = (a.meter/'tools/task0032').resolve()
    sys.path.insert(0,str(base))
    import g1_combined as run
    from g1_stream_linked import own_cycles
    data = a.capture.read_bytes()
    doc = json.loads(zlib.decompress(data))
    assert doc['testedMerge'] == run.SHA
    assert hashlib.sha256(a.archive.read_bytes()).hexdigest() == run.DIGEST == doc['archiveSha256']
    assert doc['board'] == 'RF2000' and doc['advance'] == 'on' and doc['credit'] == 127
    mod, image, summary, irq, link, _ = run.load_inputs(a.evidence,a.archive,'RF2000')
    assert summary['sha'] == run.SHA and summary['targets']['RF2000']['elf_sha256'] == doc['elf']
    w = make_work(run,Namespace(count=96,offset=0,finish=940,feed=60,advance='on'))
    assert w.name == doc['kind'] and json.loads(json.dumps(w.case)) == doc['work']
    name, = [k for k in image.symbols if 'MotionPlanner::updateLookahead(' in k and image.sizes[k]]
    start = image.symbols[name]
    helper = image.find('MotionNumericDomain::limitRestProfileSpeed(')
    calls = sorted(pc for pc,(n,op,args,_) in image.code.items() if start <= pc < start+image.sizes[name]
                   and n==4 and op=='call' and int(args[0],0)==helper)
    assert len(calls)==2, calls
    original = w.setup
    records = []
    def setup(fg,*args):
        original(fg,*args)
        c = fg.c
        observe = fg.boundary
        active = None
        def watch(pc):
            nonlocal active
            observe(pc)
            if pc == helper and c.return_stack[-1]-4 in calls:
                assert active is None
                # ATmega2560 GCC ABI. r22..25 hold the requested speed.
                # Two-byte rate result pointer follows the 3-byte return.
                ptr = int.from_bytes(c.mem[c.sp+4:c.sp+6],'little')
                assert 0x200 <= ptr <= 0x21fe
                active = dict(entry=fg.clock.now(), ret=c.return_stack[-1], address=ptr,
                              request=bytes(c.r[22:26]).hex(), key=bytes(c.r[8:22]).hex())
            elif active is not None and pc == active['ret']:
                active.update(end=fg.clock.now(), response=bytes(c.r[22:26]).hex(),
                              rate=c.get(active['address'],2))
                records.append(active)
                active = None
        fg.boundary = watch
    w.setup = setup
    def capture(tx):
        return dict(run.trial(mod,image,irq,link,w.name,tx,credit=127,workload=w),status='completed')
    rows = run.replay_store_orders(capture)
    assert json.loads(json.dumps(rows)) == doc['rows'], 'observer changed replay'
    row, = rows
    slices = row['actualForeground']['foregroundSlices']
    assert len(records) and len(records)%2==0
    repeated = []
    for first,second in zip(records[::2], records[1::2]):
        assert [first['ret']-4,second['ret']-4] == calls
        assert first['response']==second['request'] and first['end']<second['entry']
        if first['key'] == second['key']:
            assert first['response']==second['response'] and first['rate']==second['rate']
            repeated.append(own_cycles(slices,second['entry'],second['end']))
    assert repeated and min(repeated)>0
    print(json.dumps(dict(sha=run.SHA,elf=doc['elf'],capture=hashlib.sha256(data).hexdigest(),
        calls=list(map(hex,calls)),pairs=len(records)//2,repeated=len(repeated),
        secondBodyCycles=sum(repeated),minBody=min(repeated),maxBody=max(repeated),
        perCommand=sum(repeated)/96,releaseProof=False)))


if __name__ == '__main__':
    main()
