"""Reproduce the exact ADS overlap in Arduino 3003 or select a declared first bit."""
from hashlib import file_digest,sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

SOURCE='137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3'
ZIP='3dac854bfd8642159b767793d1b2a0063f144e2d002dfe22d7842721815db69a'
BUNDLE='fd10bad7adcbc6db630f2b39e0cbac2e0b37a4e626cea3ee002da74c7311c032'
EDGE=(2079881,2080000,2081321)


def prepare(path,board,root):
    with open(path,'rb') as f:
        assert file_digest(f,'sha256').hexdigest()==ZIP
        with ZipFile(f) as z:
            assert len(z.namelist())==len(set(z.namelist()))
            info=json.loads(z.read('summary.json'))
            irq=json.loads(z.read('task0032/irq-cpu.json'))
            transport=json.loads(z.read('task0032/linked-transport.json'))
            assert info['sha']==irq['testedMerge']==transport['candidate_sha']==SOURCE
            meta=info['targets'][board]
            digest=meta['elf_sha256']
            assert sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()==digest
            assert sha256(z.read(board+'/build/Repetier.ino.hex')).hexdigest()==meta['image_sha256']['Repetier.ino.hex']
            irq,transport=irq['boards'][board],transport['boards'][board]
            assert irq['17']['conditionalOwnCpuBudget']['elfSha256']==transport['elf_sha256']==digest
            blob=z.read('task0032/mesh-live-source.zip')
            assert sha256(blob).hexdigest()==BUNDLE
            with ZipFile(BytesIO(blob)) as src:
                manifest=json.loads(src.read('mesh-live-source-manifest.json'))
                assert manifest['testedMerge']==SOURCE
                for name,expected in manifest['files'].items():
                    assert sha256(src.read(name)).hexdigest()==expected
                    src.extract(name,root)
            for name in info['targets']:
                for header in ('PreparedDirectProfile.h','ExtrusionCompensation.h'):
                    z.extract(name+'/build/sketch/'+header,root)
    tools=root/'tools/task0032'
    sys.path.insert(0,str(tools))
    programme=runpy.run_path(str(tools/'advance-debt-linked.py'))
    mod=programme['load_energy']().load_interpreter(root)
    return mod,mod.Image(path,board),irq,transport


def run(path,board,order,mode,match):
    assert board in ('RF1000','RF2000-X44') and mode in ('ascii','binary-v2')
    assert order in ('strict','busy','ready') and match in ('cancel-old-match','retain-old-match')
    with TemporaryDirectory() as work:
        args=prepare(path,board,Path(work))
        import nested_e_linked as nest, twi_peripheral as twi
        original=twi.SingleShotAds.__init__

        def declared_input(sensor,**kwargs):
            assert kwargs['status_bit'] is None
            if order!='strict':
                kwargs['status_bit']=(EDGE,order)
            original(sensor,**kwargs)

        try:
            with patch.object(twi.SingleShotAds,'__init__',declared_input):
                rows=nest.replay_checked_commands(*args,True,planner_e_steps=4,command_start=1936000,
                    e_old_equality=match,command_modes=(mode,))
        except twi.AdsStatusOverlap as edge:
            assert order=='strict' and board=='RF1000' and mode=='binary-v2' and edge.args[1]==EDGE
            print('REJECTED',board,mode,match,edge.args,flush=True)
            return
        assert rows
        for row in rows:
            stats=row['signedEpochTrace']
            fields=('completedSlots','physicalRises','finalPending','maximumAtomicPending',
                    'nominalRetryCount','cancelledOppositePairs','elapsedCycles','maximumOutstandingAgeCycles')
            assert row['completedSlots']==440 and row['finalPending']==0 and row['ratioUnits']==0
            assert [segment[:3] for segment in row['segments']]==[(144,144,1)]*3+[(8,4,1)]
            frames=row['actualDms']['frames']
            transactions=row['actualPeripherals']['actualTwi']['transactions']
            statuses=[t for t in transactions if any('statusBitOrder' in b for b in t['received'])]
            publication,=row['actualDms']['publications']
            assert publication['sample']['rawDigits']==-1234
            if statuses:
                status,=statuses
                frame,=[f for f in frames if f['id']==status['id']]
                assert frame['phase']==4 and status['addressByte']==0x93 and publication['frameId']!=status['id']
                byte=status['received'][2]
                assert byte['statusBitOrder']==order and byte['value']==(0x9c if order=='busy' else 0x1c)
                assert (byte['byteStart'],byte['conversionReadyCycle'],byte['byteComplete'])==EDGE
            print(board,mode,order,match,len(statuses),{k:row[k] for k in fields},stats,
                  row['actualRx']['udrReads'],publication,flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit('Use -m parallel.b.ads 3003.zip BOARD STATUS INPUT ORDER with assertions')
    run(*sys.argv[1:])
