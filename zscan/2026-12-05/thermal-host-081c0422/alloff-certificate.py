#!/usr/bin/env python3
"""Independent archived all-off witness pairing and conditional recovery bound."""
import argparse,base64,gzip,hashlib,json,lzma,re,zipfile
from pathlib import Path
PIN='acbca7e8a2a9438274995afefa1d8274ec37ad54'
TREE='7512d86748562234ac07e8eb643c5f322fee8bad'
ZIP='154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0'
STATIONARY='6ddb56f21a138e53845e1cfc95107b58d28e72bde1c3c9074c23544fd15928fd'
REENTRY='ac847f9108f5ffc28eff65341c39175338633e7b6de4774783c967de3f60087d'
COMPOSITION='793b2310f133ba479ed83719a619f5838ae850b812328c1de1861564599866a8'
AUTHORIZATION='0f0ea656fc143cfe08c44d9961c4d0217166eeff75e9f4a4ef7c282988809e66'
RUN=47576054660
EXECUTED='8b4b28c52a4f6c2feecdfc7c3b7b90242c1ff341'
P=391*4096
Q=256
AGE=6250
LEASE=12500
GUARD=4

def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def ceil(a,b):return (a+b-1)//b
def check_report(j,b,read_range,duty_range,release_range):
    assert (j['source'],j['production'],j['archive'],j['board'])==(PIN,TREE,ZIP,b)
    assert not j['releaseProof'] and len(j['passes'])==3
    wrap=j['wrap'];assert wrap==2048-j['phase']
    counter=lambda t:(65528+(t+j['phase'])//Q)&65535
    assert j['firstBatch']==j['publications'][0]
    assert j['firstBatch']['cycle']>wrap and not j['firstBatch']['state']&3
    assert j['firstBatch']['nextBatchValid']==1
    wrap_clear,=j['wrapClear']
    assert wrap_clear['firstPending']==wrap and wrap_clear['cycle']>=wrap
    n=len(j['passes'][0]['duties']);active=[i for i in range(n) if j['mask']&(1<<i)]
    assert active
    mode=j['mode'];held=j['heldChannel'];writes=j['stateWrites'];pubs=j['publications']
    within=lambda pc,r:r[0]<=int(pc,16)<r[1]
    assert all(x['channel']==i%len(j['passes'][0]['initialStates']) for i,x in enumerate(pubs))
    for k,x in enumerate(pubs[1:],1):
        assert x['state']&3==3 and x['stamp']==pubs[k-1]['nextBatchStart']
        assert wrap<x['batchFirstRead']<=x['batchLastRead']<x['cycle']
        assert x['raw']>0 and x['raw']<4092
    if mode=='publication':
        assert j['oldSample'] is j['denial'] is None
        assert wrap_clear['cycle']<pubs[0]['cycle']
    else:
        old=j['oldSample'];denied=j['denial']
        assert old['index']==held and old['cycle']<wrap<denied['cycle']
        assert denied['grants']==0 and denied['flags']&1==0 and denied['state']&8==0
        assert any(x['channel']==held and x['cycle']<old['cycle'] and x['value']==31 and within(x['pc'],read_range) for x in writes)
        if mode=='held':
            assert denied['state']==4 and j['diagnostic']['index']==255 and j['diagnostic']['raw']>0
        else:
            assert mode=='held-newer' and denied['state']==7
            newer=j['newerWhileBusy'];assert newer['channel']==held and newer['state']==7 and newer['cycle']<denied['cycle']
        assert any(x['channel']==held and denied['cycle']<=x['cycle']<j['passes'][0]['start'] and x['old']&4 and not x['value']&4 and within(x['pc'],release_range) for x in writes)
    flat=[g for p in j['passes'] for g in p['grants']]
    assert flat==j['grants']
    endpoints=[];prior={};first_arm={}
    prior_watch=None
    for p in j['passes']:
        grants=p['grants'];on=p['number']>0 or mode=='held-newer'
        assert [x['channel'] for x in grants]==(active if on else [])
        assert p['start']<p['watchdog']['cycle']<p['end']
        assert not p['watchdog']['flags']&2 and p['watchdog']['counter']==counter(p['watchdog']['cycle'])
        assert GUARD<(p['watchdog']['deadline']-p['watchdog']['counter'])&65535<=LEASE
        if prior_watch is not None:
            assert p['watchdog']['cycle']-prior_watch<LEASE*Q
        prior_watch=p['watchdog']['cycle']
        for g in grants:
            i=g['channel'];bit=2<<i
            assert p['start']<g['cycle']<p['watchdog']['cycle'] and within(g['pc'],duty_range)
            r=[x for x in writes if x['channel']==i and p['start']<=x['cycle']<g['cycle'] and not x['old']&8 and x['value']&8 and within(x['pc'],read_range)]
            t=[x for x in writes if x['channel']==i and p['start']<=x['cycle']<g['cycle'] and x['old']&8 and not x['value']&8 and within(x['pc'],duty_range)]
            assert len(r)==len(t)==1,(b,j['mode'],i,p['number'],r,t)
            r,t=r[0],t[0]
            assert r['cycle']<t['cycle']<g['cycle'] and not t['value']&(8|16|64)
            eligible=[x for x in pubs if x['channel']==i and x['cycle']<r['cycle']]
            assert eligible and eligible[-1]['state']&3==3 and eligible[-1]['stamp']==r['stamp']
            publication=eligible[-1]
            assert publication['cycle']>wrap
            age=(counter(t['cycle'])-r['stamp'])&65535
            assert age<=AGE
            newer=[x for x in pubs if x['channel']==i and r['cycle']<x['cycle']<t['cycle']]
            if newer:assert not t['old']&16 and t['value']&2 and t['stamp']==newer[-1]['stamp']
            else:assert t['old']&16 and not t['value']&2 and t['stamp']==r['stamp']
            assert g['counter']==counter(g['cycle']) and GUARD<(g['deadline']-g['counter'])&65535<=LEASE
            arm=[x for x in j['maskWrites'] if g['cycle']<x['cycle']<p['watchdog']['cycle'] and x['value']&bit]
            assert arm
            arm=arm[0];clear=[x for x in j['flagWrites'] if g['cycle']<x['cycle']<arm['cycle'] and x['value']&bit]
            if i not in prior:
                assert not g['oldActive'] and g['oldFlags']&bit and len(clear)==1 and clear[0]['old']&bit and not arm['old']&bit
                first_arm[i]=arm['cycle']
            else:
                assert g['oldActive'] and not g['oldFlags']&bit and not clear and arm['old']&bit
                assert publication['cycle']>prior[i]['reservation'] and r['stamp']!=prior[i]['stamp']
            row=dict(channel=i,passNumber=p['number'],publication=publication['cycle'],stamp=r['stamp'],reservation=r['cycle'],consumption=t['cycle'],ageTicks=age,grant=g['cycle'],arm=arm['cycle'],watchdog=p['watchdog']['cycle'])
            endpoints.append(row);prior[i]=row
        assert p['duties']==[(192 if i==n-1 else 64 if i==0 else 128) if on and i in active else 0 for i in range(n)]
    for i,edges in j['edges'].items():
        i=int(i)
        if i not in active:assert not edges
        else:
            assert edges and edges[0]['high'] and edges[0]['cycle']>first_arm[i]
            assert all(x['high']!=y['high'] and x['cycle']<y['cycle'] for x,y in zip(edges,edges[1:]))
            assert any(not x['high'] for x in edges)
    return dict(case=j['mode'],mask=j['mask'],heldChannel=held,wrap=wrap,firstBatch=j['firstBatch']['cycle'],
      lastInitialGrant=max(x['grant'] for x in endpoints if x['passNumber']==next(p['number'] for p in j['passes'] if p['grants'])),
      endpoints=endpoints,maxReservedAge=max(x['ageTicks'] for x in endpoints),
      firstAllEligiblePublication=max(next(x['cycle'] for x in pubs if x['channel']==i and x['state']&3==3) for i in active))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','evidence','out'):p.add_argument(name,type=Path)
    a=p.parse_args()
    assert sha(a.archive.read_bytes())==ZIP
    def load(name,h):
        raw=lzma.decompress((a.evidence/name).read_bytes());assert sha(raw)==h,name
        return json.loads(raw)
    s=load('reentry-1953-reports/stationary-rebind.json.xz',STATIONARY)['new']
    e=load('reentry-1953-reports/stationary-reentry.json.xz',REENTRY)
    c=load('thermal-composition-1953.json.xz',COMPOSITION)
    auth=load('thermal-authorization-1953.json.xz',AUTHORIZATION)
    assert s['tested_sha']==e['tested_sha']==c['source']==auth['source']==PIN
    assert c['temperature_period']==P
    root=a.evidence/'alloff-reports';manifest=json.loads((root/'manifest.json').read_text())
    assert manifest['run']==RUN and manifest['executed_commit']==EXECUTED and manifest['source']==PIN
    rows={}
    with zipfile.ZipFile(a.archive) as z:
        summary=json.loads(z.read('summary.json'));assert summary['sha']==PIN and not summary['failures']
        for m in manifest['boards']:
            b=m['board'];raw=(root/(b+'.json')).read_bytes();assert blob(raw)==m['blob']
            bundle=json.loads(raw)
            assert bundle['job']==m['job'] and bundle['run']==RUN and bundle['board']==b and bundle['executed_commit']==EXECUTED
            assert len(bundle['reports'])==m['count']
            syms=z.read(b+'/symbols.txt').decode().splitlines()
            def sym_range(prefix):
                matches=[x for line in syms if (x:=re.fullmatch(r'([0-9a-f]+) ([0-9a-f]+) [tT] (.*)',line)) and x[3].startswith(prefix)]
                assert len(matches)==1,(b,prefix)
                v=matches[0];start=int(v[1],16);return start,start+int(v[2],16)
            ranges=[sym_range(k) for k in ('HAL::HeaterSample::read(','HAL::setHeaterDuty(','HAL::HeaterSample::release()')]
            cases=[]
            for member in bundle['reports']:
                raw=gzip.decompress(base64.b64decode(member['gzip_base64'],validate=True))
                assert len(raw)==member['raw_bytes'] and sha(raw)==member['raw_sha256']
                j=json.loads(raw)
                case=check_report(j,b,*ranges);case['name']=member['name'];case['reportSha256']=member['raw_sha256'];cases.append(case)
            st=s['boards'][b];reentry=e['boards'][b];thermal=c['boards'][b];ar=auth['boards'][b]
            hal=z.read(b+'/build/sketch/HAL.cpp')
            assert sha(hal)==thermal['source_sha']
            for marker in (b'if(!Continuous) return s & SampleBusy;',b'if(!continuous || heaterBatchPrevious) heaterBatchValid=false;',b'heaterBatchStart=now;',b'heaterBatchValid=clockValid && heaterLeaseReady;',b'if(!sample || !sample->consume(channel)) return;',b'if((heaterGrantProgress & powered)!=powered) return;',b'if(regularPass) heaterGrantProgress |= thermalPassComplete;'):
                assert marker in hal
            # At cut after physical wrap + one timer quantum + maximal
            # outstanding COMPB return, no pre-wrap active COMPB remains.
            # Discard one whole batch after cut, then one complete rotation
            # with warm ADC success at least every second COMPB.
            n=reentry['ADC_channels'];J=st['compb_return_upper_from_equality']
            rotation=(64*(n+1)+1)*4096+2*J
            assert rotation==reentry['post_reentry_complete_batch_rotation_upper']
            clean_cut=Q+J
            recovery=clean_cut+rotation
            entry=thermal['latest_service_entry_from_equality']
            full=thermal['full_pass']['wall_upper'];reserve=thermal['reserve']['wall_upper']
            G=st['publication_gap_cycles'];R=st['reserve_budget_cycles']
            assert R==P-G-1 and entry+reserve<=R and entry+full<P
            assert ceil(st['batch_age_cycles']+full,Q)<AGE
            assert ar['guard_headroom_ticks']>0 and ar['new_publication_strict_slack']>0
            # Choose first actual nominal release strictly after recovery,
            # <= one P later. Previous pass must have finished, no busy
            # reservation remains. No other wrap within the entire bound.
            first_all_grants=recovery+P+entry+full
            assert first_all_grants<65536*Q
            assert ceil(P+entry+full,Q)<LEASE-GUARD
            # Independently enumerate all phase residues of the /256 clock
            # and worst next-release placement (both boundary choices).
            for phase in range(Q):
                assert (phase+P+entry+full)//Q<LEASE-GUARD
                for off in (0,1,P-1,P):
                    assert recovery+off+entry+full<=first_all_grants
            for case in cases:
                assert case['firstAllEligiblePublication']-case['wrap']<=recovery
                assert case['lastInitialGrant']-case['wrap']<=first_all_grants
            rows[b]=dict(cases=cases,grantsPaired=sum(len(x['endpoints']) for x in cases),
                maxObservedAgeTicks=max(x['maxReservedAge'] for x in cases),maxMeasuredWrapToFirstCompleteGrants=max(x['lastInitialGrant']-x['wrap'] for x in cases),
                adcChannels=n,compareReturnUpper=J,postWrapCut=clean_cut,completeRotation=rotation,
                allChannelsEligiblePublicationUpper=recovery,conditionalFirstCompleteGrantSetUpper=first_all_grants,
                condition='healthy stationary continuous Timer0/ADC, initially all off with live T5 and prior qualified pass, actual regular tick service within existing entry bounds, valid raw/control samples and defined positive PID output on selected channels; no held competing ticket, fault, rail, another wrap, new owner, boot or hardware proof')
            print(b,len(cases),rows[b]['grantsPaired'],recovery,first_all_grants,flush=True)
    assert sum(len(x['cases']) for x in rows.values())==28
    a.out.write_text(json.dumps(dict(source=PIN,archive=ZIP,run=RUN,boards=rows,releaseProof=False),indent=2)+'\n')
if __name__=='__main__':main()
