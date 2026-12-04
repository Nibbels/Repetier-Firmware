#!/usr/bin/env python3
"""Local exploratory exact linked I-state graph; no production admission."""
import argparse, hashlib, json, re, zipfile
import networkx as nx
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
WRITES=set('adc add and andi asr bld com dec eor inc in ld ldd ldi lds lsl lsr neg or ori ror sbc sbci ser sub subi swap clr rol'.split())
NO_WRITE=set('cp cpc cpi cpse tst sbrc sbrs sbic sbis st std sts out sbi cbi nop push ret reti jmp rjmp call rcall ijmp eijmp icall eicall break cli sei wdr bset bclr clc sec clt set bst'.split())
SKIP=('sbrc','sbrs','sbic','sbis','cpse')
def target(arg):
 m=re.search(r';\s*0x([0-9a-f]+)\s*<',arg) or re.match(r'0x([0-9a-f]+)',arg);assert m,arg;return int(m[1],16)
def cost(op):
 if op in ('call','ret','reti','eicall'):return 5
 if op in ('rcall','icall'):return 4
 if op in SKIP or op in ('jmp','lpm','elpm'):return 3
 if op.startswith('br') or op in ('rjmp','ijmp','eijmp','ld','ldd','lds','st','std','sts','push','pop','sbi','cbi','adiw','sbiw','mul','muls','mulsu','fmul','fmuls','fmulsu'):return 2
 return 1

