"""Linked setup slices on #2943. No timing inference across omitted code.

Start with zero-filled BSS, valid stack and zero r1. Run the actual
peripheral initialization, duty clearing, lease/COMPB enable and watchdog
start separately. The intervening owner setup and other interrupts are
not simulated. Timer snapshots below are register inputs, not wall time.
"""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import sys
from zipfile import ZipFile

import g1_stream_linked as stream
from peripheral_fixture import ram_symbol


class StopSlice(Exception):
    pass


def observer(mod):
    class CPU(mod.CPU):
        stop = None

        def __init__(self,img):
            super().__init__(img)
            self.writes=[]
            self.resets=[]

        def boundary(self,pc):
            if pc==self.stop:
                raise StopSlice
            self.site=pc
            if self.stop is not None:
                self.irq_states.append(self.flag(7))

        def watchdog_reset(self):
            assert not self.flag(7)
            self.resets.append(self.cy)

        def write(self,a,v):
            self.writes.append((a,v,self.cy,self.flag(7),self.site))
            if a==0x7a:
                assert v==(0xd7 if self.stop is None else 0x97)
                self.mem[a]=v&~0x10  # ADIF acknowledged
            elif a in (0x35,0x38,0x3a):
                self.mem[a]&=~v  # W1C, no coincident edge injected
            elif a==0x46:
                # The isolated motion interpreter normally rejects this.
                # Only a single zero reset with a stopped clock is allowed.
                assert v==self.mem[0x45]==0 and not self.flag(7)
                assert sum(w[0]==a for w in self.writes)==1
                self.mem[a]=0
            else:
                super().write(a,v)

        def section(self,start,end):
            self.stop=end
            self.irq_states=[]
            sp,returns=self.sp,self.return_stack[:]
            self.writes=[]
            try:
                self.run(start,limit=500,resume=True)
            except StopSlice:
                assert self.sp==sp and self.return_stack==returns
                self.stop=None
                return
            raise AssertionError('missing setup boundary')

        def addr(self,key):
            return self.img.addr(ram_symbol(self.img,key))

        def values(self,a):
            return [w[1] for w in self.writes if w[0]==a]

    return CPU


def setup(c):
    img=c.img
    first=img.symbols['main']
    body=[p for p in sorted(img.code) if first<=p<first+img.sizes['main']]
    def sites(op,arg):
        return [p for p in body if img.code[p][1]==op and int(img.code[p][2][0],0)==arg]
    seed,=sites('out',0x28)
    sei=next(p for p in body if img.code[p][1]=='sei')
    masks=sites('sts',0x6e)
    init3,lease=sites('sts',0x71)
    init5,progress=sites('sts',0x73)
    unlock,enable=sites('sts',0x60)
    pwm=max(p for p in masks if p<progress)
    assert seed<init3<init5<sei<lease<pwm<progress<unlock<enable
    duty=c.addr('requestedDuty')
    count=img.sizes[ram_symbol(img,'requestedDuty')]
    assert count in (4,5) and not c.mem[c.addr('watchdogStarted')]
    assert img.code[seed-14][1]=='cli'
    c.section(seed-14,sei+2)
    assert c.flag(7) and c.values(0x46)==[0] and c.values(0x48)==[64]
    assert c.values(0x7a)==[0x97]
    assert c.values(0x45)==[0,3] and c.values(0x6e)==[0,1]
    assert all(c.values(duty+i)==[0] for i in range(count))
    assert c.values(c.addr('watchdogActive'))==[0]
    # Before admission there may already be a stale masked COMPB flag.
    c.mem[0x35]=7
    c.section(lease-4,pwm+6)
    assert not c.resets and c.flag(7) and c.mem[0x35]==3 and c.mem[0x91]==4
    assert c.values(0x71)==[0] and c.values(0x6e)==[1,5]
    assert c.values(c.addr('heaterLeaseReady'))==[1]
    assert [(a,v,i) for a,v,_,i,_ in c.writes if a==0x35 or a==0x6e and v==5]==[(0x35,4,0),(0x6e,5,0)]
    assert not c.mem[c.addr('watchdogActive')]
    return progress-8,enable+6


