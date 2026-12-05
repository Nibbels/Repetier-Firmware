"""Observe actual M3900/M3901 dispatch up to return or EEPROM persistence entry."""
import argparse
import hashlib
import json
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
def f32(bits):
    return struct.unpack('<f', struct.pack('<I', bits))[0]

CASES = {
    "negative-y": (2.0, -1.0, False),
    "too-large-x": (256.0, 3.0, False),
    "invalid-both": (256.0, -1.0, False),
    "above-upper-neighbor-y": (2.0, f32(0x43800001), False),
    "min-negative-subnormal-x": (f32(0x80000001), 3.0, False),
    "negative-nan-x": (f32(0xffc00001), 3.0, False),
    "positive-inf-x": (float("inf"), 3.0, False),
    "negative-inf-y": (2.0, float("-inf"), False),
    "nan-y": (2.0, float("nan"), False),
    "negative-fraction-x": (-0.25, 3.0, False),
    "zero": (0.0, -0.0, True),
    "min-positive-subnormal-x": (f32(1), 3.0, True),
    "upper-byte": (255.0, 5.0, True),
    "positive-small": (0.5, 0.75, True),
    "fraction": (2.5, 3.75, True),
    "upper-neighbor": (f32(0x437fffff), 5.0, True),
}

def probe(source, root, board, strict):
    from linked_motion import CPU, Image
    with tempfile.TemporaryFile() as f:
        with zipfile.ZipFile(f, 'w') as z:
            for tail in ('symbols.txt', 'disassembly.txt', 'build/Repetier.ino.hex'):
                z.write(root / board / tail, board + '/' + tail)
        im = Image(f, board)
    def symbol(part, ram=False):
        matches=[name for name,address in im.symbols.items() if part in name and (address>=0x800000)==ram]
        assert len(matches)==1,(board,part,matches)
        return matches[0]

    persist=im.symbols[symbol('::persist(EepromZones::Patch const*, unsigned char)')]
    admitted=symbol('outputsAdmitted',True)
    mesh=symbol('workingMesh',True)
    scan=symbol('zOffsetScanE',True)
    mesh_address=im.addr(mesh)
    scan_address=im.addr(scan)
    tx=im.addr('UsbSerial::tx_')
    queue=symbol('commandQueue',True)
    command=im.addr(queue)  # first real, idle GCode slot
    entry=im.symbols['Commands::executeGCode(GCode*)']
    assert im.sizes[queue]==2*86+3
    class AtPersistence(Exception):
        pass
    class Instructions(dict):
        def __getitem__(self,pc):
            if pc==persist:raise AtPersistence
            return super().__getitem__(pc)
    im.code=Instructions(im.code)
    all_rows=[]
    for m in (3900,3901):
        for name,(x,y,valid) in CASES.items():
            c=CPU(im);c.sreg=128
            c.symput(admitted,1)
            c.put(mesh_address,9,2)
            # WorkingBedMesh ends with lastIndex[2], two int16 extremes and slot.
            c.put(mesh_address+im.sizes[mesh]-7,6)
            c.put(mesh_address+im.sizes[mesh]-6,7)
            c.put(mesh_address+im.sizes[mesh]-1,1)
            old_scan=bytes(c.mem[scan_address:scan_address+im.sizes[scan]])
            c.put(command,2|8|16|1024,2)
            c.put(command+6,m,2)
            c.mem[command+10:command+18]=struct.pack('<ff',x,y)
            c.put(command+30,37,4)
            c.setpair(24,command)
            patches=[]
            try:c.run(entry)
            except AtPersistence:
                ptr=c.pair(24);n=c.r[22]
                assert n==2,(board,m,name,n)
                for j in range(n):
                    a=ptr+7*j
                    patches.append({'pos':c.get(a,2),'width':c.get(a+2),'bits':c.get(a+3,4)})
            out=bytes(c.mem[tx:tx+c.get(tx+64)]).decode()
            assert old_scan==bytes(c.mem[scan_address:scan_address+im.sizes[scan]]),(board,m,name,'scan changed before reject/persist')
            if strict and not valid:
                assert not patches and out=='M3900/M3901: invalid settings\r\n',(board,m,name,patches,out)
            if valid or not strict:
                assert patches and all(p['width']==1 for p in patches),(board,m,name,patches,out)
            all_rows.append({'M':m,'case':name,'persistenceArgs':patches,'serial':out})
    return {'elfSha256':hashlib.sha256((root/board/'build/Repetier.ino.elf').read_bytes()).hexdigest(),'dispatchEntry':hex(entry),'persistEntry':hex(persist),'rows':all_rows}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('evidence',type=Path);p.add_argument('--reference',action='store_true');p.add_argument('--board',action='append')
    a=p.parse_args();sys.path.insert(0,str(a.source/'tools/avr-motion-diagnostics'))
    print(json.dumps({board:probe(a.source,a.evidence,board,not a.reference) for board in (a.board or BOARDS)},indent=2))
