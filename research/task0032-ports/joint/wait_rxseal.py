"""X44 #2995. Combine the reduced foreground with both RX backlog positions."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PINS = {
    'arm':'1e5d09ee7d8cd8d85a15a2d1e379a8beb1c9f2f68e0feba306dc6f1b042f62fd',
    'tick':'c92762d4cb0f391525b8260d40f1229604dc6b612e3bdbfa05d906491db14c14',
    'grant':'70a1b3f0db038faaf50f4aff5a54044601eeafbdde997e8e03ce366ef95be6eb',
    'adc':'833eb2f6526b0bb93da83a4f433302f6fa5b74b93c08aa800921cf6f7d2f72ac',
    'null':'b4d2f322e4ab63932e4a3c950535ecef504d3fa4308fee4427697d1e80ba8da6',
}


def accept(key,line):
    label = ('WAIT_RX'+key.upper()+' ').encode()
    if key not in PINS or not line.startswith(label) or sha256(line).hexdigest()!=PINS[key]:
        raise ValueError(f'Unexpected {key} result')
    return json.loads(line[len(label):])


def summarize(rows):
    if (set(rows)!=set(PINS) or any(row.get('conditional') is not True
            or row.get('releaseProof',False) is not False for row in rows.values())):
        raise ValueError('Missing report or changed scope')
    arm,tick,grant,adc,zero = (rows[k] for k in PINS)
    assert tick['archive']==arm['archive'] and grant['build']==zero['build']==2995
    assert (tick['mark'],tick['end'])==(114628895,114638895+63*640+1279)
    assert tick['posted']==tick['consumed']==65 and tick['pending'] is tick['manage'] is False
    assert tick['additional']==0 and tick['maxCounter']<391
    assert grant['excluded']=='0xe438' and adc['requiresNoHeater'] is True
    assert arm['open'][1]==[57,58,59]
    assert zero['firstAt12']==adc['at57']==max(adc['at58'][:-1])==1279
    assert adc['at58NoResume']==1279 and adc['at58'][-1]>1279
    assert adc['paths']['beforeDue']+73<337
    assert max([adc['at59AtMostOne'],*adc['at59Both']])==1278
    first = arm['open'][0].copy()
    first.remove(12)
    assert len(first)==14
    empty = arm['elevenIfIdle'][0].copy()
    empty.remove(12)
    assert len(empty)==9 and set(empty)<set(first)
    return dict(build=2995,reports=len(rows),first=first,firstIfIdle=empty,second=[58],
                needsOldResume=True,needsDueCorrection=True,needsDisplacements=3,
                conditional=True,releaseProof=False,earlierRxLossExcluded=False,
                serverProof=False,physicalAcceptance=False)


def run(root,archive,firmware,traces,extra,jobs=1):
    if not __debug__ or type(jobs) is not int or not 1<=jobs<=5:
        raise ValueError('Use assertions and one to five jobs')
    common = root,archive
    args = dict(arm=(*common,firmware,traces),tick=(*common,traces,extra),
                grant=common,adc=common,null=(*common,traces))
    def one(name):
        script = HERE/f'wait_rx{name}.py'
        proc = subprocess.run([sys.executable,'-B',script,*args[name]],stdout=subprocess.PIPE,check=True)
        return accept(name,proc.stdout.splitlines(keepends=True)[-1])
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return summarize(dict(zip(args,pool.map(one,args),strict=True)))


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    for key in ('root','archive','firmware','traces','extra'):
        parser.add_argument(key,type=Path)
    parser.add_argument('--jobs',type=int,choices=range(1,6),default=1)
    print('WAIT_RXSEAL',json.dumps(run(**vars(parser.parse_args())),sort_keys=True))
