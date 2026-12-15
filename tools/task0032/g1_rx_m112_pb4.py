#!/usr/bin/env python3
"""Independent RF2000 replay check from serial dispatch through the first low PB4 latch.

Pass the bound meter, archive and g1_rx_m112.py --pb4 output (7640, 0, --feed 75)."""
from copy import deepcopy
from pathlib import Path
import hashlib, json, struct, sys
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError('Assertions required')
meter,archive,stream=map(Path,sys.argv[1:4])
sys.path.insert(0,str(meter/'tools/avr-motion-diagnostics'))
from linked_motion import Image
root=Path(__file__).parent
def sha(data):
    return hashlib.sha256(data).hexdigest()

def evidence(path):
    line=path.read_text().splitlines()
    witness,=[json.loads(s[8:]) for s in line if s.startswith('Witness ')]
    return json.loads(line[-1]),witness

doc,w=evidence(stream)
assert doc['sources']=={p.name:sha(p.read_bytes()) for p in (root/'g1_rx_m112.py', *sorted((meter/'tools/task0032').glob('*.py')))}
# Static independently extracted ELF and call-site pins for each build.
# Include calls both above and below 64 KiB. AVR stores return word addresses.
pins={
    '248fdb4d20639d72e07b82ef6e265c29e270464a':(
        '739412ba90abb2d82987e0940edf8ffb49cdc800e8b56cacfcd8e598c1f0af1f',
        'ceed04314283535668ee5d04997ff87527c7703653423b31f1612ced61cca371',
        0x219f4,0x1e76c,0x1886a,0x1aec0,0x19e8e,8129535,115,329),
    '8e271144f8f29182ad297401c0c6c03137d77967':(
        '218e5d10d02d2ff7069dbc5c5637a94902494c4995a930bee5ef526c8bb147d5',
        '34e140e06eb34ddf019169dd045245c93867eef92e269621aba5c9098000c7b1',
        0x224c6,0x1e76c,0x2a736,0x2cd70,0x2bd54,8135819,138,249),
    'f79b3a1a2a81e1ac013421d4a03aaa8d055ff775':(
        'bfff8c566c32400dfcf06a1b208b119b4d339819c728035c8ada2fd8e0f9bdf1',
        '8b2c429282b8b36452227defb301ddc8e65e8df6c865c2c3d00858ed08bb8693',
        0x7f1a,0x1e76c,0x28524,0x2ab74,0x29b42,8134311,113,460),
    '78ed867e0081e759f50866adb9c38223bc86d8eb':(
        '1a03924dd3b1b2146d18615c6cd507398bcc3ee22754cd83c9b78c24095ea7fe',
        '5f7d894124dec3997167cd20464c82bee308e9716088b70df16d1d4b7d5fb355',
        0x7f1a,0x1e76c,0x28524,0x2ab74,0x29b42,8146554,115,167),
    '3b00ddfde62dabbedc378aaec908ef78d64f8835':(
        'e4b3056464a56b0ebdde4292ab8ee0b6d0d487c276bd3ba3df6cd86f2bc6ec25',
        'f6842e1f76c6093832fbc611a924a579b5258ecc85e1796ec10bd83ad273a025',
        0x7268,0x344bc,0x134c4,0x15b14,0x14ae2,8146554,115,167),
}
digest,elf_digest,entry,reset,fail,caller,guard,at,peak,gap=pins[doc['sha']]
assert doc['archive']==sha(archive.read_bytes())==digest
assert not doc['releaseProof'] and (doc['comments'],doc['offset'],doc['feed'])==(7640,0,75)
assert w['pc']==hex(entry) and w['cycle']==at and w['rawReturn']==hex(reset+18)
assert w['masked'] and w['lossFlags']==w['terminal']==w['heaterLeaseFailed']==0
assert w['rxBytes']==w['consumed']==7758 and len(w['grants'])==len(w['watchdog'])==5
assert w['active'][-1]=='GCodeInput::readFrame()'
r,=doc['rows']
with ZipFile(archive) as z:
    elf=z.read('RF2000/build/Repetier.ino.elf')
    assert doc['elf']==sha(elf)==elf_digest
    assert b'#define X4_PIN 10' in z.read('RF2000/build/sketch/Pins.h')
# Locate the executable .text in the AVR ELF, independent of disassembly.
assert elf[:6]==b'\x7fELF\x01\x01'
sh=struct.unpack_from('<I',elf,32)[0]
width,count,strings=struct.unpack_from('<HHH',elf,46)
sections=[struct.unpack_from('<10I',elf,sh+width*i) for i in range(count)]
so,sz=sections[strings][4:6]
text,=[s for s in sections if elf[so+s[0]:so+sz].split(b'\0',1)[0]==b'.text']
assert text[3]==0
flash=elf[text[4]:text[4]+text[5]]
img=Image(archive,'RF2000')
assert bytes(img.flash[:len(flash)])==flash
assert img.symbols['Commands::emergencyStop()']==entry
assert img.find('::resetFromSerial()')==reset and img.find('::failHeaterLease()')==fail
assert img.code[fail+10][:3]==(2,'cbi',('0x05','4'))

def call(at_pc,target):
    assert img.code[at_pc][:3]==(4,'call',(hex(target),))
    assert 0<=target<0x40000 and target%2==0
    return struct.pack('<HH',0x940e|(target>>17),(target>>1)&65535)

for addr,code in ((caller,call(caller,reset)),
                  (reset,bytes.fromhex('cf93cfb7f894')+call(reset+6,guard)+
                   bytes.fromhex('811102c0')+call(reset+14,entry)),
                  (entry,bytes.fromhex('9fb7f8948091230b8150863080f010925505')+call(entry+18,fail)),
                  (fail,bytes.fromhex('81e08093720810927e052c98'))):
    assert flash[addr:addr+len(code)]==code,(hex(addr), flash[addr:addr+len(code)].hex(),code.hex())
