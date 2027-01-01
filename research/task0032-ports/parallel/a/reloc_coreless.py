"""X44 coreless counterlinks. See reloc_coreless.md.

CHECKOUT ARDUINO.zip NATIVE.zip AVR_BIN
  [--pair COMMIT SHA_A SHA_N | --pilot PILOT_SOURCE X44_DIRECTORY]

Without an option the archived #3000 / #1436 pair is required.
The local pilot uses that pair only to authenticate the reference toolchain.
"""
import argparse
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import contour_sites as site
import link_consumers as provenance
from timer_after import rebind, BEFORE, AFTER
import solo_coreless as core
import solo_clock_words as words
from solo_coreless import BOARD, PREFIX, ROOT, digest, file_digest

ADS=('40a98a217828e93f432119ed5cdaab15132be397',
     '05594bf661c809a6363dec737b05e9ec413be64c78ff79203fee709ff2920cee',
     '667df5032581229778ecfe813cbf85c7c1dfb5241646e8c7fc4bfee4844c6baf')
LEGACY='00d0e18bb2e4a2e1d07a43219397a3e399bb0115fb9cccd30fb8481be31e99ab'
CURRENT='e4137a4d81ec579d011215828521389c3deb884f232a428ce715f56e062815f8'
ENTRY='f89482e58093d6178ce68093d7178ae98093d81783ed8093d9170c940000'
MOVED='f89482e58093de178ce68093df178ae98093e01783ed8093e1170c940000'


@dataclass(frozen=True)
class Layout:
    source: str
    text: int
    data: int
    direct: int
    constructor: int
    dispatcher: int
    tables: tuple
    common: tuple
    bare: tuple

    @property
    def size(self):
        return self.text+self.data

    @property
    def entry(self):
        return ENTRY if self.data==680 else MOVED


BASE=Layout('a5916221f33a986f53ae189e9d7794dcb9a3c51c1d53d7b879575d1648ad86cd',
            247316,680,103,0x3b2ec,0x3c2fa,core.TABLES,(421,1,108),(422,2,102))
PREVIOUS=Layout('33cdf756558bb465fb3770d355c8583284cf67fecd9d708e8b53aa7e003a310c',
                247214,680,103,0x3b286,0x3c294,core.TABLES[:-2]+((189564,189588),(217040,217082)),
                (438,1,110),(431,1,105))
LAYERS=Layout('c509ca2368de33ab718eb4287502d3a26fee0c6e1e94c6175b43eebb978c703b',
              247704,688,115,0xbb48,0xcb56,
              ((20864,21026),(26664,26706),(54688,54728),(57402,57426),(90648,90662),
               (93276,93340),(94252,94274),(94636,94658),(96632,96656),(151550,151590),
               (189862,189904),(192762,192782),(215132,215154)),
              (426,0,93),(428,0,87))


def aggregate(files):
    return digest(b''.join(p.name.encode()+b'\0'+sha256(p.read_bytes()).digest() for p in sorted(files)))


def source(root,layout):
    files=[p for p in (root/'Repetier').iterdir() if p.suffix in ('.h','.cpp','.ino','.hpp','.c','.S')]
    assert len(files)==200 and aggregate(files)==layout.source
    scripts=list((root/'tools/task0034').glob('*.py'))
    pin=LEGACY if layout is BASE else CURRENT
    assert len(scripts)==45 and aggregate(scripts)==pin
    path=root/'tools/task0039-overflow-readiness.py'
    assert file_digest(path)==(BEFORE if layout is BASE else AFTER)
    return files,pin,runpy.run_path(str(path))['verified_listing']


@contextmanager
def bind(q):
    # Execute the existing parsers with independently fixed expected values.
    # rebind rejects any missing original literal, including nested functions.
    with ExitStack() as stack:
        for module in (core,words):
            stack.enter_context(patch.object(module,'TABLES',q.tables))
        rebind(stack,core.application,{247996:q.size,247316:q.text,680:q.data,
                                      5594:q.data+4914,ENTRY:q.entry})
        rebind(stack,core.relink,{247996:q.size})
        rebind(stack,core.resolved,{247316:q.text,0x3b2ec:q.constructor,
                                   0x3c2fa:q.dispatcher,0x3c30a:q.dispatcher+16})
        rebind(stack,core.controls,{247316:q.text})
        rebind(stack,words.segments,{247316:q.text,680:q.data,247464:q.text+148,
                                    248144:q.size+148,0x8004a8:0x800200+q.data,103:q.direct})
        yield


