"""Finite local X44 probe only. No official image or IRQ certificate."""
from functools import partial
from pathlib import Path
from unittest.mock import patch
from hashlib import sha256
from subprocess import check_output
import json
import re
from tempfile import TemporaryDirectory
import sys
import joint_auto
from joint_rx import snapshot
from solo_endpoint_pause import Pause
from solo_ramp import Ramp, packets, solo_route

# Program HEX digests, independent of temporary DWARF paths.
HEX={
    "1a": "20daeb0b74b0e431ee7d3003e095a37a9f29a55b68ad650d572967f8d2d4d16d",
    "1b": "b74dd575370ae98a62cad465bc85d8049900624b7c4ba2c1b7813b43293a5c10",
    "2a": "4d5af6cf05c0b7b92032c060a907a641f17d21ba802a3e053846e678f4a7b185",
    "2b": "2e7c12b2ad1bbe9a019f42bbe7a53fb9dc9d4dfbac28c8908abd8469b623a3a4",
    "3a": "a7a4a2bfeb9fe0e8ad45e07fed5f83ea5f6dda45a75eb154a32428e4795bab22",
    "3b": "46c42657261226f32d919489e8088ffb4180f5c73cef950608c8d5979e02663f",
    "4a": "dd8c7dbdb0f70541d59ebf0dcbc396010a2987b29b25ce55fa1415d1477d561d",
    "4b": "877e701a63493a887162fae7ba5ef90e6984f4ba5352c5a12109136ba8b6ae0a"
}


def identify(root):
    digest=sha256((root/joint_auto.BOARD/'build/Repetier.ino.hex').read_bytes()).hexdigest()
    label,=[k for k,v in HEX.items() if v==digest]
    return label


def image(root,objdump,ref,unused):
    joint_auto.local_root=root
    img=solo_route.cold_boot.linked.Image(joint_auto.data(),joint_auto.BOARD)
    board=root/img.board
    elf=board/'build/Repetier.ino.elf'
    stats=json.loads((root/'stats.json').read_text())
    assert sha256(elf.read_bytes()).hexdigest()==stats['elf_sha256']
    assert check_output([objdump.with_name('avr-nm'),'-a','-S','-C',elf])==(board/'symbols.txt').read_bytes()
    # Rebuild the listing without source annotations and the .hex from
    # this ELF. Match actual instruction bytes, operands and call targets.
    with TemporaryDirectory() as work:
        hexfile=Path(work)/'check.hex'
        check_output([objdump.with_name('avr-objcopy'),'-O','ihex','-R','.eeprom',elf,hexfile])
        assert hexfile.read_bytes()==(board/'build/Repetier.ino.hex').read_bytes()
    machine=re.compile(rb'^[ \t]*[0-9a-f]+:[ \t]+(?:[0-9a-f]{2}[ \t]+)+.*$',re.M)
    dis=check_output([objdump,'-d','-C','-z',elf])
    assert machine.findall(dis)==machine.findall((board/'disassembly.txt').read_bytes())
    label=identify(root)
    print('GROUP',label,stats['elf_sha256'],sha256(img.flash).hexdigest(),'releaseProof=False',flush=True)
    # Relocation is limited to two bands. Check every moved object by
    # symbol and relocate both observer fields that can move with it.
    a,b=joint_auto.sram(img),joint_auto.sram(ref)
    assert a.keys()==b.keys()
    for name,(addr,size) in a.items():
        old,n=b[name]
        assert n==size
        x,y=addr-0x800000,old-0x800000
        if x!=y:
            def zone(t):
                return 1 if 0x202<=t and t+n<=0x225 else 2 if 0x523<=t and t+n<=0x7c2 else 0
            assert zone(x)==zone(y)!=0,(name,x,y)
        assert img.initial[x:x+n]==ref.initial[y:y+n],name
    assert img.initial[:0x202]==ref.initial[:0x202] and img.initial[0x225:]==ref.initial[0x225:]
    assert ref.addr('Printer::movementUnlocked_')==0x6cc
    assert ref.addr('UsbSerial::lossFlags_')==0x629
    return img

class Group(Ramp):
    # PC probes tied to #2995 are deliberately absent. Keep the timing
    # model and all memory/GPIO observations of the original route.
    boundary=Pause.boundary

    def snapshot(self):
        super().snapshot()
        self.states[-1]['active']=self.mem[self.img.addr('Printer::movementUnlocked_')]
        self.states[-1]['loss']=self.mem[self.img.addr('UsbSerial::lossFlags_')]

    def send(self):
        if self.idx==2 and self.case=='wet':
            assert not self.sent and self.before_e is None and not self.irq
            for name in ('dry','split'):
                q=snapshot(self)
                q.case=name
                q.packets=packets(name)
                q.send()
                try:
                    q.run(q.pc,60000000)
                except solo_route.cold_boot.Done:
                    trace=q.record(q.ee)
                else:
                    raise AssertionError('uncompleted branch')
                (folder/(name+'.json')).write_text(json.dumps(trace,separators=(',',':'))+'\n')
        super().send()


def inputs():
    if not __debug__ or len(sys.argv)!=7:
        raise SystemExit('Supply FW2992 ZIP2992 BOOT OBJDUMP local-build-dir new-trace-dir')
    *args,root,target=(Path(x).resolve() for x in sys.argv[1:])
    return args,root,target


def run(trial,args,root,target):
    global folder
    folder=target
    folder.mkdir()
    pins={}
    for name in joint_auto.PINS:
        data=(root/joint_auto.BOARD/name).read_bytes()
        if name=='disassembly.txt':
            _,data=data.split(b'Disassembly of section .text:\n')
        pins[name]=sha256(data).hexdigest()
    start=solo_route.start
    with patch.object(start,'synthetic',partial(start.synthetic,with_bed_pid=True)), patch.object(solo_route.base,'image',image):
        solo_route.simulate(*args,root,'mesh',folder/'wet.json',pins,None,partial(trial,case='wet'))


if __name__=='__main__':
    run(Group,*inputs())
