"""X44 #2997 live storage with selected ADS status-bit overlaps.
Usage: python3 -B solo_mesh_status.py SOURCE 2997.zip OUT [JOBS]
Use an unchanged checkout with GNU readelf and trusted CI inputs.
"""
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

SHA='22defc3618ba3445c4eafe324529fe8e9aa73f17'
DIGEST='47ad5c08122c866c3744d55097444b50421ae90fbbb17a026231f45fafe94aa6'
BOARD='RF2000-X44'
STARTS=(1976801,2008502,2007635,2006166,2080296,2112962,2112071,2110784)
ORDERS=('busy','ready')


def case(args):
    source,folder,dest,slot,order=args
    index=slot%4
    sys.path.insert(0,str(source/'tools/task0032'))
    import mesh_live_linked as mesh
    import importlib.util
    from foreground_fixture import required_layout
    from dms_foreground import required_layout as dms_layout
    from command_foreground import required_layout as command_layout
    from planner_foreground import required_layout as planner_layout
    spec=importlib.util.spec_from_file_location('debt',source/'tools/task0032/advance-debt-linked.py')
    debt=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(debt)
    el=debt.load_energy()
    with TemporaryDirectory() as work:
        archive=Path(work)/'firmware.zip'
        sha,meta=el.sl.evidence(folder,archive)
        irq=json.loads((folder/'task0032/irq-cpu.json').read_bytes())
        transport=json.loads((folder/'task0032/linked-transport.json').read_bytes())
        assert irq['testedMerge']==transport['candidate_sha']==sha==SHA
        bi,bt=irq['boards'][BOARD],transport['boards'][BOARD]
        assert bi['17']['conditionalOwnCpuBudget']['elfSha256']==bt['elf_sha256']==meta[BOARD]['elf_sha256']
        mod=el.load_interpreter(folder)
        el.original_layout(folder/BOARD/'build/Repetier.ino.elf',
            {**required_layout(BOARD),**dms_layout(),**command_layout(),**planner_layout()})
        img=mod.Image(archive,BOARD)
        trial=mesh.trial
        start=STARTS[slot]
        timing=(start,start+146,start+1440)
        def external_sensor(*a,**kw):
            twi=kw['peripheral_options']['twi_options']
            assert twi['sensor']==dict(ready_cycle=2080000)
            twi['sensor']=dict(ready_cycle=timing[1],status_bit=(timing,order))
            return trial(*a,**kw)
        with patch.object(mesh,'trial',external_sensor):
            rows=mesh._mesh_phase(mod,img,bi,bt,63,'early',None,
                None if index<2 else (6,1600000),False,1368000 if index==3 else 1360000,
                index==2,(20,24,None,None)[index])
        assert rows and all(not r['actualPeripherals']['actualTwi']['controlReadTies'] for r in rows)
        (dest/f'{slot}-{order}.json').write_text(json.dumps(rows))
        print('ADS',slot,order,[r['actualDms']['publications'] for r in rows],flush=True)


def run(source,ci,dest,jobs):
    def git(*args):
        return check_output(['git',*args],cwd=source,text=True).strip()
    assert git('rev-parse','HEAD')==SHA and not git('status','--porcelain')
    with ci.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==DIGEST
    dest.mkdir()
    with TemporaryDirectory() as wd:
        folder=Path(wd)
        with ZipFile(ci) as z:
            for name in z.namelist():
                if name in ('summary.json','task0032/linked-transport.json','task0032/irq-cpu.json') or name.endswith(('/symbols.txt','/disassembly.txt','/Repetier.ino.hex','/Repetier.ino.elf','.h','.cpp')):
                    z.extract(name,folder)
        args=[(source,folder,dest,i,o) for i in range(len(STARTS)) for o in ORDERS]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            list(pool.map(case,args))


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit(__doc__)
    run(*(Path(n).resolve() for n in sys.argv[1:4]),int(sys.argv[4]) if len(sys.argv)>4 else 4)
