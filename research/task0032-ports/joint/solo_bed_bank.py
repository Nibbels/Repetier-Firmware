"""Simulated RF2000-X44 commissioning in volatile test memory only."""
import binascii
import ctypes
from functools import partial
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
import zlib

from joint import wait_observe as watch

RECOVERY='93f54cde795238797f21866445edba94301c3051aac11ce622854965b9e1b218'


BED='749f01aaf0dc51d71932fc56b11069310cad3c2d50ea86ef6ce3c7b265689eae'


def verify(original,result):
    assert len(result)==len(original)==4096 and sha256(original).hexdigest()==watch.BANK
    assert result[0x817:0x81f]==bytes(4)+bytes([255])*4
    assert result[0x962:0x964]==bytes([1,120])
    assert result[0x820:0x960]==original[0x820:0x960] and result[0x964:]==original[0x964:]
    assert result[:0x80a]==original[:0x80a]
    ident=result[0x800:0x808]
    master=bytearray(ident)
    for record in range(1,22):
        start=0x800+32*(23 if record==19 else record)
        n=result[start+2]
        assert 0<n<=29
        expected=binascii.crc_hqx(ident+bytes([record,n])+result[start+3:start+3+n],65535)
        crc=result[start:start+2]
        assert expected==int.from_bytes(crc,'little')
        master+=bytes([record])+crc
    assert zlib.crc32(master)==int.from_bytes(result[0x80a:0x80e],'little')
    assert sha256(result).hexdigest()==BED


def commissioned(bank,source,*,archive):
    original=watch.archived_bank(bank,source,archive=archive)
    state=(ctypes.c_uint8*4096).from_buffer_copy(original)
    with TemporaryDirectory() as work, ZipFile(archive) as image:
        for name in ('Storage','Layout','FieldDefinitions','Integrity'):
            filename,data=watch.header(image,source,name)
            (Path(work)/filename).write_bytes(data)
        name='EepromZoneRecovery.h'
        data=image.read('RF2000-X44/build/sketch/'+name)
        body=data.split(b'\n',1)[1]
        assert sha256(body).hexdigest()==RECOVERY and body==(source/'Repetier'/name).read_bytes()
        (Path(work)/name).write_bytes(data)
        lib=Path(work)/'fixture.so'
        cpp=Path(__file__).with_suffix('.cpp')
        subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fPIC','-shared',
                        '-DNUM_EXTRUDER=1','-I',work,cpp,'-o',lib],check=True)
        prepare=ctypes.CDLL(str(lib)).bedFixture
        prepare.argtypes=[ctypes.POINTER(ctypes.c_uint8)]
        prepare.restype=None
        prepare(state)
    result=bytes(state)
    verify(original,result)
    return result


def launch(source,previous,loader,objdump,root,archive,out,trial):
    if not __debug__ or out.exists():
        raise ValueError('Assertions and a new output file are required')
    watch.validate(root,archive)
    with patch.object(watch.solo_route.start,'synthetic',partial(commissioned,archive=previous)):
        watch.solo_route.simulate(source,previous,loader,objdump,root,'mesh',out,watch.PINS,0x3B2EC,trial)
