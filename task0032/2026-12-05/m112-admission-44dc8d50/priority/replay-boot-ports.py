"""Replay three real foreground pin-initialization blocks after board identity validation."""
import argparse,json,re,sys,tempfile,zipfile
from pathlib import Path

def replay(root, board):
    from linked_motion import Image, CPU
    directory=root/board
    with tempfile.TemporaryFile() as tmp:
        with zipfile.ZipFile(tmp,'w') as z:
            for name in ('symbols.txt','disassembly.txt','build/Repetier.ino.hex'):
                z.write(directory/name,board+'/'+name)
        img=Image(tmp,board)
    listing=(directory/'disassembly.txt').read_text().splitlines()
    first=listing.index('    // Initialize Step Pins')
    def marker(src, after=None):
        start=listing.index(after,first) if after else first
        line=next(i for i in range(start,len(listing)) if listing[i].strip()==src)
        ins=next(s for s in listing[line+1:] if re.match(r'^\s*[0-9a-f]+:\t',s))
        return int(ins.split(':')[0],16)
    class Boundary(Exception):pass
    class StopAt(dict):
        boundary=None
        def __getitem__(self,pc):
            if pc==self.boundary:raise Boundary()
            return super().__getitem__(pc)
    img.code=StopAt(img.code)
    def run(begin,end):
        img.code.boundary=end
        try: cpu.run(begin)
        except Boundary:pass
        else:raise RuntimeError((board,hex(begin),'startup excerpt did not reach boundary'))
    cpu=CPU(img);cpu.sreg=0x80
    # ABI frame for these three bounded resumed sections of main.
    cpu.setpair(28,0x2010)
    dual=board in ('RF2000','RF2000v2')
    steps=[(0x31,0),(0x31,6),(0x10b if board=='RF1000' else 0x31,3),(0x22,4)]
    enables=[(0x2b,7),(0x31,2),(0x108,0),(0x22,2)]
    heaters=[(0x25,4)]
    if dual:
        steps.append((0x28,1));enables.append((0x28,7))
    if board!='RF2000-X44':heaters.append((0x102,5 if board=='RF1000' else 6))
    if board!='RF1000':heaters.append((0x2e,2))
    others=[(0x22,5)]
    if board=='RF2000-X44':others.append((0x28,5))
    # Driver STEP starts low on actual peripheral reset. A deliberately stale
    # active value on all other output latches challenges the explicit cuts.
    for addr,bit in enables+heaters+others:cpu.mem[addr]|=1<<bit
    run(marker('SET_OUTPUT(X_STEP_PIN);'),marker('SET_INPUT(X_MIN_PIN);'))
    run(marker('SET_OUTPUT(FAN_PIN);'),marker('void clearSteps() {','    SET_OUTPUT(FAN_PIN);'))
    low=marker('WRITE(HEATED_BED_HEATER_PIN, LOW);')
    # All four canonical bed pins are single-instruction low-I/O writes except
    # RF1000 extended PORTH. Its final STS follows the mask.
    while img.code[low][1] not in ('cbi','st','sts'):low+=img.code[low][0]
    run(marker('SET_OUTPUT(EXT0_DIR_PIN);'),low+img.code[low][0])
    description={}
    for name,pins in (('step',steps),('enable',enables),('heater',heaters),('partFanAndAssignedCooler',others)):
        for addr,bit in pins:
            assert cpu.get(addr-1)&(1<<bit), (board,name,hex(addr),bit,'DDR input')
            assert not cpu.get(addr)&(1<<bit), (board,name,hex(addr),bit,'latch HIGH')
        description[name+'PinsDrivenLow']=len(pins)
    assert not any(value for _,value,_ in cpu.edges), (board,cpu.edges)
    description['risingStepEdges']=0
    return description
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path);parser.add_argument('evidence',type=Path)
    args=parser.parse_args();sys.path.insert(0,str(args.source/'tools/avr-motion-diagnostics'))
    print(json.dumps({b:replay(args.evidence,b) for b in ('RF1000','RF2000','RF2000v2','RF2000-X44')},indent=2))