# Boundary entering each instruction and the boundary after CBI.
pc_sequence=[entry+i for i in (0,2,4,8,10,12,14,18)]+[fail+i for i in (0,2,6,10,12)]
durations=[1,1,2,1,1,1,2,5,1,2,2,2]
assert [img.code[k][1] for k in pc_sequence[:-1]]==[
    'in','cli','lds','subi','cpi','brcs','sts','call','ldi','sts','sts','cbi']
def stack_after_call(before,after,ret):
    assert after['sp']==before['sp']-3
    assert after['returns']==before['returns']+[ret]
    assert after['stack']==(ret//2).to_bytes(3,'big').hex()+before['stack']
    assert after['cycle']==before['cycle']+5

def check(obs):
    assert obs['status']=='entered' and obs['ordinaryFrame'] and obs['heaterHigh']
    assert (obs['start'],obs['entry'],obs['last'])==(8064000,at,8071656)
    assert obs['entryPc']==hex(entry) and obs['serialCall']==hex(reset+14)
    assert (obs['latency'],obs['peak'],obs['gap'],obs['unread'])==(at-8064000,peak,gap,0)
    seq=obs['boundaries']
    assert seq[0]['pc']==reset and seq[0]['returns'][-1]==caller+4
    assert seq[0]['stack'].startswith(((caller+4)//2).to_bytes(3,'big').hex())
    assert [v['pc'] for v in seq[:5]]==[reset,reset+2,reset+4,reset+6,guard]
    assert all(not v['sreg']&128 for v in seq[3:])
    assert seq[-15]['pc']==reset+10 and seq[-14]['pc']==reset+14
    assert bytes.fromhex(seq[-14]['regs'])[24]==0
    trace=seq[-13:]
    assert [v['pc'] for v in trace]==pc_sequence
    start=trace[0]['cycle']
    stack_after_call(seq[-14],trace[0],reset+18)
    stack_after_call(trace[7],trace[8],entry+22)
    assert start==obs['entry'] and trace[-1]['cycle']==obs['firstLow']
    assert [b['cycle']-a['cycle'] for a,b in zip(trace,trace[1:])]==durations
    for i,v in enumerate(trace):
        assert v['active'] and v['vector'] is None and not v['peripheral']
        assert not (v['sreg']&128 or v['terminal'] or v['loss'])
        assert v['cycle']-v['cpuCycle']==start-trace[0]['cpuCycle']
        assert v['t1Due']==trace[0]['t1Due']
        assert v['ddrb']==trace[0]['ddrb'] and v['ddrb']&16
        assert v['portb']==(trace[0]['portb']^(16 if i==12 else 0))
        assert bool(v['portb']&16)==(i<12)
        assert v['mask3']==2 and v['duty']==255
        assert v['watchdogActive']==int(i<7) and v['heaterLeaseFailed']==int(i>=10)
        if i>=11:assert not v['grant']
        base=trace[0 if i<8 else 8]
        assert all(v[f]==base[f] for f in ('sp','stack','returns'))
        for k,t in enumerate(v['timers']):
            assert t['cycle']==v['cycle']
            assert t['counter']==v['cycle']//(64 if k==0 else 256)%(256 if k==0 else 65536)
            assert t['ocr']==trace[0]['timers'][k]['ocr']
        assert v['timers'][1]['ocr'][0]==w['grants'][-1]['deadline']
        assert v['timers'][2]['ocr'][0]==w['watchdog'][-1]['deadline']
        assert not any(t['flags']&2 for t in v['timers'][1:])
        assert bytes.fromhex(v['regs'])[1]==0
    assert bytes.fromhex(trace[3]['regs'])[24]==0
    assert bytes.fromhex(trace[5]['regs'])[24]==255 and not trace[5]['sreg']&1
    assert bytes.fromhex(trace[9]['regs'])[24]==1
    rise,fall=obs['gpio']
    assert rise[0]<start and rise[1]==0x25 and not rise[2]&16 and rise[3]&16
    assert obs['postEntryGpio']==[fall]
    assert fall==[obs['firstLow'],0x25,trace[-2]['portb'],trace[-1]['portb']]
    return dict(firstLow=fall[0],cyclesAfterEntry=fall[0]-start,cyclesFromWire=fall[0]-obs['start'],
                cyclesFromComplete=fall[0]-obs['last'],gpio=obs['gpio'],cbi=hex(trace[-2]['pc']),
                entryStack=trace[0]['sp'],afterCallStack=trace[8]['sp'],timer1Due=trace[0]['t1Due'])
result=check(r)
bad=[]
for path in [('firstLow',),('entry',),('postEntryGpio',0,1),('gpio',1,3),
             ('boundaries',-13,'pc'),('boundaries',-2,'cycle'),('boundaries',-3,'ddrb'),
             ('boundaries',-2,'portb'),('boundaries',-5,'sp'),('boundaries',-4,'watchdogActive'),
             ('boundaries',-1,'heaterLeaseFailed'),('boundaries',-1,'timers',1,'counter'),
             ('boundaries',-7,'sreg'),('boundaries',-2,'returns',-1)]:
    sample=deepcopy(r)
    v=sample
    for key in path[:-1]:v=v[key]
    v[path[-1]]^=128 if path[-1]=='sreg' else 1
    try:check(sample)
    except AssertionError:bad.append(path)
    else:raise AssertionError(('accepted change',path))
print(json.dumps(dict(**result,rejected=len(bad),sha=doc['sha'],elf=doc['elf'],capture=sha(stream.read_bytes()),
                      releaseProof=False),indent=2))
