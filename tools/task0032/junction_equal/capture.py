"""One private host-credit run. Derived from g1_rx_junction_cost.py. No firmware changes.
Usage: python3 -B capture.py tools/task0032 meter archive evidence capture.z >replay.log (last line is calls.json)
Pin the original RF2000 #289 image, 186 producer sources and full observation including IRQ layout.
"""
from pathlib import Path
import hashlib,sys,json,zlib
from argparse import Namespace
assert __debug__
source,meter,archive,evidence,capture=map(lambda x:Path(x).resolve(),sys.argv[1:])
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
original='6956eaaf967e0b641a00ed8e02c149a0427c339041214a3912cb19c3c07ab35c'
elf='ceed04314283535668ee5d04997ff87527c7703653423b31f1612ced61cca371'
assert digest(capture)==original
raw=capture.read_bytes()
doc=json.loads(zlib.decompress(raw))
base=(meter/'tools/task0032').resolve()
def inputs():return {p.name:digest(p) for p in (source/'g1_rx_credit.py',*sorted(base.glob('*.py')))}
assert inputs()==doc['sources'] and len(doc['sources'])==186
sys.path.insert(0,str(source))
from g1_rx_credit import make_work
sys.path.insert(0,str(base))
import g1_combined as run
from g1_stream_linked import own_cycles
assert Path(run.__file__).resolve().parent==base
assert doc['testedMerge']==run.SHA=='248fdb4d20639d72e07b82ef6e265c29e270464a'
assert digest(archive)==doc['archiveSha256']==run.DIGEST
assert doc['advance']=='on' and doc['credit']==127 and doc['board']=='RF2000' and not doc['releaseProof']
mod,image,summary,irq,link,_=run.load_inputs(evidence,archive,'RF2000')
assert summary['sha']==run.SHA and summary['targets']['RF2000']['elf_sha256']==doc['elf']==elf
w=make_work(run,Namespace(count=96,offset=0,finish=940,feed=60,advance='on'))
assert w.name==doc['kind'] and json.loads(json.dumps(w.case))==doc['work']
name,=[k for k in image.symbols if 'MotionPlanner::updateLookahead(' in k and image.sizes[k]]
start=image.symbols[name]
helper=image.find('MotionNumericDomain::limitRestProfileSpeed(')
q=image.find('MotionNumericDomain::quantizedProfileRate(')
calls=sorted(pc for pc,(n,op,args,_) in image.code.items() if start<=pc<start+image.sizes[name]
             and n==4 and op=='call' and int(args[0],0)==helper)
assert helper==0x6bba and calls==[0x93ce,0x941e] and q==0x6b1c
# Pinned disassembly. Start of new calculation after floorEnergyRoot, and epilogue for rate-only path.
marks={0x6bfc:'q1Call',0x6c00:'q1Return',0x6c90:'floorCall',0x6c94:'floorReturn',
       0x6ce0:'guessReady',0x6dba:'lastProjection',0x6dd4:'rateStored'}
for pc,target in ((0x6bfc,q),(0x6c90,0x18ab8),(0x6cdc,0xc9a8),(0x6dc8,q)):
    size,op,args,_=image.code[pc]
    assert (size,op,int(args[0],0))==(4,'call',target)
orig=w.setup
records=[]
def setup(fg,*args):
    orig(fg,*args)
    c=fg.c
    boundary=fg.boundary
    pending=None
    def watch(pc):
        nonlocal pending
        boundary(pc)
        if pc==helper and c.return_stack[-1]-4 in calls:
            assert pending is None
            # R22..25 input, R18..21 inverse, R16..17 vMax, R12..15 a, R8..11 n.
            ptr=int.from_bytes(c.mem[c.sp+4:c.sp+6],'little')
            assert 0x200<=ptr<=0x21fe
            pending=dict(entry=fg.clock.now(),ret=c.return_stack[-1],address=ptr,
                         request=bytes(c.r[22:26]).hex(),key=bytes(c.r[8:22]).hex(),marks={})
        elif pending is not None:
            if pc==pending['ret']:
                pending.update(end=fg.clock.now(),response=bytes(c.r[22:26]).hex(),rate=c.get(pending['address'],2))
                records.append(pending);pending=None
            elif pc in marks:
                assert marks[pc] not in pending['marks']
                pending['marks'][marks[pc]]=fg.clock.now()
                if pc==0x6c00:pending['requestedRate']=int.from_bytes(c.r[24:26],'little')
                if pc==0x6c94:pending['floor']=int.from_bytes(c.r[24:26],'little')
                if pc==0x6ce0:pending['guess']=bytes(c.r[22:26]).hex()
    fg.boundary=watch
w.setup=setup
def once(tx):
    return dict(run.trial(mod,image,irq,link,w.name,tx,credit=127,workload=w),status='completed')
rows=run.replay_store_orders(once)
assert inputs()==doc['sources']
assert json.loads(json.dumps(rows))==doc['rows']
fresh=dict(work=w.case,kind=w.name,board='RF2000',advance='on',credit=127,sources=inputs(),testedMerge=run.SHA,
           archiveSha256=run.DIGEST,releaseProof=False,elf=elf,rows=rows)
assert zlib.compress(json.dumps(fresh,separators=(',',':')).encode(),2)==raw
row,=rows
slices=row['actualForeground']['foregroundSlices']
assert len(records)==190
for rec in records:
    rec['own']=own_cycles(slices,rec['entry'],rec['end'])
    rec['at']={key:own_cycles(slices,rec['entry'],t) for key,t in rec['marks'].items()}
print(json.dumps(dict(sha=run.SHA,elf=elf,archive=run.DIGEST,capture=original,byteIdentical=True,sites=calls,records=records,releaseProof=False),separators=(',',':')))