def watchdog(c,section):
    c.section(*section)
    active=c.addr('watchdogActive')
    watched=(0x129,0x128,0x3a,0x121,c.addr('watchdogStarted'),active,0x60)
    assert [(a,v,i) for a,v,_,i,_ in c.writes if a in watched]==[
        (0x121,0,0),(0x129,48,0),(0x128,212,0),(0x3a,2,0),(0x121,4,0),
        (c.addr('watchdogStarted'),1,0),(active,1,0),(0x60,24,0),(0x60,14,0)]
    start,finish=[t for a,v,t,i,pc in c.writes if a==0x60]
    assert c.flag(7) and len(c.resets)==1 and c.resets[0]<start<finish<=start+4
    assert c.irq_states[:2]==[1,1] and not any(c.irq_states[2:])
    assert c.get(0x128,2)==12500 and c.mem[0x73]==0
    return finish-start


# Actual heater PORT latch addresses and bit masks in ADC/PWM order.
ONE=(0x25,16)
BED=(0x2e,4)
PINS={'RF1000':(ONE,(0x102,32)), 'RF2000-X44':(ONE,BED),
      'RF2000':(ONE,(0x102,64),BED), 'RF2000v2':(ONE,(0x102,64),BED)}


def pwm_service(c,expected=()):
    pins=PINS[c.img.board]
    old=c.mem[0x48]
    c.writes=[]
    c.setflag(7,0)
    c.run(4*22)
    assert c.flag(7) and c.values(0x48)==[(old+64)%256]
    # Check every write. A later low must not conceal a transient high.
    high=[k for a,v,_,i,_ in c.writes for k,(port,mask) in enumerate(pins)
          if a==port and v&mask]
    assert high==list(expected)
    assert all(bool(c.mem[a]&mask)==(k in expected) for k,(a,mask) in enumerate(pins))


def cold(c,seed):
    # Two full heater periods, no foreground grant. Supply individual
    # completed conversions at the vector input. Timer3/5 snapshots are
    # spaced by 16 ticks per service. There is no ADC latency model here.
    pins=PINS[c.img.board]
    assert len(pins)*2==c.img.sizes['tempController']
    assert all(not c.mem[a]&mask for a,mask in pins)
    name,=[k for k in c.img.symbols if 'temperatureAdcChannels' in k]
    base=c.img.symbols[name]
    channels=c.img.flash[base:base+c.img.sizes[name]]
    assert channels[0]==13 and len(channels)>=len(pins)
    assert c.mem[0x48]==64 and seed in (64,95)
    c.mem[0x48]=seed
    c.mem[0x7b],c.mem[0x7c]=8,0x45
    duty=c.addr('requestedDuty')
    for i in range(256):
        pos=i//32%len(channels)
        assert c.mem[c.addr('temperatureAdcPosition')]==pos
        assert (c.mem[0x7b]&8 | c.mem[0x7c]&7)==channels[pos]
        assert c.mem[c.addr('pwm_count_heater')]==2*i%256
        c.put(0x94,16*i,2)
        if c.mem[c.addr('watchdogActive')]:
            c.put(0x124,16*i,2)
        c.mem[0x7a]=0x97
        c.put(0x78,512,2)
        pwm_service(c)
        assert c.mem[0x7a]==0xc7 and c.mem[c.addr('temperatureAdcCount')]==(i+1)%32
        assert not c.mem[0x71] and not any(c.mem[duty:duty+len(pins)])
        assert not c.mem[c.addr('heaterLeaseFailed')]
    assert c.mem[c.addr('pwm_count_heater')]==0 and c.mem[0x48]==seed
    for j in range(len(pins)):
        assert c.get(c.addr('temperatureAdcValues')+2*j,2)==2048
        assert c.mem[c.addr('heaterSampleState')+j]==3


def reserve(c,k):
    # SRAM scratch for the sample and observation, below stack and above
    # all statics. Let the linked reservation code obtain the actual ticket.
    ticket=0x1d00
    assert max(a+c.img.sizes.get(n,0)-0x800000 for n,a in c.img.symbols.items()
               if 0x800200<=a<0x802000)<ticket
    control=c.get(c.img.addr('tempController')+2*k,2)
    assert c.mem[control]==k and c.mem[control+1]!=0
    c.mem[ticket]=255
    c.setpair(24,control)
    c.setpair(22,ticket)
    c.setpair(20,ticket+16)
    entry,=[pc for name,pc in c.img.symbols.items() if name.startswith('TemperatureController::sampleForControl(')]
    c.run(entry)
    assert c.r[24]==1 and c.mem[ticket]==k and c.flag(7)
    assert c.get(ticket+1,2)==c.get(c.addr('heaterSampleStamp')+2*k,2)
    assert c.mem[c.addr('heaterSampleState')+k]==31 and c.minsp>ticket+64
    return ticket


