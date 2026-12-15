#!/usr/bin/env python3
"""Directed regression for a completed binary frame rejected by real sticky RX loss.

Synthetic observer states: the actual linked overcredit replay must still
witness the ISR loss, terminal latch and all existing mesh/credit assertions.
"""
from pathlib import Path
from types import SimpleNamespace
import sys
import struct
# Imported project modules must not dirty the canonical host-test checkout.
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools/task0032'))
from command_foreground import CommandForeground, checked_frames, acknowledgements
from mesh_live_linked import OvercreditWitness, transport_terminal_owner

class CPU:
    def __init__(self):self.mem=bytearray(0x2200)
    def get(self,a,n=1):return int.from_bytes(self.mem[a:a+n],'little')
    def put(self,a,v,n=1):self.mem[a:a+n]=v.to_bytes(n,'little')
    def flag(self,n):return False

def fixture(size):
    c=CPU()
    clock=SimpleNamespace(now=lambda:200,vector=None,instruction_pc=0x100,
        rx_active={},rx=SimpleNamespace(pending_read=None,dropped=[],
        reads=[dict(status=0)]*(30+size)),tx=None)
    cmd=CommandForeground.__new__(CommandForeground)
    fg=SimpleNamespace(c=c,clock=clock,commands=cmd,rx_reads=[None]*30,rx_base=0x300,rx_size=size)
    cmd.fg=fg;cmd.c=c;cmd.clock=clock
    cmd.queue=0x500;cmd.session=0x600;cmd.ack=0x620;cmd.recovery=0x640;cmd.checked=0x660;cmd.frame=0x700
    cmd.lines=(1,2,3,4);cmd.mode='binary-v2';cmd.motion_x=cmd.motion_e=None
    cmd.input_frames=checked_frames(cmd.lines,cmd.mode)
    cmd.admitted=[dict(line=1),dict(line=2)]
    cmd.staged=list(cmd.admitted);cmd.cleared=list(cmd.admitted)
    cmd.published=[dict(line=i,payloadHex=acknowledgements((i,)).hex()) for i in (1,2)]
    cmd.executed=list(cmd.admitted);cmd.retired=list(cmd.admitted);cmd.frames=[{},{}]
    cmd.frame_rejection=None
    c.put(cmd.session,2,4);c.put(cmd.ack,2,4);c.put(cmd.checked,2)
    c.mem[cmd.frame+5:cmd.frame+15]=cmd.input_frames[2];c.put(cmd.frame,10);c.put(cmd.frame+2,1)
    ptr=cmd.queue
    c.mem[ptr:ptr+10]=struct.pack('<HHHHH',0x1085,0,3,0,21)
    w=OvercreditWitness.__new__(OvercreditWitness)
    w.fg=fg;w.frames=cmd.input_frames;w.loss=None;w.rejected=[]
    w.loss_addr=0x410;w.terminal_addr=0x411;w.offset=0x800
    cmd.frame_rejection=w.reject_frame_after_loss
    d=cmd.capture_frame(ptr)
    return c,clock,cmd,w,d

def lose(c,clock,w,head=29):
    cursor=w.fg.rx_base+w.fg.rx_size
    c.put(cursor,head);c.put(cursor+1,30)
    c.put(w.loss_addr,1);clock.vector=25;clock.now=lambda:190
    w.store(w.loss_addr,1)
    clock.vector=None;clock.now=lambda:200

def reject(action):
    try:action()
    except AssertionError:return
    raise AssertionError('invalid observer state accepted')

