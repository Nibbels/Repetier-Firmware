"""X44 #2995. Observe the actual C state and the first N15 warmup retirement."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxmove as move, wait_rxshift as x

C = move.C
IMAGES = {0:'8574ebf795b5e35d18ded5b3f6227a9b70d189abbbc307c465c438c59f6c85f2',
          43068:'5a4d3a9ece093092692fc4a4e0c2c9e9c59978e6f794967f3c95753c2e1bd432'}


def planner(mem,slot,phase):
    if (len(mem)!=8704 or type(slot) is not int or not 0<=slot<40
            or type(phase) is not int or phase not in (0,1)):
        raise ValueError('Bad planner entry')
    expected = move.memory()|{0x168e:slot,0xa9d:phase}
    if not all(mem[addr]==b for addr,b in expected.items()):
        raise ValueError('Planner inputs changed')
    return len(expected)


def entry(mem,regs,sp):
    if sp!=move.FRAME or len(regs)!=32 or len(mem)!=8704:
        raise ValueError('Stack or register size')
    if (regs[1] or regs[14]!=1 or regs[16:20]!=struct.pack('<f',98)
            or int.from_bytes(regs[28:30],'little')!=sp):
        raise ValueError('Unexpected N15 registers')
    if mem[sp+1:sp+49]!=move.draft(True):
        raise ValueError('Unexpected N15 draft')
    return planner(mem,16,1)


def collect(report,meta,mem,r):
    t,pc,sp,commands,reads,depth,idx = meta
    at = t-C
    if t==x.MARK:
        report['home'] = move.check(mem,sp)['retained']
    if t in (move.M,C):
        assert (pc,sp,commands,reads,depth,idx)==(0x36304,move.eq.SP,7,68,0,2)
        assert mem[0x168b:0x1690]==bytes.fromhex('0000101000')
        assert mem[0x46a:0x472]==bytes(8) and mem[0x4ff:0x503]==bytes(4)
        head = mem[0x66a]
        assert head==mem[0x66b] and mem[0xc1]==0x98
        report['m' if t==move.M else 'c'] = [mem[0xa39],head,*mem[0x626:0x628]]
    if t==C:
        assert mem[0x4d0:0x4d2]==bytes(2) and int.from_bytes(mem[0x4f5:0x4f7],'little')==299
        assert mem[0x20f:0x217]==(14).to_bytes(4,'little')*2 and mem[0x21f:0x221]==bytes([255,0])
        report['bytes'] = planner(mem,16,1)
    if pc==move.START:
        assert (at,commands,reads,depth,idx)==(43068,8,119,0,3)
        assert entry(mem,r,sp)==report['bytes']
        report['start'] = at
    if t==C or pc==move.START:
        assert sha256(mem+r).hexdigest()==IMAGES[at]
    if pc==move.STOP:
        assert planner(mem,16,1)==report['bytes']
        report['end'] = at
    if pc==0x17076:
        assert not depth
        report['queue'].append([at,mem[0x168e],mem[0x168f]])
    if pc==0x31464:
        assert depth==1 and mem[0x168d:0x1690]==bytes([16,20,4])
        report['retire'] = at
    if pc==0xe61c and 'retire' in report:
        assert depth==1 and mem[0x168b:0x1690]==bytes([0,0,17,20,3])
        report['timer'] = [at,int.from_bytes(mem[0x88:0x8a],'little'),
                            int.from_bytes(mem[0x4ff:0x503],'little')]


def finish(report):
    assert report['home']==136 and report['m']==[55,39,68,56] and report['c']==[0,43,68,68]
    assert (report['start'],report['end'])==(43068,68094)
    assert report['queue']==[[70061,17,0],[70121,18,1],[70263,19,2],[70323,20,3]]
    assert report['retire']==71696 and report['timer']==[71911,32768,67232]
    return dict(build=2995,**report,images=IMAGES,conditional=True,
                physicalAcceptance=False,releaseProof=False)


def replay(*args):
    if not __debug__:
        raise ValueError('Enable assertions')
    result = dict(queue=[])
    class Observe(x.win.watch.Pause):
        def boundary(self,pc):
            if (self.cy in (x.MARK,move.M,C) or
                    self.cy>C and pc in (move.START,move.STOP,0x17076,0x31464,0xe61c)):
                collect(result,(self.cy,pc,self.sp,len(self.commands),len(self.reads),len(self.irq),self.idx),
                        bytes(self.mem),bytes(self.r))
                if 'timer' in result:
                    raise x.Finished
            return super().boundary(pc)
    try:
        x.win.simulate(*args,None,Observe)
    except x.Finished:
        return finish(result)
    raise AssertionError('No retirement')


if __name__=='__main__':
    print('WAIT_RXSTATE',json.dumps(replay(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