def parse(dump):
 labels={m[2]:int(m[1],16) for m in re.finditer(r'^([0-9a-f]+) <(.*)>:$',dump,re.M)}
 ins={}
 for line in dump.splitlines():
  m=re.match(r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$',line)
  if m:ins[int(m[1],16)]=(len(bytes.fromhex(m[2])),m[3],m[4])
 return ins,labels

def graph17(ins,labels):
 # Same v17 I/SREG dataflow as irq-mask-cfg.py; no PWM constant tracking.
 root=(labels['__vector_17'],(),(None,)*3,(),0)
 g=nx.DiGraph();todo=[root];seen=set()
 while todo:
  x=todo.pop()
  if x in seen:continue
  seen.add(x);pc,ret,stack,regtuple,I=x; assert 3<=len(stack)<=512 and len(seen)<500000
  w,op,arg=ins[pc];n=pc+w;a=arg.split(';')[0].strip();toks=a.split(', ');regs=dict(regtuple);next_i=I
  def getreg(r):return regs.get(int(r[1:]))
  def setreg(r,v):
   d=int(r[1:]);regs.pop(d,None)
   if v is not None:regs[d]=v
  def kill(r):setreg(r,None)
  if op=='in' and toks[1]=='0x3f':setreg(toks[0],I)
  elif op=='out' and toks[0]=='0x3f':
   next_i=getreg(toks[1]);assert next_i is not None,(hex(pc),arg)
  elif op=='sei':next_i=1
  elif op=='cli':next_i=0
  elif op=='push':stack+=(getreg(toks[0]),)
  elif op=='pop':setreg(toks[0],stack[-1]);stack=stack[:-1]
  elif op=='mov':setreg(toks[0],getreg(toks[1]))
  elif op=='movw':
   d,s=(int(t[1:]) for t in toks);lo,hi=regs.get(s),regs.get(s+1);setreg('r'+str(d),lo);setreg('r'+str(d+1),hi)
  elif op in ('adiw','sbiw'):kill(toks[0]);kill('r'+str(int(toks[0][1:])+1))
  elif op in ('mul','muls','mulsu','fmul','fmuls','fmulsu'):kill('r0');kill('r1')
  elif op in ('lpm','elpm'):kill(toks[0] if a else 'r0')
  elif op in WRITES:kill(toks[0])
  elif op not in NO_WRITE and not op.startswith('br'):raise AssertionError((hex(pc),op))
  if op in ('ld','st','lpm','elpm'):
   for i,rs in enumerate(('X','Y','Z')):
    if re.search(r'(?:^|, )(?:'+rs+r'\+|-'+rs+r')(?:,|$)',a):kill('r'+str(26+2*i));kill('r'+str(27+2*i))
  assert not (op in ('bset','bclr') and a=='7')
  assert not (op=='out' and re.match(r'0x3[de],',a))
  assert not (op=='sts' and re.match(r'0x00(?:5[dDeEfF]),',a))
  if op in ('icall','eicall','ijmp','eijmp'):raise AssertionError((hex(pc),op))
  elif op in ('call','rcall'):
   t=target(arg)
   if op=='rcall' and t==n:nexts=[(n,ret,stack+(None,)*3)]
   else:assert n not in ret;nexts=[(t,ret+(n,),stack+(None,)*3)]
  elif op in ('jmp','rjmp'):nexts=[(target(arg),ret,stack)]
  elif op in ('ret','reti'):
   if ret:assert op=='ret';nexts=[(ret[-1],ret[:-1],stack[:-3])]
   else:assert len(stack)==3 and op=='reti';nexts=[]
  else:
   nexts=[(n,ret,stack)]
   if op.startswith('br') and op!='break':nexts.append((target(arg),ret,stack))
   if op in SKIP:nexts.append((n+ins[n][0],ret,stack))
  rt=tuple(sorted(regs.items()));nexts=[(q,r,s,rt,next_i) for q,r,s in nexts]
  g.add_node(x);g.add_edges_from((x,y) for y in nexts);todo.extend(nexts)
 return g,root

def blocked_states(g,ins):
 delayed={y for x,y in g.edges if y[-1] and (ins[x[0]][1]=='sei' or (ins[x[0]][1]=='out' and ins[x[0]][2].split(';')[0].strip().startswith('0x3f,')))}
 return {x for x in g if not x[-1]}|delayed

def e_tail(ins,labels,advance):
 start=labels['__vector_21'];end=min(a for a in labels.values() if a>start)
 graph=nx.DiGraph();todo=[start];seen=set()
 while todo:
  pc=todo.pop()
  if pc in seen:continue
  seen.add(pc);assert start<=pc<end
  w,op,arg=ins[pc];n=pc+w;assert op not in ('sei','call','rcall','icall','eicall','jmp','ijmp','eijmp','ret')
  if op=='reti':nexts=[]
  elif op=='rjmp':nexts=[target(arg)]
  elif op.startswith('br'):nexts=[n,target(arg)]
  elif op in SKIP:nexts=[n,n+ins[n][0]]
  else:nexts=[n]
  graph.add_node(pc);graph.add_edges_from((pc,q) for q in nexts);todo.extend(nexts)
 clear={int(p['flagClear'],16) for p in advance['linkedComparePaths'] if p['owner']=='__vector_21'}
 assert len(clear)==1
 disarms=set()
 for pc in graph:
  w,op,arg=ins[pc];a=arg.split(';')[0].strip().lower()
  if op=='sts' and a.startswith('0x006e,'):
   reg=a.split(',')[1].strip();assert ins[pc-2][1]=='andi' and ins[pc-2][2].split(';')[0].strip().lower()==reg+', 0xfd';disarms.add(pc)
 assert disarms
 # Each entry-to-return path commits a fresh compare or masks the owner.
 without=graph.subgraph(set(graph)-clear-disarms)
 reachable=nx.descendants(without,start)|{start}
 assert not any(ins[pc][1]=='reti' for pc in reachable)
 # No further owner writes after the rearm transaction or disarm.
 for pc in clear|disarms:
  assert not nx.descendants(graph,pc)&(clear|disarms)
 tails=set(clear)
 for pc in clear:tails|=nx.descendants(graph,pc)
 graph=graph.subgraph(tails)
 assert nx.is_directed_acyclic_graph(graph)
 tail={}
 for pc in reversed(list(nx.topological_sort(graph))):tail[pc]=cost(ins[pc][1])+max((tail[y] for y in graph.successors(pc)),default=0)
 clear_tail=max(tail[pc] for pc in clear)
 sample_return=max(p['readThroughClearUpperCycles'] for p in advance['linkedComparePaths'] if p['owner']=='__vector_21')+clear_tail # count clear twice conservatively
 assert sample_return+5<129
 return dict(sampleThroughReturnUpper=sample_return,clearThroughReturnUpper=clear_tail,minimumNewFlagAfterSample=129,disarmSites=sorted(hex(x) for x in disarms))

