#!/usr/bin/env python3
"""Verify complete #1984 connected report bundles against original CI artifacts.
Attribute elapsed tick-post-to-service interval without double-counting IRQs
inside disjoint foreground call spans. No inference of WCET from finite data.
"""
import base64,gzip,hashlib,json,lzma,re,sys,zipfile
from pathlib import Path
canonical,root,artifacts,out=map(Path,sys.argv[1:])
sha=lambda b:hashlib.sha256(b).hexdigest()
blob=lambda b:hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
PIN='157251bf1d01988f58a43f5f9a2b301d6e75ff38'
TREE='aee9f376760b8545cdc574a6c92d1a64b9d8b249'
ZIP='b2a2489869517af60c65be32043243ac30543a4fd245dff6d1ee9aa2135d7914'
RUN=47581159825
EXECUTED='71d166f1e2bad396b866d008a1ace60a134d16a3'
ARTIFACTS={
 'RF1000':(15957854030,'04b4adf5027d73b21a0ee7d51029c949cb0f91a813f718683e98a699f63b4148'),
 'RF2000':(15958278252,'8f79e3eaa2b0ed79da76c72a04130f87397a50ac63aa733a937929d27c53f2dc'),
 'RF2000v2':(15957933448,'36462614bad728781f77fa2952acbcb755b8611e88953fd66c16eae7bb154f61'),
 'RF2000-X44':(15958885096,'579d50da349b7b198a7b8615bfa4272e26458bed749b9a728875831613c8fd37')}
assert sha(canonical.read_bytes())==ZIP
def load(name,h):
    b=lzma.decompress((root/name).read_bytes());assert sha(b)==h,name
    return json.loads(b)
st=load('reentry-1984-reports/stationary-rebind.json.xz','ce8f79a13672d6c52aa9256fba969a56fcbb70644349b0e43b4bad58c92c79e6')['new']
co=load('reentry-1984-reports/thermal-composition.json.xz','cec2d97bac3fdf0cdd2c676d8fffaa77a8794381b6b3021ea4475d53729b44ff')
assert st['tested_sha']==co['source']==PIN
r=root/'service-entry-1984-reports'
manifest=json.loads((r/'manifest.json').read_text())
assert (manifest['source'],manifest['run'],manifest['executed_commit'])==(PIN,RUN,EXECUTED)
def sym_range(lines,prefix):
    matches=[m for l in lines if (m:=re.fullmatch(r'([0-9a-f]+) ([0-9a-f]+) [tT] (.*)',l)) and m[3].startswith(prefix)]
    m,=matches
    a=int(m[1],16);return a,a+int(m[2],16)
def within(pc,r):return r[0]<=int(pc,16)<r[1]
def clipped(x,a,b):
    if not x:return None
    s,e=max(a,x['start']),min(b,x['end'])
    return (s,e) if e>s else None
