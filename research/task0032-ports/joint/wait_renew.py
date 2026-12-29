"""One regression command for the new E bookings and the empty X44 queue."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_grant_pair as pair, wait_density as density

PINS = dict(
    owners='4524159bec0e6265f89322d331a883401366a4100725cac2d01c47abb273d2b4',
    writers='33a6f2ac7bf9618a754c836c4c408342abf6fbcb99f4512cf56770abfb19ed26',
    vacant='ad40140783e37706e7f8da62bf0adde5955a24676e43e3fa4772dad5d231c22d',
    crossing='2883d5b98a8f46091cda0bd260476dfc8446d19d7877841b03cfcb114c0be713',
    activation='82599dcb3a16d3e957ae4d2605109d92ccc6a10fe6ec30d91c7326c8165f5fd0',
    lastbook='11655603d271c70b2c0843e2f5193a8396e4f3d7355d997de80a16d4ed232a55',
    singleline='bf21a0e5cf162bc2baafe2849bc617ef24ec46fb834132c5c489122e87f62190',
    relax='5b6ab114bce717ee49099e8dd65433b66344411b13bafa500e9ad067c49c3215',
    density='7d04cd06645cdffdbdd36b4001dffb3e792fe9430965ca809d5eb584b63dacf5',
    below='4728a94a5d09b72680104929280cae2fe6f4f238eb749f20655942ef17a77545',
    compare='83d114089cde00ef4868df876e3dbf258adcf03790e7219b3daf2f6990818828',
    outlay='7916443a1ad8764442a3fc37019840fc20b3715497054ffbba96c4b8cc77abfe',
    age='517a453b8cd8c55cae82bf74fce27bc78f1ebb6ac7b0915eacf0c478b5c38cdb',
    align='e5e7b96faeb63c5c482c433101cf72ba8aa23ac8742472035ccc058d9e2f47a0',
    publish='71a5853de0799814cf800b0e16d28ae883fb7e7521feaf0dfbec82b312635652',
    bed='18bb42b8f708404fcc07eb6a88d2036da9177dd4f9dbbf257d9d18dcebb1446b',
    hotonly='42fb6887d9043ab4f364be67929f174916eb00b9ca3f021ac62df21ac9888c7e')
HERE = Path(__file__).resolve().parent


def read(name,raw):
    pin = density.PINS['finish'] if name=='finish' else PINS[name]
    if sha256(raw).hexdigest()!=pin:
        raise ValueError(f'Unexpected report for {name}, expected SHA-256 {pin}')
    row = json.loads(raw)
    assert all(row[k] is value for k,value in density.STATUS.items())
    if name!='writers':
        assert row['builds']==list(pair.ORDER)
    return row


def args(name,source,images,finish,folder):
    if name not in PINS or len(images)!=4:
        raise ValueError('Need a known check and four images')
    path = HERE/f'wait_{name}.py'
    if name=='writers':
        return [path,source]
    if name=='density':
        return [path,source,folder/'lastbook.json',finish,'--host','--extended',*images]
    return [path,source,*images]+(['--graph'] if name=='lastbook' else [])


def collect(name,command,folder,*,fresh=False):
    """Reuse only a byte-exact result. Never replace a differing file."""
    path = folder/(name+'.json')
    cached = path.is_file()
    if cached:
        old = read(name,path.read_bytes())
        if not fresh:
            print('verified',name,file=sys.stderr,flush=True)
            return old
    print('running',name,file=sys.stderr,flush=True)
    raw = subprocess.check_output([sys.executable,'-B',*command])
    data = read(name,raw)
    if not cached:
        with path.open('xb') as f:
            f.write(raw)
    return data


def join(rows,finish):
    assert set(rows)==set(PINS)
    assert density.PINS==rows['density']['inputs'] and density.PINS['lastbook']==PINS['lastbook']
    assert finish['excludedUnderConditions']==rows['density']['excludedUnderConditions']==3
    assert all(rows[name]['source']==rows['writers']['source']
               for name in ('activation','singleline','age','publish'))
    assert rows['lastbook']['graphRechecked'] and rows['density']['unconditionalPairReduction']==0
    assert all(rows[k]['fifthStartObserved'] and not rows[k]['fifthComplete']
               for k in ('crossing','below','compare','align','bed'))
    original,changed = rows['compare']['perImage'],rows['align']['perImage']
    old = rows['crossing']['bounds']
    assert [old[f'{d}/0']['losses'] for d in (321,322)]==[0,22]
    band = {int(k) for k,n in original['lost'].items() if n}
    assert band==set(range(184,201))==set(map(int,changed['codes']))
    assert all(original['lost'][str(k)]*40==22*original['groups'][str(k)] for k in band)
    age = rows['age']
    assert set(map(int,age['codes']['-4352']))==band
    stage = {p:age['perImage']['rows'][p+'0'][1] for p in ('five','one','four','reset')}
    assert {str(15-n) for n in (1,4,5)}==set(changed['groups'])
    assert [stage[p]['age17'] for p in ('five','four','one','reset')]==[36007,38994,48012,51017]
    assert stage['four']['flag']==(191+1-213)*64
    last = rows['outlay']['cases']['wide']
    assert max(r['own'] for r in stage.values())==last['timer'][0]
    assert last['prefix']['latest']==-3090-last['entire']['margin']
    dual = rows['bed']['perImage']
    assert dual['lost']['base/321']==dual['lost']['edge/322']==0
    assert dual['lost']['base/322']*2==dual['groups']['base/322']==480
    pulse = rows['hotonly']['bounds']['368/593']['84']
    assert rows['vacant']['rx']['oneA']['forward']['modelFrom']==26 and pulse['modelFrom']==1
    counts = {k:rows[k]['perImage']['cases'] for k in ('below','crossing','compare','align','bed')}
    return dict(builds=list(pair.ORDER),reports=PINS,finish=density.PINS['finish'],
                continuousSlicesPerImage=counts,originalPhaseCodes=sorted(band),
                activeBedBaseLossesPer80=dual['lost']['base/322']//6,
                belowDistances=rows['below']['perImage']['distances'],
                idleWithBedOff=pulse,latestCR16=last['prefix']['latest'],
                resetShortfall=rows['publish']['proof']['463']['prefix']['missing'],
                unconditionalPairReduction=0,combinedJob=False,**density.STATUS)


def run(source,images,finish,cache,force):
    if not __debug__:
        raise ValueError('Active assertions required')
    source,finish = Path(source).resolve(),Path(finish).resolve()
    images = [Path(p).resolve() for p in images]
    previous = read('finish',finish.read_bytes())
    pair.bind(images)
    with TemporaryDirectory() as temp:
        folder = Path(cache).resolve() if cache else Path(temp)
        folder.mkdir(parents=True,exist_ok=True)
        rows = {}
        for name in PINS:
            cmd = args(name,source,images,finish,folder)
            rows[name] = collect(name,cmd,folder,fresh=name=='writers' or name in force)
        pair.bind(images)
        return join(rows,previous)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--finish',required=True,help='Exact wait_closure --finish report')
    parser.add_argument('--cache',help='Opt in to verified input reuse outside the repository')
    parser.add_argument('--rerun',action='append',choices=list(PINS),default=[])
    a = parser.parse_args()
    print(json.dumps(run(a.source,a.images,a.finish,a.cache,a.rerun),sort_keys=True))