def layout_check(z,path,tools,q,decode,code,pins):
    img,meta,image,_=site.load_image(path,tools/'avr-objdump')
    if pins:
        assert meta==dict(BUILD=pins[0],ARCHIVE=pins[1])
    else:
        assert not meta
    assert image['ELF']==digest(z.read(ROOT+'Repetier.ino.elf'))
    words.segments(code,z.read(ROOT+'Repetier.ino.elf'))
    assert code[0x1ff00:0x20000]==bytes(256)
    assert code[0x20000:0x2001e].hex()==q.entry
    ins,labels,ranges,_=decode(BOARD,z.read(PREFIX+'disassembly.txt').decode())
    assert tuple(sorted(ranges))==q.tables
    assert labels[q.constructor].startswith('global constructors keyed to 65535_0_AvrClock.cpp.o.')
    assert labels[q.dispatcher]=='__tablejump2__'
    for name,value in [('__trampolines_start',0x102),('__trampolines_end',0x3c6),
                       ('__ctors_start',0x5092),('__ctors_end',0x5094),
                       ('__data_load_start',q.text),('__data_end',0x800200+q.data)]:
        assert img.symbols[name]==value
    vectors,targets,indices=core.resolved(code)
    assert len(vectors)==57 and len(set(targets))==177 and len(indices)==269
    assert all(pc in ins for pc in vectors+targets+indices)
    assert core.controls(code)==19
    print('IMAGE',path.name,q.size,digest(code),'direct',q.direct,'controls',19,flush=True)


def members_check(members):
    assert len(members)==75
    assert digest(b'\n'.join(x.encode() for x in sorted(members)))==(
        'ab5139819124333a7737031d73d7694da8a50bedf577aff739a45396d0d3a699')


def reports(a,n,pins,q):
    rev,sa,_=pins
    report=json.loads(a.read('a73-linked.json'))
    assert report['merge']==rev and report['archiveFailures']==[]
    x=report['boards'][BOARD]
    assert x['verifiedSwitchTableRanges']==[list(t) for t in q.tables]
    assert all(digest(a.read(PREFIX+k))==v for k,v in x['hashes'].items())
    comparison=json.loads(n.read('build-comparison.json'))
    assert comparison['testedMerge']==rev and comparison['arduinoSha256']==sa
    row=comparison['boards'][BOARD]
    assert row['applicationBytes']==row['flashBytes']==q.size
    assert row['staticSramBytes']==4914+q.data and row['changedBytes']==sum(q.common)
    assert row['allDifferencesResolved'] and row['startupCallbackRelocations']==0
    assert row['arduinoCoreExtractedMembers']==0 and row['generatedArduinoWrapperOnly']
    assert row['firmwareTranslationUnits']==51 and row['stubCount']==177 and row['switchTables']==13
    for kind,pin in [('canonical',sa),('native',comparison['nativeSha256'])]:
        inv=json.loads(n.read(kind+'-library-inventory.json'))
        assert inv['merge']==rev and inv['archiveSha256']==pin
    for z in (a,n):
        assert json.loads(z.read(PREFIX+'verification.json'))==dict(status='verified',recovery=True)
        summary=json.loads(z.read('summary.json'))
        r=summary['targets'][BOARD]['recovery_verification']
        assert r['entry_bytes']==q.entry and int(r['cookie_sram_address'],16)==0x17d6+q.data-680
    tools=json.loads(n.read('summary.json'))['toolchain_sha256']
    assert digest(json.dumps(tools,sort_keys=True).encode())==(
        '23e39a65a1b27373a4b09b7562bb71880e9c1998f76b8c8d923276fd1e8179dc')
    gate=report['p0SoftwareGate']
    assert gate['releaseProof'] is report['releaseProof']
    assert set(gate['boardChecks'])==provenance.BOARDS
    if gate['releaseProof'] is True:
        assert len(gate['sharedChecks'])==4 and all(v is True for v in gate['sharedChecks'].values())
        assert all(len(checks)==11 and all(v is True for v in checks.values())
                   for checks in gate['boardChecks'].values())
        assert gate['negativeMutationCases']>=417
    print('ARCHIVED P0',gate['releaseProof'],'tested',rev,flush=True)
    return gate['releaseProof'] is True


