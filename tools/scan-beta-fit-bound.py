#!/usr/bin/env python3
"""Conditional own-cycle bound for the retained d3af35b5 RF2000v2 diagnostic.

This intentionally pins one failed-budget diagnostic image, its exact bytes,
source-header identity and inherited softfloat loop contracts. It is not a
four-image, elapsed-service, arbitrary-input library or release proof. Unknown
loops/opcodes fail closed. Final images require an independent refreshed review.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import sys
import tempfile
import zipfile
from collections import Counter
from functools import lru_cache
from pathlib import Path

sys.dont_write_bytecode = True
sys.setrecursionlimit(20000)
ROOT = Path(__file__).resolve().parents[1]
SOURCE_SHA = 'd3af35b5a0c2ac555b307623922154e764ad18b2'
HEADER_SHA256 = '797aae09bb7dbd13b68dd250444934976cfc268743a04b8f296064a5d6dcb2f5'
SOURCE_MANIFEST_SHA256 = '1e1718c1432d76c12a442b6b79bffa951acda3de7f304987ebd41a2caa3fe8a6'
CONTRACT_SHA256 = '2e2c1ddc20905006e562968186052da38ef767a20290262f252dd365936940d9'
EXPECTED = {'build/Repetier.ino.elf': '099d5947553e5d7fdae5801e7069e07cbfb7fded9334158421804a29effcdb1e', 'build/Repetier.ino.hex': '546ba53d6d923ea60b06311e4af64c034a543fabdfd5cbe6a04876bba43687c3', 'symbols.txt': '3d05b5f8df2f7e2bfa357592f7fd09071242200962ddc6b99ed731af142f7b96', 'disassembly.txt': '2ca439ff81df3728ba8b54fbd90a181366278b0ee0ede3ba02045aa0a20bd447'}

def digest(path):
 return hashlib.sha256(path.read_bytes()).hexdigest()

def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--evidence',type=Path,required=True,help='the RF2000v2 directory containing build/ELF, HEX, symbols and disassembly')
parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args()
args.out.write_text(json.dumps({'complete':False,'release_proof':False})+'\n')
for name,expected in EXPECTED.items():
 assert digest(args.evidence/name)==expected,('unreviewed input bytes',name)
source_manifest=args.evidence/'source-hashes.json'
assert digest(source_manifest)==SOURCE_MANIFEST_SHA256, 'unreviewed production source manifest'
source_hashes=json.loads(source_manifest.read_text())
assert source_hashes['Repetier/PressureMeasurement.h']==HEADER_SHA256
interpreter=ROOT/'tools/avr-motion-diagnostics/linked_motion.py'
raw=interpreter.read_bytes()
assert hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()=='8728ea63b8cfac7ceceff04021787e742ac9b6dc'
module=load('scan_bound_avr',interpreter)
with tempfile.TemporaryDirectory(prefix='scan-fit-bound-') as td:
 archive=Path(td)/'image.zip'
 with zipfile.ZipFile(archive,'w') as archive_file:
  for name in ('symbols.txt','disassembly.txt','build/Repetier.ino.hex'):
   archive_file.write(args.evidence/name,'RF2000v2/'+name)
 img=module.Image(archive,'RF2000v2')
used_cuts={}
# Reuse the versioned conditional library contracts as data. Importing the
# planner driver would unnecessarily require its graph-package dependency.
contract_file = ROOT/'tools/task0032/planner-linked-window.py'
assert digest(contract_file) == CONTRACT_SHA256, 'reviewed library-contract source changed'
contract_ast = ast.parse(contract_file.read_text())
LIB = next(ast.literal_eval(node.value) for node in contract_ast.body
           if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'LIB' for t in node.targets))

def target(pc):
 n,op,a,_=img.code[pc]
 return pc+n+int(a[0][1:]) if op in ('rjmp','rcall') or op.startswith('br') else int(a[0],0)
def succ(pc):
 n,op,a,_=img.code[pc];q=pc+n
 if op=='ret':return []
 assert op not in ('ijmp','eijmp','icall','eicall','reti'),(hex(pc),op)
 if op in ('jmp','rjmp'):return [target(pc)]
 if op.startswith('br'):return [q,target(pc)]
 if op in ('cpse','sbrc','sbrs','sbic','sbis'):return [q,q+img.code[q][0]]
 return [q]
def cost(op):
 if op in ('call','ret'):return 5
 if op=='rcall':return 4
 if op in ('cpse','sbrc','sbrs','sbic','sbis','jmp','lpm','elpm'):return 3
 if op.startswith('br') or op in ('rjmp','ld','ldd','lds','st','std','sts','push','pop','sbi','cbi','adiw','sbiw','mul','muls','mulsu','fmul','fmuls','fmulsu'):return 2
 assert op in set('adc add and andi asr bld bst clr com cp cpc cpi dec eor in inc ldi lsl lsr mov movw neg nop or ori out rol ror sbc sbci ser sub subi swap tst cli sei clc sec clt set bset bclr'.split()),('unreviewed opcode',op)
 return 1

def components(g):
 index={};low={};stack=[];active=set();result=[]
 def visit(v):
  index[v]=low[v]=len(index);stack.append(v);active.add(v)
  for w in g[v]:
   if w not in index:visit(w);low[v]=min(low[v],low[w])
   elif w in active:low[v]=min(low[v],index[w])
  if low[v]==index[v]:
   part=set()
   while True:
    w=stack.pop();active.remove(w);part.add(w)
    if w==v:break
   result.append(part)
 for v in g:
  if v not in index:visit(v)
 return result

def bounded(g,weight,cuts):
 comps=components(g);belongs={v:i for i,c in enumerate(comps) for v in c};cg={i:set() for i in range(len(comps))};weights={}
 for i,c in enumerate(comps):
  for v in c:
   for w in g[v]:
    if w not in c:cg[i].add(belongs[w])
  if len(c)==1 and next(iter(c)) not in g[next(iter(c))]:weights[i]=weight(next(iter(c)));continue
  sub={v:[w for w in g[v] if w in c] for v in c}
  selected=[(v,w,cuts[v,w]) for v in c for w in sub[v] if (v,w) in cuts]
  assert selected,('unresolved loop',hex(min(c)),hex(max(c)))
  assert len(selected)==1,('multiple feedback witnesses need explicit shared-counter review',selected)
  for v,w,n in selected:
   used_cuts[v,w]=n
   sub[v].remove(w)
  weights[i]=(selected[0][2]+1)*bounded(sub,weight,cuts)
 @lru_cache(None)
 def visit(v):return weights[v]+max((visit(w) for w in cg[v]),default=0)
 return max(map(visit,cg),default=0)

cuts={};source_cuts={}
for name,rows in LIB.items():
 if name not in img.symbols:continue
 start=img.symbols[name]
 for a,b,n in rows:
  assert start+a in img.code and start+b in succ(start+a),(name,hex(a),hex(b))
  cuts[start+a,start+b]=n
root=img.symbols['__divsf3x']
assert root+0x9a in succ(root+0xb6)
cuts[root+0xb6,root+0x9a]=8
for name,start in img.symbols.items():
 if not any(k in name for k in ('ProbeTrace::advanceFit(', 'ProbeTrace::regression(', 'ProbeTrace::loss(', 'ProbeTrace::consider(')):continue
 for pc in sorted(img.code):
  if not start<=pc<start+img.sizes[name]:continue
  for dest in succ(pc):
   if start<=dest<=pc:
    cuts[pc,dest]=16 if '::consider(' in name else 24
    source_cuts[hex(pc)]=dict(name=name,offset=hex(pc-start),target=hex(dest-start),count=cuts[pc,dest])
records={}
@lru_cache(None)
def function(start):
 g={};todo=[start]
 while todo:
  pc=todo.pop()
  if pc in g:continue
  g[pc]=succ(pc);todo.extend(g[pc])
 def weight(pc):
  n,op,a,_=img.code[pc]
  return cost(op)+(function(target(pc)) if op in ('call','rcall') and target(pc)!=pc+n else 0)
 result=bounded(g,weight,cuts);records[img.labels.get(start,hex(start))]=result;return result
results={name:function(addr) for name,addr in img.symbols.items() if 'ProbeTrace::beginFit(' in name or 'ProbeTrace::advanceFit(' in name}
# Store only feedback edges actually used by a cyclic component. Acyclic
# backwards compiler transfers are not loop witnesses and carry no count.
source_used={k:v for k,v in source_cuts.items() if any(a==int(k,16) for a,b in used_cuts)}
counts=Counter(row['name'].split('::')[2].split('(')[0] for row in source_used.values())
assert dict(counts)==dict(advanceFit=2,regression=2,loss=1,consider=1),('unreviewed source-loop topology',counts)
witnesses=[]
for (a,b),limit in sorted(used_cuts.items()):
 pcs=sorted(pc for pc in img.code if max(0,b-10)<=pc<=a)
 witnesses.append(dict(feedback=hex(a),target=hex(b),maximum_taken=limit,
                       instructions=[(hex(pc),img.code[pc]) for pc in pcs]))
result=dict(source_sha=SOURCE_SHA,source_header_sha256=HEADER_SHA256,
            source_manifest_sha256=SOURCE_MANIFEST_SHA256,
            input_sha256=EXPECTED,library_contract_source='tools/task0032/planner-linked-window.py',
            library_contract_sha256=CONTRACT_SHA256,complete=True,conditional_only=True,
            release_proof=False,board='RF2000v2',bounds=results,
            used_source_cuts=source_used,used_feedback_witnesses=witnesses,routines=records,
            source_coupling='Only sealed source count5..24, regression first0 or split2..count-3; source point counters increment once to the frozen count. Candidate-copy loop is literal16. Those six actually-used loops were independently reviewed in the pinned disassembly.',
            loop_method='For each SCC, one reviewed feedback edge is cut. At most N taken edges partition execution into N+1 cut-free paths. Multiplying the longest such path is conservative, including partial entry/exit. Condensation DAG and direct-call expansion preserve a conservative path bound.',
            assumptions=['Inherited finite-operand/normalization contracts of the pinned softfloat implementation',
                         'Exact linked source and valid sealed capture count/index state',
                         'No interrupt demand, peripheral wait, caller or interleaved foreground work included',
                         'Failed Flash-size guard: this is not a deployable or release-qualified image'])
args.out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'complete':True,'bounds':results,'used_source_loops':len(source_used),'conditional_only':True}))
