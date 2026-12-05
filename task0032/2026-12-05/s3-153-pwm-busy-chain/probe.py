"""Independent arithmetic probe for S3.153, not a release certificate."""
import json,zipfile,functools,math,sys
z=zipfile.ZipFile(sys.argv[1])
a=json.loads(z.read('a73-linked.json'));q=json.loads(z.read('task0032/irq-cpu.json'));s=json.loads(z.read('task0032/slow-e-overflow.json'))
# Independent max-plus computation for partial first/last and complete interior invocations.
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
result={}
for b,v in q['boards'].items():
 f=a['boards'][b]['foregroundMask'];fg=f['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount'];d=v['17']['cumulativeAdmission']; old=s['boards'][b]; base=old['generalConditionalCountFrontierInputs'];mask=base['totalAdmissionBlockedOwnUpperIncludingEntry'];full=base['fullOwnUpperIncludingEntry'];eo=v['21']['ownCpuBodyCycles']+10; lower=max(v[str(vv)]['ownCpuBodyCycles']+10 for vv in (23,25,26,32));prefix=v['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']['bodyThroughOcr0bWriteUpperCycles']+10
 def cov(k,n1,ne,mm,ff):
  carry=lower+pwm(v,k) if k<2 else max(lower+pwm(v,k),pwm(v,k+1))
  return shared(fg,d['maxOwnClocksByOpenInstructionCount'],d['endpointPathClocks'],n1,ne+k,n1*mm,n1*ff)+5*(n1+ne+k+2)+ne*eo+prefix+carry
 rows=[[k,n1,ne,cov(k,n1,ne,mask,full)] for k in range(3) for n1 in range(5) for ne in range(11)]
 print(b, 'unrestricted conditional nT1=1/2/3 E=0', [cov(k,k+1,0,mask,full) for k in range(3)])
 scopes={}
 for axis,m in old['settledMixedPlateau'].items():
  mm=m['timer1BlockedUpperIncludingEntry'];ff=m['timer1OwnUpperIncludingEntry'];tx=v['26']['txEventBodyCycles'];
  def wcharge(h):
   n=h//640+4
   return pwm(v,h//4096+3)+(h//16384+3)*(v['23']['ownCpuBodyCycles']+10)+n*(v['25']['ownCpuBodyCycles']+10)+n*(tx['byteDelivered']+10)+(n+1)*(tx['emptyRing']+10)+f['continuousForegroundHeaterResponseCycles']+ff+max(120,lower)
  H=next(h for h in range(1,30001) if h//4096==(h+64)//4096 and wcharge(h)<h)
  lo=max(H+4032,4096);hi=65279-H
  # Inclusive release clusters of length H; exact spacing >= lo.
  counts=[1+(4096*k+4031+H)//lo for k in range(3)]
  costs=[cov(k,n1,0,mm,ff) for k,n1 in enumerate(counts)]
  assert all(c<=4096*k+4031 for k,c in enumerate(costs)) and lo<=hi
  # Recompute phase-conditioned wrap response for an independent max count on entire 16383-cycle horizon.
  n1=1+(16383+H)//lo
  wrap=None
  for n in range(2,6):
   wl=max(1,(n-2)*4096);wh=min(16383,(n-1)*4096-65)
   charge=64+10+lower+pwm(v,n)+shared(fg,d['maxOwnClocksByOpenInstructionCount'],d['endpointPathClocks'],n1,n,n1*mm,n1*ff)+5*(n1+n+2)
   if max(wl,charge)<=wh:wrap=[charge,max(wl,charge),n];break
  scopes[axis]=dict(H=H,period=[lo,hi],counts=counts,work=costs,rearm=max(c-4096*k for k,c in enumerate(costs)),wrapCount=n1,wrap=wrap)
  print(' ',axis,scopes[axis])
 result[b]=dict(frontier=rows,scopes=scopes)
if len(sys.argv)>2:json.dump(result,open(sys.argv[2],'w'),indent=2)
