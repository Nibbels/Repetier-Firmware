"""Reproduce the 285 selected E tracking case summaries from exact #2037."""
import hashlib,json,re,sys,zipfile
from collections import defaultdict
from pathlib import Path
archive=Path(sys.argv[1]);sha='ce63cec3cda025e99ba607cb8d9664a721edd5bb973ad0d77369b68072afb28c';assert hashlib.sha256(archive.read_bytes()).hexdigest()==sha
member='task0032/linked-advance-debt.json';groups={'continuousChainCases','nestedChainCases','stableCmpChainCases','nestedRxCases','jointPeripheralCases','jointForegroundCases','jointDmsCases','jointTxCases','jointCommandCases','jointPlannerCases','jointPlannerExtrusionCases','jointSustainedRxCases'}
rows=[];counts=defaultdict(int)
with zipfile.ZipFile(archive) as z:
 s=json.loads(z.read('summary.json'));assert s['sha']=='1fff23daa204c7f83327a56174c92269fdbd552a' and not s['failures']
 with z.open(member) as f:
  board=field=None;record=None
  for l in f:
   m=re.match(rb'^    "(RF[^\"]+)": \{',l)
   if m:board=m[1].decode();field=None;record=None
   m=re.match(rb'^      "([^\"]+)": ',l)
   if m:field=m[1].decode();record=None
   if field not in groups:continue
   if l==b'        {\n':record=[l];continue
   if record is None:continue
   record.append(l)
   if not re.match(rb'^        \},?\s*$',l):continue
   v=json.loads(b''.join(record).strip().rstrip(b','));record=None
   k=(board,field);idx=counts[k];counts[k]+=1
   epoch=v['signedEpochTrace'];pending=epoch['maximumAtomicPending']
   assert pending==v.get('maximumAtomicPending',v.get('maximumPending'))
   r=dict(board=board,field=field,index=idx,advance=v['advance'],intervalTicks=v['intervalTicks'],primaryRate=v['maximum'],phase=v.get('initialTimer0PrescalerPhase'),commandCase=v.get('commandCase'),pending=pending,baseMin=epoch['minimumAtomicBaseResidual'],baseMax=epoch['maximumAtomicBaseResidual'],lead=epoch['maximumObservedLead'],age=v['maximumObservedOutstandingAgeCycles'] if 'maximumObservedOutstandingAgeCycles' in v else v['maximumOutstandingAgeCycles'],finalPending=v.get('finalPending',v.get('heldSingleton')),retries=v.get('nominalRetryCount',v.get('nominalDebtRetries')),maxAlignments=epoch['maximumAlignmentsPerHighDebtEpoch'],physicalRises=v.get('physicalRises'),lateCycles=v.get('lateCycles'),ratioUnits=v.get('ratioUnits'),deferSregRestore=v.get('deferSregRestore'),stableCmpTarget=v.get('stableCmpTarget'),segments=v['segments'],actualRx=bool(v.get('actualRx')),completedSlots=v['completedSlots'])
   assert r['maxAlignments']<=1
   rows.append(r)
assert len(rows)==285
result={'archiveSha256':sha,'testedSha':s['sha'],'sourceMember':member,'rows':rows}
encoded=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
assert hashlib.sha256(encoded).hexdigest()=='343d8408b8133433cd26add9c5da5fc634f8824a15cbe96980dcd93e4358d2ed'
sys.stdout.buffer.write(encoded)
