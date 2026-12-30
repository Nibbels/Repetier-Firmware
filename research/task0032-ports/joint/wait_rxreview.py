"""Cross-check the linked #2995 UART results and the two Arduino histories."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from joint import wait_rxlease as lease, wait_rxcarry as carry

PINS = {
    'history':'f4ce166f5825cc545ff3371a45bbc55c979df4ab31a9b54123c096999c5aa9b9',
    'start':'3126837ff38d1c3b059afe94c56042011670533a97e3ce9b9a40fb1c0344504c',
    'ascii':'f66fdf90f25ddceba8fbf70b0d67d3a0a70dab7cad0f41ab89cb99ad8e142fa6',
    'poll':'b326e8eafba3ff5a5506efc571dc12efe0034de15a73862b85e9566104526a3e',
    'front':'fc1b6f27c9f435eb4d4d6676b6d20314633549f9ef129237c213e3d8da5873b2',
    'warm':'4ba9b32a236157a8985bb72cb8ee50e310861c5fa0cb90211d4e745918eb10d8',
    'busy':'225af784660fc8f20b7154be7e3319f7a1f2386db1738164ae0edbc79f29fc01',
    'carry':'7f8fb185b06c8492b3216fe274f6b67209e17371d72a792dbb306c7b71aaa26b',
    'chain':'3530f144ab77593f096e9d7cc3e04323fa9409f7b5409e3b5752e81afb42eef2',
    'lease':'d59d1b159418d74942b6424f6542d2d19303192930422cac22a8478bf1fa17c2',
    'shift':'e5a76a7336a1b7edd18c0c8658c5bc7334086825d1888a1e05cf9a2a71dd4e48',
}


def label(name):
    return b'' if name in ('history','poll','chain') else ('WAIT_RX'+name.upper()+' ').encode()


def accept(name,line):
    if (name not in PINS or type(line) is not bytes or not line.startswith(label(name))
            or sha256(line).hexdigest()!=PINS[name]):
        raise ValueError(f'Unexpected {name} report')
    return json.loads(line[len(label(name)):])


def encode(name,result):
    return label(name)+(json.dumps(result,sort_keys=True)+'\n').encode()


def linked(root,archive,traces,firmware,jobs):
    if not __debug__ or not 1<=jobs<=5:
        raise ValueError('Use assertions and one to five jobs')
    common = root,archive,traces
    args = dict(start=common,poll=common,front=common,
                warm=(root,archive,firmware),ascii=(root,archive,firmware,traces))
    def one(name):
        script = HERE/f'wait_rx{name}.py'
        proc = subprocess.run([sys.executable,'-B',script,*args[name]],stdout=subprocess.PIPE,check=True)
        return accept(name,proc.stdout.splitlines(keepends=True)[-1])
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return dict(zip(args,pool.map(one,args),strict=True))


def summarize(rows):
    if set(rows)!=set(PINS) or any(row.get('releaseProof') is not False for row in rows.values()):
        raise ValueError('Incomplete or inconsistent proof set')
    base,start,ascii_block,poll,front,warm = (
        rows[key] for key in ('history','start','ascii','poll','front','warm'))
    assert base['reports']==33 and base['earlierRxLossExcluded'] is False
    assert {base['archive'],ascii_block['archive'],poll['archive'],warm['archive']}=={base['archive']}
    assert front['build']==poll['build']==2995
    assert start['runs']==ascii_block['observed']['runs']==poll['traces']==4
    assert start['bounds']['udr']==[1210,1047,1047,577]
    assert ascii_block['timer']['prefix']==warm['prefix']
    assert ascii_block['nominalSlots']==0 and ascii_block['warmRetireMax']==1
    assert poll['minimumGap']>poll['warm'] and poll['firstLateExcluded'] is False
    assert poll['candidates']==64
    reg = rows['busy']['regular']
    assert len(reg)==5 and all(not row['open'] for row in reg[2:])
    tight = rows['carry']['regular']
    for previous,new in zip(reg[:2],tight,strict=True):
        assert previous['length']==new['position']
        assert set(new['open']) < set(previous['open'])
    shift = rows['shift']
    chain,lease_rows = rows['chain']['runs'],rows['lease']['runs']
    assert [r['ms'] for r in chain]==[r['ms'] for r in lease_rows]==[0,200,275,500]
    assert all(r['all']['bytes']==5734 and r['ascii']['bytes']==poll['candidates']
               and r['all']['maxAge']==r['ascii']['maxAge']==shift['atZero'][0]
               and r['home']['maxAge']==max(start['observed']) for r in chain)
    assert shift['atZero'][0]==ascii_block['observed']['events'][-1]
    assert shift['bytes']==poll['candidates']*shift['shifts']==40960
    assert shift['maxAge']==shift['envelopeMax']==1280-shift['margin']
    return dict(reports=len(rows),historyReports=base['reports'],g28=start['bounds']['udr'],
                intervalsPerBuild=sum(row['all']['bytes'] for row in chain),
                referenceMax=shift['atZero'][0],guard2995=min(r['minGuard'] for r in lease_rows),
                shiftedReads=shift['bytes'],shiftPeak=shift['firstPeak'],
                conditionalOpen=[r['open'] for r in tight],conditional=True,
                earlierRxLossExcluded=False,releaseProof=False,physicalAcceptance=False,
                serverProof=False)


def join(data,history,traces,reference,current,extra,shift):
    if not __debug__ or set(data)!={'start','ascii','warm','front','poll'}:
        raise ValueError('Expected all linked reports with assertions enabled')
    rows = {k:accept(k,encode(k,row)) for k,row in data.items()}
    rows['history'] = accept('history',history.read_bytes())
    rows['shift'] = accept('shift',shift.read_bytes())
    rows['lease'] = accept('lease',encode('lease',lease.check(extra)))
    rows['chain'] = accept('chain',encode('chain',lease.chain.run(traces,reference,current)))
    rows['carry'] = accept('carry',encode('carry',carry.verify(rows['warm'])))
    rows['busy'] = accept('busy',encode('busy',carry.b.check()))
    return summarize(rows)


def main():
    parser = ArgumentParser(description=__doc__)
    for key in ('root','archive','traces','firmware','history','reference','current','extra','shift'):
        parser.add_argument(key,type=Path)
    parser.add_argument('--jobs',type=int,choices=range(1,6),default=1)
    a = parser.parse_args()
    data = linked(a.root,a.archive,a.traces,a.firmware,a.jobs)
    result = join(data,a.history,a.traces,a.reference,a.current,a.extra,a.shift)
    print('WAIT_RXREVIEW',json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