def links(a,n,q,tools,members,canonical,native=None):
    aa=core.objects(a,False)
    common=[name for name in aa if name!='Repetier.ino.cpp.o']
    assert len(common)==51
    if n is not None:
        assert common==core.objects(n,True)
        assert tuple(core.compare(canonical,native))==q.common
        assert core.relink(n,common,tools,members)==native
        print('NATIVE 51 exact',flush=True)
    value=core.relink(a,common,tools,members)
    if n is not None:
        assert value==native
    else:
        assert core.controls(value)==19
    assert tuple(core.compare(canonical,value))==q.common
    print('ARDUINO 51',q.common,digest(value),flush=True)
    assert core.relink(a,aa,tools,members,empty=True)==canonical
    print('ARDUINO 52 + empty archive exact',flush=True)
    bare=core.relink(a,aa,tools,members)
    assert tuple(core.compare(canonical,bare))==q.bare and core.controls(bare)==19
    print('ARDUINO 52',q.bare,digest(bare),flush=True)


class Pilot:
    # Expose only local build products. Never use inherited CI summaries.
    def __init__(self,path,files):
        self.path=path
        for key,pin in {
            'compile.txt':'050fc9e0203c848fc2c70c13945e04a58674e36d65ae8ea938f340c6136c3e3c',
            'avr6-recovery.x':'7163f45dadec6af443de3dae0163a555ffc7c4f9a4ac64d619f34a77f8e53b3b',
            'build/Repetier.ino.elf':'9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375',
            'build/Repetier.ino.hex':'1866fda3f3aae5936a467e21ac00f593881b38000c15f6ed9e91cda32387e326',
            'build/firmware.map':'a9883f0bb4c8e5cc12cd64aef47fea155efbfccbe637ffc5cfac8f7ebdff399f',
        }.items():
            assert file_digest(path/key)==pin
        objects=list((path/'build/sketch').glob('*.o'))
        assert len(objects)==52 and aggregate(objects)==(
            'ee585bd7a01bbf2f4a149f791c744012cc2529b9a32476e626b164a96bf4d80a')
        self.names=[ROOT+'sketch/'+obj.name for obj in objects]
        for p in files:
            generated=p.suffix=='.ino'
            raw=('#line 1 "'+provenance.REPO+'Repetier/'+p.name+'"\n').encode()+p.read_bytes()
            if generated:
                raw=b'#include <Arduino.h>\n'+raw+b'\n'
            assert self.read(ROOT+'sketch/'+p.name+('.cpp' if generated else ''))==raw

    def namelist(self):
        return self.names

    def read(self,name):
        assert name.startswith(PREFIX)
        return (self.path/name[len(PREFIX):]).read_bytes()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('tree','arduino','native','tools'):
        parser.add_argument(name,type=lambda p:Path(p).resolve())
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--pair',nargs=3,metavar=('COMMIT','SHA_A','SHA_N'))
    mode.add_argument('--pilot',nargs=2,type=lambda p:Path(p).resolve(),metavar=('SOURCE','X44_DIR'))
    args=parser.parse_args()
    if not __debug__:
        parser.error('Assertions required')
    pins=tuple(args.pair or provenance.BASE)
    rev,sa,sn=pins
    assert sa!=sn and (file_digest(args.arduino),file_digest(args.native))==(sa,sn)
    provenance.checkout(args.tree,rev)
    q=BASE if pins==provenance.BASE else PREVIOUS if pins==ADS else LAYERS
    _,scripts,decode=source(args.tree,q)
    with ZipFile(args.arduino) as a,ZipFile(args.native) as n,bind(q), \
         patch.dict(core.PAIRS,{(sa,sn):(rev,scripts)}):
        canonical,native,members=core.audit(args.tree,args.tools,a,n,pair=(sa,sn))
        members_check(members)
        accepted=reports(a,n,pins,q)
        if not args.pilot:
            layout_check(a,args.arduino,args.tools,q,decode,canonical,(rev,sa))
            layout_check(n,args.native,args.tools,q,decode,native,(rev,sn))
            links(a,n,q,args.tools,members,canonical,native)
    if not accepted:
        raise SystemExit('P0 not accepted. Counterlinks are diagnostic only. No pair qualification.')
    if args.pilot:
        root,path=args.pilot
        files,_,decode=source(root,LAYERS)
        z=Pilot(path,files)
        assert core.selected(z.read(ROOT+'firmware.map').decode())==members
        code=z.read(ROOT+'Repetier.ino.elf')[148:148+LAYERS.size]
        with bind(LAYERS):
            layout_check(z,path,args.tools,LAYERS,decode,code,None)
            links(z,None,LAYERS,args.tools,members,code)
        print('LOCAL PILOT ONLY. No native pair. releaseProof=False')
    else:
        print('Counterlinks verified against archived P0 inputs. No hardware qualification.')


if __name__=='__main__':
    main()