rows={}
with zipfile.ZipFile(canonical) as z:
    summary=json.loads(z.read('summary.json'));assert summary['sha']==PIN and not summary['failures']
    for m in manifest['boards']:
        b=m['board'];raw=(r/(b+'.json')).read_bytes();assert blob(raw)==m['blob']
        bundle=json.loads(raw);assert (bundle['board'],bundle['job'],bundle['run'],bundle['executed_commit'])==(b,m['job'],RUN,EXECUTED)
        aid,ah=ARTIFACTS[b];artifact=artifacts/(b+'.zip');assert sha(artifact.read_bytes())==ah
        lines=z.read(b+'/symbols.txt').decode().splitlines()
        pwm=sym_range(lines,'__vector_22')
        thermal=sym_range(lines,'Commands::serviceTemperatureTick()')
        read=sym_range(lines,'HAL::HeaterSample::read(')
        duty=sym_range(lines,'HAL::setHeaterDuty(')
        wd=sym_range(lines,'tryThermalWatchdogFeed(')
        assert len(bundle['reports'])==m['count']==4
        cases=[]
        with zipfile.ZipFile(artifact) as az:
            assert set(az.namelist())=={x['name'] for x in bundle['reports']}
            for member in bundle['reports']:
                raw=gzip.decompress(base64.b64decode(member['gzip_base64'],validate=True))
                assert len(raw)==member['raw_bytes'] and sha(raw)==member['raw_sha256']
                assert raw==az.read(member['name'])
                j=json.loads(raw)
                assert (j['board'],j['source_sha'],j['integration_sha'],j['production_tree'])==(b,PIN,PIN,TREE)
                assert not j['releaseProof'] and j['partial_power'] and not j['wrap_after_ticks']
                assert j['sha_elf']==sha(z.read(b+'/build/Repetier.ino.elf'))==summary['targets'][b]['elf_sha256']
                assert j['sha_hex']==sha(z.read(b+'/build/Repetier.ino.hex'))
                assert j['sha_disassembly']==sha(z.read(b+'/disassembly.txt'))
                assert not j['rx_hardware']['lostByteIds'] and not j['rx_hardware']['dorEvents']
                wire=bytes.fromhex(j['offered_wire_hex'])
                assert [x['value'] for x in j['rx_hardware']['byteReads']]==list(wire)
                assert len(wire)==j['rx_accepted']==j['rx_ring_peak']==j['rx_at_first_fit_return']
                assert j['rx_ring_at_stop']==len(wire)-j['rx_foreground_consumed']
                assert j['rx_foreground_consumed']==(5 if j['burst']=='ascii127' else 10)
                assert j['queue_count_at_stop']==(1 if j['owner']=='host-zos' else 0)
                assert (j['host_dispatch'] is None)==(j['owner']=='host-zos')
                posts=[x for x in j['temperature_flag_stores'] if x['old']==0 and x['value']==1]
                clears=[x for x in j['temperature_flag_stores'] if x['old']==1 and x['value']==0]
                assert len(posts)==len(clears)==len(j['accepted_temperature_service_observations'])==len(j['thermal_calls'])==len(j['watchdog_feeds'])==2
                assert posts[1]['origin']-posts[0]['origin']==391*4096
                channels=j['active_channels']
                assert set(j['all_channel_endpoints'])=={str(ch) for ch in channels}
                assert len(j['all_heater_commits'])==2*len(channels)
                timing=j['initial_peripherals']
                counter=lambda c:(timing['timer3Counter']+(c+timing['sharedTimerPrescalerPhase'])//256)&65535
                endpoints=[]
                for i,(post,clear,o,tc,wdr) in enumerate(zip(posts,clears,j['accepted_temperature_service_observations'],j['thermal_calls'],j['watchdog_feeds'])):
                    assert within(post['pc'],pwm) and within(clear['pc'],thermal)
                    assert within(wdr['pc'],wd)
                    a=post['cycle'];origin=post['origin'];v=o['acceptedService'];end=v['start']
                    assert (o['origin'],o['post'],o['clear'])==(origin,a,clear['cycle'])
                    assert v['start']<=clear['cycle']<tc['start']<tc['end']<=v['end']
                    assert tc==o['thermal'] and a<=clear['cycle']
                    assert tc['start']<wdr['cycle']<tc['end']
                    assert not wdr['flags']&2
                    reserve=[]
                    for ch in channels:
                        ep=j['all_channel_endpoints'][str(ch)][i]
                        rr,rt,g,pr=(ep[k] for k in ('reserve','retire','grant','progress'))
                        assert (ep['origin'],ep['post'],ep['clear'])==(origin,a,clear['cycle'])
                        assert tc['start']<=rr['cycle']<rt['cycle']<g['cycle']<pr['cycle']<wdr['cycle']
                        assert within(rr['pc'],read) and within(rt['pc'],duty)
                        assert rr['value']&8 and not rr['old']&8 and rt['old']&8 and not rt['value']&(8|16|64)
                        assert ep['age_at_retire_timer3_ticks']==(counter(rt['cycle'])-rr['stamp'])&65535<=6250
                        assert g in j['all_heater_commits'] and g['channel']==ch and pr==j['progress_commits'][i]
                        assert wdr['deadline']==pr['value']
                        pubs=j['sample_publications'][str(ch)]
                        elig=[x for x in pubs if x['cycle']<rr['cycle']]
                        assert elig and elig[-1]['timer3_batch_start']==rr['stamp']
                        newer=[x for x in pubs if rr['cycle']<x['cycle']<rt['cycle']]
                        assert newer==ep['intervening_new_publications']
                        if newer:assert rt['stamp']==newer[-1]['timer3_batch_start'] and rt['value']&2 and not rt['old']&16
                        else:assert rt['stamp']==rr['stamp'] and rt['old']&16 and not rt['value']&2
                        if i:
                            previous=j['all_channel_endpoints'][str(ch)][0]
                            assert elig[-1]['cycle']>previous['reserve']['cycle'] and rr['stamp']!=previous['reserve']['stamp']
                        reserve.append(rr['cycle']-origin)
                    limit=co['boards'][b]['latest_service_entry_after_post']
                    reslim=st['boards'][b]['reserve_budget_cycles']
                    gap=max(0,end-a)
                    assert o['entrySufficientLimit']==limit and o['postToEntry']==gap
                    assert o['lastReserveFromEquality']==max(reserve) and o['reserveLimit']==reslim
                    assert o['passReturnFromEquality']==v['end']-origin
                    assert o['entrySufficientConditionMet']==(gap<=limit) and o['reserveConditionMet']==(max(reserve)<=reslim)
                    assert o['passReturnSufficientConditionMet']==(v['end']-origin<=1597183)
                    assert all(o[k] for k in ('entrySufficientConditionMet','reserveConditionMet','passReturnSufficientConditionMet'))
                    # Attribute *wall time*, not own cycles. Spans include
                    # nested IRQs and any callees; check disjointness.
                    spans=[]
                    if end>a:
                        for category,call in [('fit',j['first_fit']),('dispatch',j['host_dispatch']),*[('preview',x) for x in o['previewsBeforeAcceptedEntry']]]:
                            q=clipped(call,a,end)
                            if q:spans.append((q[0],q[1],category))
                    spans.sort()
                    assert all(x[1]<=y[0] for x,y in zip(spans,spans[1:]))
                    elapsed={k:sum(e-s for s,e,c in spans if c==k) for k in ('fit','dispatch','preview')}
                    elapsed['other']=gap-sum(elapsed.values());assert elapsed['other']>=0
                    assert sum(elapsed.values())==gap
                    endpoints.append(dict(number=i,postToEntry=gap,entryLimit=limit,entrySeparation=limit-gap,
                        lastReserve=max(reserve),returnFromEquality=v['end']-origin,
                        wallAttribution=elapsed,previewCallDurations=[x['end']-x['start'] for x in o['previewsBeforeAcceptedEntry']]))
                cases.append(dict(name=member['name'],rawSha256=member['raw_sha256'],owner=j['owner'],burst=j['burst'],endpoints=endpoints))
        rows[b]=dict(originalArtifact=aid,originalZipSha256=ah,cases=cases,grantsPaired=2*len(channels)*len(cases))
        for case in cases:
            o=case['endpoints'][1]
            print(b,case['name'],o['postToEntry'],o['wallAttribution'],o['entrySeparation'],flush=True)
assert sum(len(x['cases']) for x in rows.values())==16
assert sum(len(c['endpoints']) for x in rows.values() for c in x['cases'])==32
assert sum(x['grantsPaired'] for x in rows.values())==80
out.write_text(json.dumps(dict(source=PIN,archive=ZIP,run=RUN,boards=rows,scope='independent archive identity and finite wall-time attribution only; no general service WCET or release proof',releaseProof=False),indent=2)+'\n')