def grant(c,k,ticket):
    c.setpair(20,ticket)
    c.r[24]=k
    c.r[22]=128
    c.writes=[]
    c.run(c.img.symbols['HAL::setHeaterDuty(unsigned char, unsigned char, HAL::HeaterSample*)'])
    assert c.flag(7) and c.minsp>0x1d40
    assert not any(v&mask for a,v,_,_,_ in c.writes for port,mask in PINS[c.img.board] if a==port)


def first_request(c,k,mode):
    duty=c.addr('requestedDuty')+k
    progress=c.addr('heaterGrantProgress')
    failed=c.addr('heaterLeaseFailed')
    # Isolate output admission from the rest of EEPROM setup.
    c.mem[c.addr('outputsAdmitted')]=int(mode!='blocked')
    ticket=reserve(c,k)
    if mode=='expired':
        c.mem[0x3a]=2
    if mode=='guard':
        c.put(0x124,12500-4,2)
    if mode=='stale':
        c.put(0x94,c.get(ticket+1,2)+6251,2)
    grant(c,k,0 if mode=='absent' else ticket)
    if mode!='live':
        assert not any(c.values(duty))
        assert not c.mem[duty] and not c.mem[progress] and not c.mem[0x71]
        assert c.mem[failed]==(mode in ('inactive','expired','guard')),mode
        pwm_service(c)
        return
    bit=2<<k
    assert c.get(0x98+2*k,2)==c.get(0x94,2)+12500
    assert c.mem[c.addr('heaterSampleState')+k]==5
    assert [(a,v,i) for a,v,_,i,_ in c.writes if a in (0x38,progress,duty,0x71)]==[
        (0x38,bit,0),(progress,1<<k,0),(duty,128,0),(0x71,bit,0)]
    assert not c.mem[failed]
    reused=deepcopy(c,{id(c.img):c.img})
    grant(reused,k,ticket)
    assert not reused.values(duty) and not reused.values(0x71) and not reused.values(0x98+2*k)
    # From the same live state expire each independent timer before
    # the very first PWM edge. Catch any transient high as well.
    for register,value in ((0x38,bit),(0x3a,2),(0x94,c.get(0x98+2*k,2)-4),(0x124,12500-4)):
        trial=deepcopy(c,{id(c.img):c.img})
        trial.put(register,value,2 if register in (0x94,0x124) else 1)
        pwm_service(trial)
        assert trial.mem[failed] and not trial.mem[duty] and not trial.mem[0x71]
    pwm_service(c,(k,))
    assert not c.mem[failed] and c.mem[duty]==128


def check(source,archive,board):
    assert sha256(archive.read_bytes()).hexdigest()==os.environ['ZIP_SHA']
    with ZipFile(archive) as z:
        for path in ('summary.json','task0032/irq-cpu.json','task0032/linked-transport.json',
                     board+'/symbols.txt',board+'/disassembly.txt'):
            assert (source/path).read_bytes()==z.read(path)
    mod,img,summary,*_=stream.load_inputs(source,archive,board)
    assert summary['sha']==os.environ['TARGET_SHA']
    cpu=observer(mod)
    for seed in (64,95):
        for active in (False,True):
            c=cpu(img)
            section=setup(c)
            if active:
                assert watchdog(c,section)==3
            cold(c,seed)
            assert c.mem[c.addr('watchdogActive')]==active
            assert len(c.resets)==int(active)
            modes=('live','absent','blocked','guard','expired','stale') if active else ('inactive',)
            for k in range(len(PINS[board])):
                for mode in modes:
                    first_request(deepcopy(c,{id(img):img}),k,mode)
    print('STARTUP',board,'coldServices=1024','requests',14*len(PINS[board]),
          'blockedEdges',8*len(PINS[board]),'liveEdges',2*len(PINS[board]),'releaseProof=False')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source,archive,board=sys.argv[1:]
    check(Path(source),Path(archive),board)
