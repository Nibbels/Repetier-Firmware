"""X44. Verify the eleven batch reports and five subsequent N17 checks."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import accept, wait_batch as batch

BATCH = '4095074ff0a8985f6c6ef1a8b85ed5cfbc0458cd564cec47dcf7cba9328fc194'
PINS = dict(
    creditflow='cfd1cdc14f89a8db6f8949293bef3dc095d25734355e34f0bfb460e230c3cf8e',
    dispatch='fa89782a3ee183c2dff4065bb4f224674d59c6e8b526baf0ceb8fb14e569c21c',
    fresh='ab52c7518b09f14e6971b2bb2459fc4a3ca9986a95beef66b91e047b9f757797',
    joined='4ee5eb770da5647b8556845e312ac4fccb5cccee281a61ed843a9ad6d88dc1f4',
    slowgrant='7d8beb3b0b3d8b05b1ec4efb43ed7a5414c9033a5309a1f63a6c799b6559bb20')


def read(name,raw):
    if name not in PINS or sha256(raw).hexdigest()!=PINS[name]:
        raise ValueError(f'Unrecognized report or SHA-256 for {name}')
    row = json.loads(raw)
    assert row['builds']==list(batch.pair.ORDER) and row['source']==batch.sense.DIGEST
    assert all(row[k] is v for k,v in batch.FLAGS.items())
    if name!='creditflow':
        assert row['unconditionalPairReduction']==0 and row['prepared'] is True
    if name in ('dispatch','fresh','joined'):
        assert row['progress']==accept.RESULT
    if name in ('fresh','joined'):
        assert row['dispatch']==PINS['dispatch']
    if name=='slowgrant':
        assert row['activation']==PINS['fresh']
    return row


def args(name,source,observer,progress,images,folder):
    if name not in PINS or len(images)!=4:
        raise ValueError('Need a known check and four images')
    extra = [observer] if name=='creditflow' else [progress]
    if name in ('fresh','joined','slowgrant'):
        extra.append(folder/'dispatch.json')
    if name=='slowgrant':
        extra.append(folder/'fresh.json')
    return [HERE/f'wait_{name}.py',source,*extra,*images]


def collect(name,cmd,folder,*,fresh=False):
    path = folder/(name+'.json')
    cached = path.is_file()
    if cached:
        previous = read(name,path.read_bytes())
        if not fresh:
            print('verified',name,file=sys.stderr,flush=True)
            return previous
    print('running',name,file=sys.stderr,flush=True)
    raw = subprocess.check_output([sys.executable,'-B',*cmd])
    data = read(name,raw)
    if not cached:
        with NamedTemporaryFile(dir=folder) as pending:
            pending.write(raw)
            pending.flush()
            try:
                path.hardlink_to(pending.name)
            except FileExistsError:
                read(name,path.read_bytes())
    return data


def join(base,preheat,rows):
    raw = (json.dumps(base,sort_keys=True)+'\n').encode()
    if sha256(raw).hexdigest()!=BATCH:
        raise ValueError('Different eleven-report batch')
    assert set(rows)==set(PINS) and base['reports']==batch.PINS
    flow,dispatch,fresh,joined,slow = [rows[k] for k in ('creditflow','dispatch','fresh','joined','slowgrant')]
    assert flow['xdrain']==base['reports']['xdrain']
    examples = flow['profile']['examples']
    plan = examples['planner']['initial']-examples['moving']['initial']
    assert plan==preheat['perImage']['rows']['direct']['minimum']==17378
    assert examples['standing']['cut']['complete']==22
    assert len(dispatch['groups'])==len(fresh['groups'])==24
    for g,h in zip(dispatch['groups'],fresh['groups'],strict=True):
        assert (g['model'],g['case'],g['enabled'])==(h['model'],h['case'],h['split'][0])
        assert all(total==x+y+z for total,x,y,z in zip(*h['split'],strict=True))
    traces = joined['perImage']
    assert set(map(int,traces['prices']))<=set(fresh['perImage']['prices'])
    assert traces['oldMatches']==0 and traces['cases']==sum(traces['prices'].values())
    assert fresh['clocks']['2000/1'][-1]['top']<slow['deadline']['top']<flow['last']
    assert slow['deadline']['top']+slow['deadline']['reserve']==flow['last']
    rest = {k:{cap:len(test['rest']) for cap,test in group.items()} for k,group in slow['groups'].items()}
    assert set(rest)=={'broad74','broad84','recent74','recent84'}
    assert all(r['231']==4 for r in rest.values())
    return dict(batch=BATCH,progress=accept.RESULT,reports=batch.PINS|PINS,builds=base['builds'],
                source=base['source'],planner=plan,standingThrough=examples['standing']['cut']['complete'],
                joinedCases=traces['cases'],nestedTx=sum(traces['nested'].values()),matches=traces['oldMatches'],
                extraReserve=slow['deadline']['reserve'],openUnderSlowGrant=rest,
                unconditionalPairReduction=0,combinedJob=False,**batch.FLAGS)


def run(source,observer,progress,images,cache=None,*,fresh=False):
    if not __debug__ or len(images)!=4:
        raise ValueError('Active assertions and four images required')
    source,observer,progress,*images = [Path(p).resolve() for p in (source,observer,progress,*images)]
    accept.checked(progress.read_bytes(),accept.p.sources())
    with TemporaryDirectory() as temp:
        folder = Path(cache or temp).resolve()
        base = batch.run(source,observer,images,folder,fresh=fresh)
        preheat = batch.read('preheat',(folder/'preheat.json').read_bytes())
        rows = {k:collect(k,args(k,source,observer,progress,images,folder),folder,fresh=fresh) for k in PINS}
        batch.bind(source,observer,images)
        accept.checked(progress.read_bytes(),accept.p.sources())
        return join(base,preheat,rows)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('observer')
    parser.add_argument('progress')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--cache',help='Reuse byte-exact reports outside the repository')
    parser.add_argument('--fresh',action='store_true',help='Rerun all sixteen checks')
    a = parser.parse_args()
    print(json.dumps(run(a.source,a.observer,a.progress,a.images,a.cache,fresh=a.fresh),sort_keys=True))
