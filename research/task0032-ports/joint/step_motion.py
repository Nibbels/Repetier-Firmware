"""X44 #2995, arbitrary-offer TX at the active step, with E and Z credit."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import step_date as d, step_third_fault as fault

e = d.e
c,r,p = e.c,e.r,e.p
any_tx = e.step_any
s = any_tx.s
CANDIDATES = (0xe438,0xf08c,0x2b4f8)
PREVIOUS = 1038
CARRY = 114


def limits():
    """Common old timer before STEP and through the following Z test."""
    assert any_tx.clock()['span']<4096 and c.clock.SITES==CANDIDATES
    assert (max(s.B),s.A,any_tx.OTHER)==(837,231,111)
    # The extra opening e7ba admits A. Even with Q and four more
    # selections there is room for only one A and one B in this prefix.
    # Include the branch through e7ba even when A wins there.
    own,openings = s.later.PREFIX[s.STEP]
    assert (own,openings)==(179,4)
    counter = 4+2+196+own+s.A+max(s.B)+3*any_tx.OTHER
    assert counter==1782 and counter+84+52+4+512<3000
    assert c.step_third_z.bounds()['upper']==2410
    # May have reached STEP before TX, hence no timestamp argument from
    # the previous line alone. Require the actual Z age at the test.
    low = 8+118+169+46+61-4
    assert 512-low==CARRY and 128+1>=CARRY
    assert 1+196+4+max(s.B)==PREVIOUS
    return dict(clock=counter,sample=low,age=CARRY,priorTop=PREVIOUS+1)


def linked(root,archive):
    results = []
    def inspect(*args):
        row = fault.linked(*args[:4],archive)
        assert row==fault.limits() and row['sampleWithA']==limits()['sample']+121
        results.append(row)
    r.step_clock.prior.solo_tx_phase.run(root,archive,follow=inspect)
    row, = results
    return row


def general(case,split,caps,*,verify=True):
    """No E refusal. Age rules out both age retries, keep the flag case."""
    name,tx,first = case[:3]
    assert first==1 and tx in (74,84)
    table = p.grant_clock.restrict(case)
    proof = p.pwmprice.Proof(p.zmove_select.Proof(caps))
    plain = p.pwmprice.Proof(p.pwmprice.timer.Proof(caps))
    # For STEP at CLI a marked return forces the immediate timer.
    # No earliest-offer savings may be applied.
    controls = r.step_retry.requirements(proof,table,split,537,clock=limits()['clock'],
                                        ready=False,verify=verify)
    assert not controls['flag']
    # At IN, immediate Timer1 must precede the CLI. All original
    # failures used at least one selection before that new Timer1.
    for row in proof.timelines(table,(s.STEP,0xe436),split):
        if row[2][0]==0:
            assert not c.step_peers.failures(row,tx,c.g.COMMON,verify)
    # For THIRD, only three CLI paths can have a failing flag return.
    # Do not infer this from the number of early occupancies.
    for q in (0xe436,0xf08a,0x2b4f6):
        key = s.THIRD,q
        groups = c.step_third.requirements(plain,table,key,split,clock=any_tx.SHORT,verify=verify)
        assert not groups['flag']
    dms = c.step_third.requirements(plain,table,(s.THIRD,0x93aa),split,verify=verify)
    assert not dms['revoked'] and set(dms)=={'zero','marked','revoked'}
    checks = {}
    if name=='broad':
        checks = fault.qualify(case,split,caps,verify=verify)
        assert all(not checks[hex(q)]['flag'] for q in fault.IN)
    return checks


def qualify(args):
    record,split,caps,model,warm = args
    name,tx,first = record[0][:3]
    assert model['model']==warm['model']==[name,tx,first] and first==1
    result = dict(model=model['model'])
    for case,label in zip(record,p.e.pending.LABELS,strict=True):
        assert case[:3]==(name,tx,first)
        faults = general(case,split,caps)
        data = warm[label]
        old = {(int(a,16),int(b,16)):n for a,b,n,_ in model[label]['timerBounds']['byPair']}
        for a,b,n,value in data['changes']:
            key = int(a,16),int(b,16)
            assert old[key]==n
            old[key] = value
        assert data['open']==[sum(bool(n) for n in old.values()),sum(old.values())]
        retained = {k for k in c.SITES if old[k]}
        assert retained=={(s.STEP,0xe436),r.KEY}|{
            (s.THIRD,q) for q in (*CANDIDATES,0xe436,0x93aa)}|(
                {(s.THIRD,0xf08a),(s.THIRD,0x2b4f6)} if faults else set())
        if faults:
            for q in fault.IN:
                key = s.THIRD,q
                assert faults[hex(q)]['long']==old[key]
                retained.add(key)
        def counts(keys):
            return [data['open'][0]-len(keys),data['open'][1]-sum(old[k] for k in keys)]
        keep = {(s.THIRD,q) for q in CANDIDATES}
        assert all(old[k]==10196 for k in keep)
        result[label] = dict(prior=data['open'],ageAndCapacity=counts(retained-keep),
                             plusClear=counts(retained),faults=faults)
    return result


def sources():
    return {n+'.py':p.run.digest(HERE/(n+'.py')) for n in ('step_date','step_third_fault','step_motion')}


def compute(*paths,jobs=4,refresh=False):
    scripts = sources()
    raw = d.accept(*paths,jobs=jobs,refresh=refresh)
    warm = d.checked(raw,e.sources())
    data = r.accept.checked(r.accept.accept(*paths,jobs=jobs),p.sources())
    (cases,split,caps),prior = p.resume.prepare(*paths,jobs=jobs)
    assert prior['checkpoint']==p.e.pending.DIGEST
    models = {tuple(m['model']):m for m in data['models']}
    tasks = [(cases[k],split,caps,models[k],m) for m in warm['models'] if (k:=tuple(m['model']))]
    assert len(tasks)==4
    if jobs==1:
        row = linked(paths[0],paths[2])
        rows = list(map(qualify,tasks))
    else:
        with ProcessPoolExecutor(min(jobs,len(tasks)+1)) as pool:
            graph = pool.submit(linked,paths[0],paths[2])
            rows = list(pool.map(qualify,tasks))
            row = graph.result()
    if scripts!=sources() or raw!=d.accept(*paths,jobs=jobs):
        raise ValueError('Different inputs or checks after run')
    for m in rows:
        print('STEP_MOTION',m['model'],m['regular']['ageAndCapacity'],m['regular']['plusClear'])
    output = dict(scripts=scripts,parent=d.RESULT,models=rows,linked=row,limits=limits(),
                  conditional=True,firstGapOnly=True,firstReady=False,independentChecks=True,
                  physicalAcceptance=False,runHistory=False,releaseProof=False)
    encoded = p.cache.encode(output)+b'\n'
    print('STEP_ACTIVE',sha256(encoded).hexdigest(),'releaseProof=False')
    return encoded


if __name__=='__main__':
    p.e.main(compute)
