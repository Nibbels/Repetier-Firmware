"""X44 #2995. Record a side trace without changing the existing pause trace."""
from argparse import ArgumentParser
import ctypes
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from solo_endpoint_pause import Pause, PINS, solo_route, validate
from solo_endpoint_binary import Stream


OLD = '12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1'
SAVED = '8d7d8cf5bebd46ff42cb7b53540cb8d19446f56ce4816aaa9ed702a9c0ff1a2a'
BANK = '4b7fb463be1148982a62de1717ec361c008ea4fb8aff7f8fe9a7791d08506499'
PROGRAM = '668636539d5a79c76d44ea9b2d40dd01a4ed62a452432a3ffa98ac85bdc7bcd7'
HEAD,TAIL,UDR,ACTIVE,COUNT = 0x66a,0x66b,0xc6,0x168b,0x168f
DELAYS = (0,200,275,500)


def header(archive,source,name):
    if name not in ('Storage','Layout','FieldDefinitions','Integrity'):
        raise ValueError('Unexpected bank dependency')
    filename = 'EepromZone'+name+'.h'
    data = archive.read('RF2000-X44/build/sketch/'+filename)
    line,_,body = data.partition(b'\n')
    if (line!=b'#line 1 "/home/runner/work/Repetier-Firmware/Repetier-Firmware/Repetier/'+filename.encode()+b'"'
            or body!=(source/'Repetier'/filename).read_bytes()):
        raise ValueError('Different archived header '+filename)
    return filename,data


def archived_bank(bank,source,*,archive):
    """Use only the four headers shipped with #2992. Compare with #2995."""
    cpp = ROOT/'joint_bank.cpp'
    if (not __debug__ or sha256(bank).hexdigest()!=SAVED or sha256(cpp.read_bytes()).hexdigest()!=PROGRAM
            or sha256(archive.read_bytes()).hexdigest()!=OLD):
        raise ValueError('Unexpected input to synthetic bank')
    state = (ctypes.c_uint8*4096).from_buffer_copy(bank)
    with TemporaryDirectory() as work, ZipFile(archive) as image:
        for name in ('Storage','Layout','FieldDefinitions','Integrity'):
            filename,data = header(image,source,name)
            (Path(work)/filename).write_bytes(data)
        lib = Path(work)/'test.so'
        subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fPIC','-shared',
                        '-DNUM_EXTRUDER=1','-I',work,cpp,'-o',lib],check=True)
        prepare = ctypes.CDLL(str(lib)).syntheticPrint
        prepare.argtypes = [ctypes.POINTER(ctypes.c_uint8)]
        prepare.restype = None
        prepare(state)
    result = bytes(state)
    assert sha256(result).hexdigest()==BANK
    solo_route.recovery_panel.integrity(result,solo_route.recovery_panel.BED,2)
    return result


class Observed(Pause):
    """At a boundary an interrupt might still intervene. A write is definite."""
    def __init__(self,*args,side,**kwargs):
        self.obs,self.side = [],side
        super().__init__(*args,**kwargs)

    def sample(self,pc,a,v):
        self.obs.append((self.cy,pc,a,v,self.mem[HEAD],self.mem[TAIL],self.mem[COUNT],
                         self.mem[ACTIVE],self.mem[ACTIVE+1]))

    def write(self,a,v):
        if a in (HEAD,UDR,ACTIVE,ACTIVE+1):
            self.sample(self.pc,a,v)
        super().write(a,v)

    def boundary(self,pc):
        if pc in (0xe438,0xf40c,0xec26,0xe436):
            self.sample(pc,-1,0)
        return super().boundary(pc)

    def record(self,bank):
        data = super().record(bank)
        with self.side.open('x') as out:
            out.write(json.dumps(self.obs,separators=(',',':'))+'\n')
        return data


def run(mode,source,previous,loader,objdump,root,archive,out):
    if not __debug__ or mode not in ['binary',*map(str,DELAYS)]:
        raise ValueError('Expected binary or a supported pause in milliseconds with assertions')
    validate(root,archive)
    target = out/('binary.json' if mode=='binary' else 'pause-'+mode+'.json')
    side = target.with_suffix('.obs')
    if target.exists() or side.exists():
        raise FileExistsError(target)
    trial = Stream if mode=='binary' else partial(Observed,ms=int(mode),side=side)
    with patch.object(solo_route.start,'synthetic',partial(archived_bank,archive=previous)):
        solo_route.simulate(source,previous,loader,objdump,root,'mesh',target,PINS,0x3B2EC,trial)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['binary',*map(str,DELAYS)])
    for key in ('source','previous','loader','objdump','root','archive','out'):
        parser.add_argument(key,type=lambda name:Path(name).resolve(strict=True))
    run(**vars(parser.parse_args()))
