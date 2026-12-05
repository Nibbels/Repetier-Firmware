import json,zipfile,functools,math,sys,hashlib
z=zipfile.ZipFile(sys.argv[1])
results={}
q=json.loads(z.read('task0032/irq-cpu.json'));a=json.loads(z.read('a73-linked.json'));s=json.loads(z.read('task0032/slow-e-overflow.json'))
@functools.cache
def conv(a,b,k):return tuple(max((a[i]+b[j-i] for i in range(j+1) if a[i] is not None and b[j-i] is not None),default=None) for j in range(k+1))
def shared(f,d,ep,n1,ne,blocked,own):
 k=n1+ne+2; k1=ne+2 if n1 else 0
 if not n1: sums=[0]*(k1+1)
 else:
  sums=[x+10 for x in d[:k1+1]]; p=tuple(ep['entryPrefix']); t=tuple(ep['returnSuffix']); c=tuple(ep['completeInvocation']); chain=conv(p,t,k1)
  for n in range(2,n1+1):
   sums=[max(x,y+10*n) if y is not None else x for x,y in zip(sums,chain)]
   if n<n1:chain=conv(chain,c,k1)
 return max(min(sums[u],blocked+5*u,own)+f[k-u] for u in range(k1+1))
def pwm(q,n):
 e=q['22']['eventCostDiagnostic']; counts={'heaterFrame':math.ceil(n/128),'compensation':math.ceil(n/62),'adcPublication':math.ceil(n/32),'keyScan':min(n,math.ceil(n/2)+1)}
 return n*10+min(n*e['peakBodyCycles'],n*e['baseBodyCycles']+sum(counts[k]*e['eventSurchargeCycles'][k] for k in counts))
for b,qq in q['boards'].items():
 fg=a['boards'][b]['foregroundMask']['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount'];d=qq['17']['cumulativeAdmission']; old=s['boards'][b]; base=old['generalConditionalCountFrontierInputs'];mask=base['totalAdmissionBlockedOwnUpperIncludingEntry'];full=base['fullOwnUpperIncludingEntry']; eo=qq['21']['ownCpuBodyCycles']+10; lower=max(qq[str(v)]['ownCpuBodyCycles']+10 for v in (23,25,26,32))
 def calc(n1,ne,offset):
  for n in range(offset,offset+4):
   lo=max(1,(n-offset)*4096);hi=min(16383,(n-offset+1)*4096-65)
   charge=64+10+lower+ne*eo+pwm(qq,n)+shared(fg,d['maxOwnClocksByOpenInstructionCount'],d['endpointPathClocks'],n1,ne+n,n1*mask,n1*full)+5*(n1+ne+n+2)
   h=max(lo,charge)
   if h<=hi:return charge,h,n
  return None
 rows=[]
 for r in old['generalConditionalCountFrontier']:
  n1,ne=r['timer1Count'],r['timer0aCount']; before=r['conditionalCover']; v=calc(n1,ne,3); assert (v is None)==(before is None) and (not v or v==(before['upper'],before['horizon'],before['pwmInvocations'])),(b,r,v)
  after=calc(n1,ne,2); rows.append((n1,ne,v,after)); assert not v or (after and after[0]<=v[0] and after[1]<=v[1])
 results[b]=rows
 print(b,'max change',max(x[2][0]-x[3][0] for x in rows if x[2] and x[3]),'new rows',sum(x[2] is None and x[3] is not None for x in rows),'E@4 T1',max((x[1] for x in rows if x[0]==4 and x[2]),default=-1),'->',max((x[1] for x in rows if x[0]==4 and x[3]),default=-1),'sample T1=4 E=5',[(x[2],x[3]) for x in rows if x[:2]==(4,5)])

if len(sys.argv)>2:
 with open(sys.argv[2], "w") as f: json.dump(results,f,indent=2); f.write("\n")
