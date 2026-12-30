"""Combine the direct-mask reports with the conditional #2995 first-fault checks."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LABELED = {'ascii_host','home','parse','ack','credit','amort','size'}
PINS = {
    'ascii_host':'71c0c96995a9d76ed23ff2307471cfb2469f4d1a5048dc2df58b87f6b021388d',
    'ascii':'f950fd60fe2864179d88f6d80debebb8eb8d5c8cbb9e6f166b3c94593416ede2',
    'proof':'524cedde5bc2e5c4330c974169d44e119a8df06e195241803c3123a97183da11',
    'budget':'f7e137519937164f53c6fc5f652bba197e11e0a5dade00c5f0e08c4ea6d4a10b',
    'home':'57b54be643e6c231a29e25f0b357dcfd133acdb328944b6a64a561254d1f2634',
    'parse':'3600656a26dee62fb4da8ac8e9c8ade3bd0c466a699f6110f3ffd0c6a6661c51',
    'ack':'88058dbfba8af09102d4dc5134399ae47797140a365b33067a2b457d5b2bcf49',
    'charge':'269788d5c4dcade2373f2db19077d3c12067c458ca6eb8c5a9e0dfa5cf1f0b68',
    'credit':'2b3d6c1597590fd4bad5db94b4dd92d510f2d62fbfca5ae9dc2296caf0ad4e0b',
    'quota':'fb43619bb5ea7619bacf0fe644efd8f479c3f7eee376e74f221fe264f7c1eae4',
    'sample':'d31ac96a806f6a1dc0af21dd54352446e8467134bd7a110d5e6f439ef8e2bdb9',
    'head':'9c10f1a66ddd1ae20acd984c147189a51c9355bddfe79f2bd8f8d8a7ff9255df',
    'amort':'4e3b5f9ded14d77259c26902790e15ac58aad7469c4aee1e1a2737105e036dcb',
    'end':'c9ce9ad675647e856758eef19c0d9284918b09ee2ae44a20364b5b6b78216380',
    'size':'75155df545ecd76a124e7078f324b9dc282c385e175b20e27b5867ed347f923c',
    'ring':'e176d5b5466923928f2a6d78faa2b456a10656249997ef1f41bd1cb16f6be5c7',
}


def accept(name,line):
    if (name not in PINS or type(line) is not bytes or not line.endswith(b'\n')
            or sha256(line).hexdigest()!=PINS[name]):
        raise ValueError(f'Unexpected report for {name}')
    if name in LABELED:
        label,line = line.split(b' ',1)
        if label!=('WAIT_ACTIVE'+name.upper()).encode():
            raise ValueError('Wrong label')
    row = json.loads(line)
    if name=='ascii_host':
        if row.get('serverProof') is not False or row.get('runs')!=4 or 'runHistory' in row:
            raise ValueError('Different host scope')
    elif row.get('runHistory') is not False:
        raise ValueError('Different history scope')
    if (row.get('physicalAcceptance') is not False
            or row.get('releaseProof',False) is not False or row.get('unconditionalPairReduction',0)!=0
            or (name not in ('sample','budget') and row.get('conditional') is not True)):
        raise ValueError('Different evidence scope')
    return row


def join(rows):
    if not __debug__ or rows.keys()!=PINS.keys():
        raise ValueError('Need all reports and active assertions')
    data = {n:accept(n,line) for n,line in rows.items()}
    prior = data['proof']
    assert prior['reports']==18 and prior['localImages']==[2995,1431,3000,1436]
    assert all(v.get('archive',prior['archive'])==prior['archive'] for v in data.values())
    assert prior['v2Direct']['allD']==dict(timer=1247,read=1279)
    ack,credit,parse = (data[k] for k in ('ack','credit','parse'))
    assert ack['pair']==credit['pair']==parse['pair']==['0xe802','0x27812']
    assert ack['caller']=='0x711a' and ack['traffic']['otherBytes']==0
    assert parse['packets']==credit['host']['acks']==credit['host']['credits']+5==259
    assert parse['nonfinal']+parse['final']==19911 and parse['profileBytes']==5666
    host,pre = data['ascii_host']['host'],data['ascii']
    assert host['ackRequired'] is False and host['firstGap']==250641
    assert host['asciiBytes']==sum(pre['lengths'])==68 and host['n14']==pre['pending']==12
    assert host['peak']==pre['pending']+pre['queued']==122
    assert pre['queued']==credit['rxPeak']==host['granted']*22==110 and credit['rxPeak']+68<255
    assert pre['x']=='0x41166667' and pre['samples']==1536 and pre['nonfinal']==60
    assert pre['times']['ms']==[6,8]
    home,charge,quota = (data[k] for k in ('home','charge','quota'))
    assert home['fifo']['home']==1 and home['extraBeforeOpenZ']==0
    assert quota['base']==[1,2,2,4] and quota['period']==[2470,4096,16384,640]
    assert quota['perSlot']==[231,839,85,82] and quota['extraA']=='0x2ee72'
    assert charge['rate']==226 and charge['windows']['98'][-1][-1][1]==96
    for limit in (98,700,1800):
        assert charge['windows'][str(limit)][-1][-1][1]<limit
    size,work,head,end,ring = (data[k] for k in ('size','amort','head','end','ring'))
    assert sorted(map(int,size['sizes']))==work['xSizes']==[30,31,1402]
    assert sum(size['sizes'].values())==size['prepared']['packets']==parse['packets']-3
    assert work['minimum']>=head['minTimer'] and size['minRate']>=20
    assert work['charged393']==2186687 and head['rows'][-1]['calls']==393
    assert max(ring['limits'])==294 and ring['fixed']==head['rows'][-1]['fixed']
    assert ring['timer']==6619*294+3780*80+781*81
    assert end['limit']['afterEnd']==ring['afterEnd']==47523
    assert pre['times']['ticks']==[10000+640*(n-1)+ring['afterEnd'] for n in (4,64)]
    assert end['profile'][:2]==ring['profile'][:2]
    for row in ring['profile']+end['profile']:
        assert row['ageTicks']==row['firstBy']+21*640+ring['afterEnd']<194*16384
        k = 2+row['ageTicks']//16384
        assert row['ms']==k+(124+3*k)//125
    ms = dict(progress=home['progress']['ageMs'],ack=ack['ageMs']['8'],
              partial=max(r['ms'] for r in ring['profile']),
              positiveRoots=max(r['ms'] for r in end['profile']))
    assert ms==dict(progress=804,ack=1803,partial=198,positiveRoots=188)
    # These are controls, never a premise for a structural exclusion.
    budget,sample = data['budget'],data['sample']['observed']
    assert budget['globalTimer1Model'] is False
    assert budget['observed'].keys()==sample.keys()=={'0','200','275','500'}
    peak = max(v['17']['peak'] for v in budget['observed'].values())
    assert peak==4349 and all(v['fg']['queued']==0 for v in sample.values())
    obs = {k:sum(v['steps'][k] for v in sample.values()) for k in
           ('count','early','armedEarly','nonzero','won')}
    assert obs==dict(count=25720,early=326,armedEarly=24,nonzero=19756,won=8)
    return dict(archive=prior['archive'],reports=prior['reports']+len(rows)-1,
                digests=sha256(json.dumps(PINS,sort_keys=True).encode()).hexdigest(),
                pair=ack['pair'],caller=ack['caller'],ageMs=ms,host='Stream',v2Peak=credit['rxPeak'],
                asciiSlices=pre['samples'],n14AckRequired=host['ackRequired'],handoffPeak=host['peak'],
                observed=obs,conditional=True,runHistory=False,unconditionalPairReduction=0,
                earlierRxLossExcluded=False,realServer=False,physicalAcceptance=False,releaseProof=False)


def inputs(root,archive,traces,sketch):
    base = [root,archive]
    paths = {n:base for n in PINS if n!='proof'}
    paths.update(ascii_host=[traces],budget=[traces],sample=['check',traces])
    for n in ('home','ack','credit','amort','size','ring'):
        paths[n] = base+[sketch]
    return paths


def run(root,archive,traces,sketch,prior,jobs):
    if not __debug__ or type(jobs) is not int or not 1<=jobs<=4:
        raise ValueError('Use active assertions and one to four jobs')
    rows = dict(proof=prior.read_bytes())
    accept('proof',rows['proof'])
    paths = inputs(root,archive,traces,sketch)
    def execute(name):
        cmd = [sys.executable,'-B',HERE/f'wait_active{name}.py',*paths[name]]
        res = subprocess.run(cmd,stdout=subprocess.PIPE,check=True)
        line = res.stdout.splitlines(keepends=True)[-1] if res.stdout else b''
        accept(name,line)
        print(name,'OK',file=sys.stderr,flush=True)
        return name,line
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows.update(pool.map(execute,paths))
    return join(rows)


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    for arg in ('source','archive','traces','prior'):
        p.add_argument(arg,type=Path)
    p.add_argument('--sketch',type=Path)
    p.add_argument('--jobs',type=int,default=2)
    a = p.parse_args()
    print(json.dumps(run(a.source,a.archive,a.traces,a.sketch or a.source,a.prior,a.jobs),sort_keys=True))