def owner_controls():
    name='serviceTransportFailure() [clone .lto_priv.1]'
    owner='Printer::stopForForegroundFault(Printer::ForegroundFault)'
    img=SimpleNamespace(symbols={name:0x100,owner:0x200},sizes={name:0x40,owner:0x60},
                        code={0x110:(4,'call',('0x200',),'')})
    c=SimpleNamespace(img=img,return_stack=[0x114])
    assert transport_terminal_owner(c,0x108)==name
    assert transport_terminal_owner(c,0x210)==owner
    img.code={0x112:(2,'rcall',('.+236',),'')}
    assert transport_terminal_owner(c,0x210)==owner
    img.code={0x110:(4,'call',('0x300',),'')}
    reject(lambda:transport_terminal_owner(c,0x210))
    img.code={0x110:(4,'call',('0x200',),'')}
    for stack in ([],[0x300],[0x116],[0x140]):
        c.return_stack=stack
        reject(lambda:transport_terminal_owner(c,0x210))
    c.return_stack=[0x114]
    reject(lambda:transport_terminal_owner(c,0x260))
    reject(lambda:transport_terminal_owner(c,0x300))
    mesh='EEPROM::serviceMeshIO(bool)'
    img.symbols[mesh]=0x300
    img.sizes[mesh]=0x40
    img.code[0x310]=(4,'call',('0x200',),'')
    reject(lambda:transport_terminal_owner(c,0x210,caller=mesh))
    c.return_stack=[0x314]
    assert transport_terminal_owner(c,0x210,caller=mesh)==owner
    reject(lambda:transport_terminal_owner(c,0x210))
    print('Transport terminal owner: inlined/direct/relative call PASS; 9 invalid owners rejected')


def check(size):
    c,clock,cmd,w,d=fixture(size)
    # Ordinary admission retains the original strict oracle.
    cmd.admitted.append(cmd.command(d['address']))
    c.put(cmd.ack,3,4);c.put(cmd.ack+4,1)
    cmd.check_frame_publication(d)
    assert not w.rejected

    c,clock,cmd,w,d=fixture(size)
    lose(c,clock,w)
    assert w.loss['ringCount']==size-1
    cmd.check_frame_publication(d)
    assert d['rejectedAfterLoss'] and len(w.rejected)==1
    assert len(cmd.admitted)==2 and c.get(cmd.session,4)==2
    w.verify_rejected_frames(acknowledgements((1,2)))
    reject(lambda:w.verify_rejected_frames(acknowledgements((1,2,3))))
    reject(lambda:cmd.check_frame_publication(d))

    for mutation in ('no-hook','no-loss','cleared-loss','already-terminal',
                     'no-full-ring','committed-line','staged-ack','published-ack',
                     'execution','queue-index','wrong-frame'):
        c,clock,cmd,w,d=fixture(size)
        if mutation=='no-full-ring':
            # Real first-loss hook must still prove full software ring.
            c.put(w.loss_addr,1);clock.vector=25
            reject(lambda:w.store(w.loss_addr,1))
            continue
        if mutation!='no-loss':lose(c,clock,w)
        if mutation=='no-hook':cmd.frame_rejection=None
        elif mutation=='cleared-loss':c.put(w.loss_addr,0)
        elif mutation=='already-terminal':c.put(w.terminal_addr,3)
        elif mutation=='committed-line':c.put(cmd.session,3,4)
        elif mutation=='staged-ack':cmd.staged.append(dict(line=3))
        elif mutation=='published-ack':cmd.published.append(dict(line=3,payloadHex=''))
        elif mutation=='execution':cmd.executed.append(dict(line=3))
        elif mutation=='queue-index':c.put(cmd.queue+91,1)
        elif mutation=='wrong-frame':d['rawFrameHex']='00'
        reject(lambda:cmd.check_frame_publication(d))
    c,clock,cmd,w,d=fixture(size);lose(c,clock,w)
    cmd.check_frame_publication(d)
    cmd.executed.append(dict(line=3))
    reject(lambda:w.verify_rejected_frames(acknowledgements((1,2))))
    if size==256:
        # A full 127-byte host window still leaves 128 usable RX slots.
        c,clock,cmd,w,d=fixture(size)
        reject(lambda:lose(c,clock,w,head=30+127))
    print(f'RX{size} overcredit observer: admission and witnessed rejection PASS; {14+int(size==256)} negative states rejected')

if __name__=='__main__':
    owner_controls()
    for size in (128,256):
        check(size)
