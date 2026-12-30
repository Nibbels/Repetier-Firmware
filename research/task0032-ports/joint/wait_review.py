"""X44. Check linked bounds and four full histories together, keeping their scopes separate."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PINS = {
    'backlog': '4ac8ca5104f6ed7da8b4278306610ec69f0033f8a00df853f11d5eed31659fd8',
    'notices': 'fd89ef1e942a3635d301434d682b3413a0b68cc7d4fbf62b488670d20b3026c5',
    'latebytes': '6b438ae99df4b1b6c6c7eadd5fa341dcd863726bb40d2f8b9bcc55256b3cfb4b',
    'activepath': 'b842d0065e4fbf64d5df5888ee69648a3a67f1519b679e5fa0d40be2d1b12ad0',
    'activegap': 'ce6ee780d6209c3baa8f1b867723a41d312e971477565b824b3aec82d1bae846',
    'actual': '0414e63c457c562b90683152d3a6e0d31409484a4ccd1b2bb1906437816655ae',
    'grants': '990554fbf66dd35b720c8b8681b1b91a753ed5534af6f4c7bd6ba9c03705e9b0',
    'margins': 'a491d04ff0b7bbb0c8cc20657b38f324350591199279911ac728bbd1d6a47db5',
    'visits': 'fc5c021efe269aec4aceb822649dfa354e43f0e7cfd81444031baca2905a6b18',
    'clocks': '5bfe6b57a0b84be3eb34cead437fc48abbe9ef39bdfbcb4bb835b035e6ddf09f',
}
DELAYS = (0,200,275,500)


def verify(name,raw):
    if name not in PINS or sha256(raw).hexdigest()!=PINS[name]:
        raise ValueError('Different report for '+name)
    result = json.loads(raw)
    if result['physicalAcceptance'] is not False or result['releaseProof'] is not False:
        raise ValueError('Unexpected acceptance scope')
    return result


def launch(name,args,output=None):
    cmd = [sys.executable,'-B',HERE/f'wait_{name}.py',*args]
    raw = subprocess.check_output(cmd)
    data = verify(name,raw)
    if output is not None:
        output.write_bytes(raw)
    return data


def size(ranges):
    return sum(last-first+1 for _,first,last in ranges)


def history(ms,rows):
    actual,grants,margins,visits,clock = rows
    assert all(r['ms']==ms for r in rows[:-1])
    assert grants['visits']==grants['active']+grants['queued']+len(grants['empty'])
    assert visits['matched']==visits['active']+visits['empty']
    assert visits['armed']>=visits['nested']>=visits['writes']
    assert grants['wireMargin']>0 and grants['txMargin']>0
    assert clock['bounds']['adjacent']['ms']<=actual['wire']['adjacent']['msUpper']<=1000
    assert clock['bounds']['five']['ms']<=actual['wire']['five']['msUpper']<2000
    assert actual['peak']==len(actual['extra']['79'].encode())==18
    assert actual['busy'][:2]==[clock['busy']['firstByte'],clock['busy']['lastByte']]
    assert actual['first']<=11 and actual['maxDepth']<=63
    assert (margins['packets'],margins['bytes'])==(253,5534)
    if ms==0:
        assert not margins['late'] and not margins['empty'] and not margins['afterHead']
    return dict(pauseMs=ms,extra=actual['peak'],maxDataAge=clock['active']['maxIdle'],
                afterX=size(margins['late']),emptyBytes=size(margins['empty']),
                activeGrants=grants['active'],emptyGrants=len(grants['empty']),
                minWireGap=grants['wireMargin'],pairVisits=visits['matched'])


def join(reports):
    if set(reports)!=set(PINS):
        raise ValueError('Incomplete review')
    base = reports['backlog']
    for name in ('notices','latebytes','activepath','activegap'):
        r = reports[name]
        assert r['source']==base['source'] and r['builds']==base['builds']==[2995,1431,3000,1436]
        assert r['conditional'] and not r['runHistory']
    bounds = reports['latebytes']['bounds']['regular']
    assert reports['latebytes']['backlog']==PINS['backlog']
    assert bounds['lines']==base['bounds']['lines']==253
    assert reports['notices']['perImage']['processing']==18
    assert reports['margins']['actual']==PINS['actual']
    assert reports['actual']['binary']==reports['visits']['binary']==reports['grants']['binary']
    for name in ('actual','visits','grants','clocks','margins'):
        assert reports[name]['build']==2995
    paths,gap = reports['activepath'],reports['activegap']
    assert paths['progress']==gap['progress']==reports['visits']['progress']
    assert paths['groups'].keys()==gap['groups'].keys()
    for model,r in paths['groups'].items():
        dependency = gap['groups'][model]
        assert r['short']['covered'] and sum(x[0] for x in r['heater'])==dependency['pairs']
        assert r['heater'][-1][0]==dependency['priced']==9
    cases = [reports[n]['runs'] for n in ('actual','grants','margins','visits')]
    cases.append([reports['clocks']['cases'][str(ms)] for ms in DELAYS])
    histories = [history(ms,rows) for ms,*rows in zip(DELAYS,*cases,strict=True)]
    return dict(source=base['source'],builds=base['builds'],reports=PINS,
                conditional=dict(packets=bounds['lines'],minMargin=min(bounds['lowMargin'],bounds['deepMargin']),
                                 shortSensorPairs=gap['groups']['recent84']['pairs'],firstGapOnly=True),
                simulated2995=histories,unconditionalPairReduction=0,releaseProof=False,physicalAcceptance=False)


def run(source,observer,progress,images,cache,traces,fresh=False):
    if not __debug__ or len(images)!=4:
        raise ValueError('Need four images and active assertions')
    source,observer,progress,cache,traces,*images = [Path(p).resolve() for p in
                                                   (source,observer,progress,cache,traces,*images)]
    base = [source,observer,progress,*images,'--cache',cache]
    if fresh:
        base.append('--fresh')
    active = [source,progress,*images,'--cache',cache,'--jobs','2']
    with TemporaryDirectory() as work, ThreadPoolExecutor(3) as pool:
        # The backlog check creates and verifies the cache the linked checks consume.
        report = Path(work)/'backlog.json'
        tasks = {'backlog':pool.submit(launch,'backlog',base,report)}
        for name in ('actual','grants','margins','visits','clocks'):
            args = ['check',traces,progress] if name=='visits' else [traces]
            tasks[name] = pool.submit(launch,name,args)
        tasks['notices'] = pool.submit(launch,'notices',[source,*images])
        tasks['backlog'].result()
        tasks['latebytes'] = pool.submit(launch,'latebytes',[source,report])
        for name in ('activepath','activegap'):
            tasks[name] = pool.submit(launch,name,active)
        return join({name:job.result() for name,job in tasks.items()})


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    for key in ('source','observer','progress'):
        parser.add_argument(key)
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--cache',required=True)
    parser.add_argument('--traces',required=True)
    parser.add_argument('--fresh',action='store_true')
    print(json.dumps(run(**vars(parser.parse_args())),sort_keys=True))
