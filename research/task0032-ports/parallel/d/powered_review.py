"""Run A's 40a98a21 M112 and sticky-FE observers on the original #3003 image."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from parallel.d import powered_cut as original

PIN = '6df2beba0f885045cb0f5d33af7d6c508cdb508d60d4319b0ea62ec3ed6b0769'


def admission(mesh,state,mode):
    with redirect_stdout(StringIO()):
        rows = mesh.replay_fault_case(*state,mode,'early',True)
    result = []
    for row in rows:
        key = 'storageAtAdmission' if mode=='M112' else 'storageAtTerminal'
        m = row[key]
        ms,rem = divmod(row['faultWireStart'],16000)
        assert not rem and row['noDOR'] and not row['controlReadTies']
        assert row['poweredAdmission']['heaterPinHighAtEndpoint']
        assert m['requiredPending']==(ms==106) and m['unchangedRam']
        assert m['programPending']==(row['endpointCycle']<m['readyCycle'])
        assert m['committedImageVerified']!=m['completedCopyVerified']
        assert m['programPending']==m['completedCopyVerified']
        if mode=='M112':
            assert row['endpointPc']=='0x70a0' and m['readyCycle']==1722431
            assert row['endpointCycle']=={106:1708114,107:1724239}[ms]
            assert m['programPending']==(ms==106)
            assert all(b['status']==0 for b in row['actualRxReads'])
        else:
            assert row['stickyStore']['value']==16
            assert row['actualRxReads'][-1]['status']==16
        result.append(dict(ms=ms,entry=row['endpointCycle'],ready=m['readyCycle'],
                           pending=m['programPending'],fromWire=row['wireCompleteToAdmissionCycles'],
                           leftTicks=row['poweredAdmission']['minimumObservedLeaseLeftTicks']))
    assert [r['ms'] for r in result]==[106,107]
    return result


def check(source,archive):
    if not __debug__ or sha256(Path(archive).read_bytes()).hexdigest()!=original.recheck.PINS[0]:
        raise ValueError('enable assertions and use #3003')
    with TemporaryDirectory() as folder, patch.object(original,'PIN',PIN):
        _,state = original.inputs(Path(source).resolve(),Path(archive).resolve(),Path(folder))
        import mesh_fault_linked as mesh
        return dict(m112=admission(mesh,state,'M112'),sticky=admission(mesh,state,'sticky-FE'),
                    runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
