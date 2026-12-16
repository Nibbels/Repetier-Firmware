"""Run from a fresh output directory with verified Canonical #2929, attempt 2."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
CASES = ('pair','partial-up','slope','flat','slope64','flat64')


def common(row):
    rx = row['actualRx']
    p = row['actualPeripherals']['actualPoweredLease']
    edge, = p['actualOutputEdges']
    assert edge['high'] and p['finalDuty'] == 255 and p['minimumObservedLeaseLeftTicks'] > 4
    assert rx['offeredFrames'] == rx['udrReads'] == rx['softwareRingConsumedBytes']
    assert not rx['dorEvents'] and not rx['lostByteIds'] and not rx['firmwareLossFlags']
    cert = rx['fifo2Certificate']
    assert cert['sufficient'] and cert['minimumObservedPairSlackCycles'] > 0
    replaced = 0
    for d in p['deadlineWrites']:
        ticket = d['ticket']
        assert ticket['stamp'] == d['sampleStamp']
        if 'replacement' in ticket:
            assert ticket['consumedState'] & 31 == 7 and ticket['replacement'] != d['sampleStamp']
            assert ticket['cycle'] < ticket['replacedAt'] < ticket['consumeCycle'] < d['cycle']
            replaced += 1
    return dict(adcReplacement=replaced, rx=rx['offeredFrames'], slack=cert['minimumObservedPairSlackCycles'],
                grants=len(p['grants']), lease=p['minimumObservedLeaseLeftTicks'])


def keys(row, case):
    out = common(row)
    mesh = row['actualMeshLiveService']
    pair = case == 'pair'
    change = mesh['continuousPair' if pair else 'activeCmp']
    pulse = change['physicalZPulses']
    assert change['initialTarget'] == (173 if pair else 163)
    assert change['finalTarget'] == (173 if pair else 156)
    assert [p['sign'] for p in pulse] == ([1]*6+[-1]*6 if pair else [-1]*7)
    assert mesh['poweredLease']['actualOutputEdges'][0]['cycle'] < pulse[0]['rise']
    assert [t['value'] for t in mesh['readback']['received']] == mesh['program']['data']
    assert row['completedSlots'] == 720 and row['segments'] == [[240,240,1,1310]]*3
    assert row['advance'] and row['finalPending'] == 0 and not row['nominalRetryCount']
    assert row['physicalRises'] >= 720 and (row['physicalRises']-720)%2 == 0
    assert row['signedEpochTrace']['maximumObservedLead'] > 0
    assert len(row['actualCommands']['executions']) == 20 and row['actualDms']['publications']
    assert out['rx'] == 200 and out['grants'] == 2
    return dict(**out, Z=len(pulse), E=row['physicalRises'], peak=row['maximumAtomicPending'],
                oldest=row['maximumOutstandingAgeCycles'], direction=row['minimumObservedDirectionSetupCycles'],
                zGap=row['cmpMinimumRiseGap'])


def stream(row, case):
    out = common(row)
    n = 64 if case.endswith('64') else 32
    # Pin the four observed ADC replacements. Require each occurrence on
    # its actual image and phase, including the reserved sample identity.
    replace = row['board'] in ('RF2000','RF2000-X44') and case in ('flat','slope64')
    assert out['adcReplacement'] == int(replace)
    assert out['rx'] == n*18 and out['grants'] == (7 if n == 64 else 5)
    assert len(row['actualCommands']['executions']) == n
    plan, e, shape, host = (row[k] for k in ('actualPlanner','extrusion','slope','hostCredit'))
    assert len(host['acknowledgements']) == n and host['peakReservedBytes'] <= 127
    assert len(plan['publications']) == n and plan['signedNominalXYZ'] == [688,0,0]
    assert all(r['count'] > 0 for r in plan['countEvents'][:-1]) and plan['countEvents'][-1]['count'] == 0
    assert e['nominalSteps'] == e['signedPhysicalSteps'] == 112 == sum(p['sign'] for p in e['pulses'])
    assert e['finalLead'] == e['finalPending'] == 0
    lead = peak = 0
    for p in e['publications']:
        if p['kind'] == 'lead':
            lead += p['delta']
            peak = max(peak, abs(lead))
    assert lead == 0 and peak > 0
    zp = shape['pulses']
    assert shape['initialTarget'] == 173
    assert plan['signedPhysicalXYZ'] == [688, 0, sum(p['sign'] for p in zp)]
    heat = row['actualPeripherals']['actualPoweredLease']['actualOutputEdges'][0]['cycle']
    overlap = sum(max(heat,e['pulses'][0]['cycle']) < p['rise'] <
                  min(e['pulses'][-1]['cycle'],host['commands'][-1]['lastFrameComplete']) for p in zp)
    if case.startswith('flat'):
        assert not zp and shape['finalTarget'] == 173
    else:
        assert shape['finalTarget'] == 168 and [p['sign'] for p in zp] == [-1]*9+[1]*4
        if n == 64:
            assert overlap == 2 and plan['coverage']['sawWrap']
    return dict(**out, Z=len(zp), overlap=overlap, E=len(e['pulses']),
                reverse=sum(p['sign']<0 for p in e['pulses']), peak=e['maximumObservedPending'],
                lead=peak, queue=plan['coverage']['maximumCount'], wrap=plan['coverage']['sawWrap'],
                bytesPerSecondToAck=round(row['actualCreditPacedBytesPerSecondThroughLastAck']))


def compare(path):
    def read(b, c):
        return json.loads((path/(b+'.'+c+'.json')).read_bytes())
    for board in BOARDS:
        for case in CASES:
            rows = read(board, case)
            assert rows
            for row in rows:
                check = keys if case in CASES[:2] else stream
                print(board, case, json.dumps(check(row,case),sort_keys=True), flush=True)
        for suffix in ('','64'):
            for ref in read(board,'flat'+suffix):
                for actual in read(board,'slope'+suffix):
                    assert actual['inputFrameSha256'] == ref['inputFrameSha256']
                    get = lambda r:[(s['generation'],s['nominal']) for s in r['actualPlanner']['generations']]
                    assert get(actual) == get(ref)
                    signs = lambda r:[p['sign'] for p in r['extrusion']['pulses']]
                    assert signs(actual) == signs(ref)
                    assert actual['extrusion']['maximumObservedPending'] == ref['extrusion']['maximumObservedPending']


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    archive, evidence, output = map(Path, sys.argv[1:4])
    if len(sys.argv) > 4:
        assert len(sys.argv) == 5 and sys.argv[4] in BOARDS
        BOARDS = (sys.argv[4],)
    assert sha256(archive.read_bytes()).hexdigest() == '85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d'
    with ZipFile(archive) as z:
        assert json.loads(z.read('summary.json'))['sha'] == '5d4b3a188efc128fde2696e277eb536787b5f308'
        assert (evidence/'summary.json').read_bytes() == z.read('summary.json')
    output.mkdir()
    def run(pair):
        board, case = pair
        driver = 'active_load.py' if case in CASES[:2] else 'slope_load.py'
        subprocess.run([sys.executable,'-B',ROOT/driver,evidence,archive,board,case,
                        output/(board+'.'+case+'.json')],check=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(run, [(b,c) for c in CASES for b in BOARDS]))
    compare(output)
