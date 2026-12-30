"""One conditional regression run for the two X44 inner-X direct masks."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PLAIN = {'first','grid','images','pair'}
# Last complete stdout lines, including any report label and the LF.
# "settled" already calls wait_activereturn.run on the linked image.
PINS = {
    'settled':'5198dc223715c731c433e182f30834cb133c6b058f26a841bedbfc0af2db5a99',
    'direct':'c6bb2f670be6d56d1ecd664d63add9e4d152c398c6f4e4899c78c782ac35eeab',
    'first':'32d59607965e66d568825996c519c24a192dff99500cc50954c9a6ffbccd7de2',
    'images':'c4977bf3ccf02a8b5fae932810edb9eecfd642d56024cd6dfd68e9a78ebdf51a',
    'settings':'f5677246483fffdc5fc8dcf23fb34bc3aab1847ac8feb85e47421aba9168eefa',
    'lease':'530a424dff5ea4cefc08a9e415327c2a1b2a290fdb30deeee899252567e419fc',
    'bridge':'b36dca6fc3e669aae256261773bf6f91921e7ed30b94a84fc09bd36ca3e94101',
    'loss':'106fb2e7179db65540dfdbfaa7c7e6575f1b4d76547a026175beb74fc9fcd579',
    'replay':'45822d8532be7f71d7897196dec8f5d8bc146e1fdd5d72270489a49510373b4d',
    'block':'491596fbf933cfe3479b238e8331781d5fe3f695d697ed4abdaa275051b5488f',
    'poll':'f9798d9cad737dff228ceffe2161773c3f62a1d135be1d2d5a736fb6f0150a92',
    'gap_tx':'faed4fa9d9e1f04a14a10f2c99b352ba24f31293423a807642be8d175a9bfae8',
    'partial':'a18a7665398cd316ba05d005efad6f2ab98e390ada522f9dba2e480a84c312b5',
    'stamp':'d3c331f64de8a7f5479c7a1581ea977023e8c3c2bdb8a3567ddc35633d7caf21',
    'clock':'7426749106bb4fadfce56e427e2c8d963a7387bf83fe4fe671832971f17de69e',
    'after':'34390dadd058fe82e0f98bd6ff78672404001f9b24b480c29fed0a2c06ee64f1',
    'grid':'e528bb3bebb78a2858228e8564db9e95ed356084825eda2f611dbc9ed06deb49',
    'pair':'900dec6764f1454d1acb0411d13cce890e8094a1da459f7d6006fead46324800',
}


def accept(name,line):
    if (name not in PINS or type(line) is not bytes or not line.endswith(b'\n')
            or sha256(line).hexdigest()!=PINS[name]):
        raise ValueError(f'Unexpected report for {name}')
    if name not in PLAIN:
        label,line = line.split(b' ',1)
        if label!=('WAIT_ACTIVE'+name.upper()).encode():
            raise ValueError('Wrong report label')
    data = json.loads(line)
    # The loss report includes observations of exactly four saved
    # histories. It makes no claim of general reachability.
    if name=='loss' and ([r[0] for r in data['simulated']]!=[0,200,275,500] or 'runHistory' in data):
        raise ValueError('Different history set')
    if (data.get('conditional') is not True or data.get('physicalAcceptance') is not False
            or data.get('releaseProof') is not False or (name!='loss' and data.get('runHistory') is not False)
            or data.get('unconditionalPairReduction')!=0):
        raise ValueError('Scope changed')
    return data


def inputs(root,images,traces,sketch):
    if len(images)!=4:
        raise ValueError('Expected #2995, #1431, #3000, #1436')
    base = [root,images[0]]
    args = {k:base for k in PINS if k!='pair'}
    for k in ('direct','poll','replay'):
        args[k] = base+[sketch]
    args.update(first=[root,*images,'--jobs','1'],images=list(images),grid=[],loss=base+[traces])
    return args


def summarize(rows):
    if rows.keys()!=PINS.keys():
        raise ValueError('Incomplete report set')
    data = {n:accept(n,line) for n,line in rows.items()}
    joined = data['pair']
    assert all(v.get('archive',joined['archive'])==joined['archive'] for v in data.values())
    assert data['images']['builds']==data['first']['images']==[2995,1431,3000,1436]
    assert data['settled']['phases']==joined['commonPhases']==10196
    assert data['gap_tx']['own']['toSecond']==data['clock']['passToSecond']==779
    assert data['poll']['noExtraIntervals']==2 and data['clock']['progress'][0]['ageMs']==804
    assert data['loss']['window']==5 and data['replay']['reference']['visits'][-1]==data['loss']['wire']
    assert data['after']['local']['extra']==data['bridge']['bridge']['extra']==114
    assert data['partial']['profile']==data['stamp']['reader']
    wait = data['stamp']['rows']['wide'][-1]
    assert wait['toHead']<=data['partial']['sizes']['22']['firstEnd'] and wait['ms']==52
    return dict(partialMs=wait['ms'],reports=len(rows),digests=sha256(json.dumps(PINS,sort_keys=True).encode()).hexdigest(),
                archive=joined['archive'],localImages=data['first']['images'],
                settledReads={k:v['read'] for k,v in data['settled']['settled'].items()},
                v2Direct={k:dict(timer=v['timer'],read=v['firstRead']) for k,v in joined['rows'].items()},
                conditional=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


def run(root,images,traces,sketch,jobs):
    if not __debug__ or type(jobs) is not int or not 1<=jobs<=4:
        raise ValueError('Use active assertions and one to four jobs')
    path = inputs(root,images,traces,sketch)
    def execute(name):
        cmd = [sys.executable,'-B',HERE/f'wait_active{name}.py',*path[name]]
        res = subprocess.run(cmd,stdout=subprocess.PIPE,check=True)
        line = res.stdout.splitlines(keepends=True)[-1] if res.stdout else b''
        accept(name,line)
        print(name,'OK',file=sys.stderr,flush=True)
        return name,line
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows = dict(pool.map(execute,path))
    sys.path.insert(0,str(HERE.parent))
    from joint import wait_activepair as pair
    result = pair.check(rows['direct'],rows['lease'])
    rows['pair'] = (json.dumps(result,sort_keys=True)+'\n').encode()
    return summarize(rows)


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('traces',type=Path)
    p.add_argument('images',nargs=4,type=Path)
    p.add_argument('--sketch',type=Path)
    p.add_argument('--jobs',type=int,default=2)
    a = p.parse_args()
    print(json.dumps(run(a.source,a.images,a.traces,a.sketch or a.source,a.jobs),sort_keys=True))
