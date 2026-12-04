"""Verify that the independent RF2000 trace auditor rejects corrupted observations."""
import argparse,json,subprocess,sys,tempfile
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
for name in ('driver','source','private','out'):p.add_argument(name,type=Path)
a=p.parse_args()
audit=Path(__file__).with_name('audit_slice.py')
def trace(n):return json.loads((a.private / f'{n}-35-binary-v2.json').read_text())
def samples(j):return [q for q in j['queue'] if 'gain' in q and not q['flags']&1]
def lower_gain(j):
    q=next(q for q in samples(j) if not q['e'] and q['gain']>0)
    q['gain']=0
def missed_base(j):
    q=next(q for q in samples(j) if q['e']>=1)
    q['e']-=1
def spuriously_stop(j):j['activeProfiles'][10][1]=j['activeProfiles'][11][0]=0
def skip_coast(j):j['activeProfiles'][-2][1]=j['activeProfiles'][-1][0]=1
def reverse_rise(j):
    row=next(v for v in j['signedEvents'] if v[1]=='pulse')
    row[2]*=-1
def stale_lag(j):j['targetSignedLagRange']=[0,0]
def missing_ack(j):j['creditReport']['hostReceivedAckCycles'].pop()
def change_wire(j):j['wire']=('00' if j['wire'][:2]!='00' else 'ff')+j['wire'][2:]
def undepleted(j):j['finalPending']=1
checks=[(60,lower_gain),(60,missed_base),(60,spuriously_stop),(32,skip_coast),(60,reverse_rise),
        (60,stale_lag),(32,missing_ack),(60,change_wire),(60,undepleted)]
verdict={}
with tempfile.TemporaryDirectory() as folder:
    raw=Path(folder)/'private.json'; out=Path(folder)/'summary.json'
    for n in (32,60):
        raw.write_text(json.dumps(trace(n)))
        subprocess.run([sys.executable,'-B',audit,a.driver,a.source,raw,out],check=True)
    for n,change in checks:
        j=trace(n);change(j);raw.write_text(json.dumps(j))
        test=subprocess.run([sys.executable,'-B',audit,a.driver,a.source,raw,out],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        assert test.returncode!=0 and 'AssertionError' in test.stdout,change.__name__
        verdict[change.__name__]='rejected'
a.out.write_text(json.dumps(dict(unalteredTracesAccepted=2,negativeControls=verdict),indent=2)+'\n')
