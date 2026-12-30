"""X44 #2995. Verified entries around B30107 and B30303, N139 through N158."""
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxslowcut as prior, wait_rxtailx as motion, wait_rxtailgrid as grid

turn,p,date = prior.prior,prior.p,prior.date
INPUTS = {
    'SLOWCUT':'0a4a649c80237395736fc7b3bb7b3dbdfb04e80093c9406ddba47543df6aa992',
    'TAILGRID':'6a53e99606c63600503ec34a989660aaba2e14832739e9bd26163d43510f6fbb',
}
TICKS = (30107,30303)
TARGETS = (35775,35800)
EXTRA = (13179123,13292392,14342177)
DEPTHS = dict(minimum=29,last=36,removed=14,published=20,
              windows=[30,30,30,31,31,31,31,32,32,33,33,33,34,34,34,35,35,36,36,36])
FIRST = (13183006, 13292802, 13375588, 13458174, 13561339, 13653726, 13723321, 13809509, 13883015, 13953062, 14034310, 14115354, 14189380, 14264081, 14346172, 14422552, 14502423, 14584626, 14664147, 14739060)
STEPS = (4094, 4122, 4144, 4167, 4194, 4217, 4234, 4255, 4273, 4290, 4310, 4330, 4348, 4366, 4387, 4405, 4425, 4445, 4466, 4484)
CUTS = (13182954, 13288889, 13371220, 13457799, 13560902, 13650546, 13719433, 13805682, 13879539, 13949164, 14031211, 14112969, 14186680, 14260381, 14346146, 14420473, 14502017, 14581766, 14663103, 14735289)
HEADS = (13277923, 14019011)
PINS = {
    13277923:(0x36304,8687,'9eca8908de8dea317b91e75e40939a0fcc25c283db74f00fc1d38e00f1b44982'),
    14019011:(0x36304,8687,'743a99a9ebab6cea2e5a8c63169288cb6d49c2a393dbe72c0bd024eba78876a1'),
    13182954:(0x3456e,8612,'3d8a999ccd2201a33598119a207d88763e876850f2a66842227c739abb9cf361'),
    13288889:(0xd4ca,8659,'b0a0028ea7b661bb41d5ed48c7c664b3a9bbe3e58eb6575570b8814128bba563'),
    13371220:(0xd4ba,8623,'79b22497e32f019ab4bba9df5005ac0e3eccd02164fa01f2b1de7d7e2c7c9d1b'),
    13457799:(0x6694,8604,'23aaa5c0bf358eca6a118cb0c402048d0208211ca2086d94c7b5601994f57b9e'),
    13560902:(0x2789a,8602,'8dfb6828e038bbd6b5ee682879ba6f4cb181223dce97e1aad38d9cd9a8973f8e'),
    13650546:(0xf064,8607,'385b52c7ea4a7649e6e7245395f648403b42e0a8640810f42b7b3caef92a6c82'),
    13719433:(0x36414,8687,'ad8c98d6bc4487e027b5ace6e36185b66cf30c5b2dcbb5389a730e5ab5060228'),
    13805682:(0x36414,8687,'55b3e29dc29ff3366cd38ae04b3be3b7bf36c1745fd79e5bc187e00dc07598fe'),
    13879539:(0x342ee,8612,'1af6d4bb6ac4666e0920c80cf10bdb7182c491d25dfeb384f27c41f472a94238'),
    13949164:(0x7126,8683,'945874dd60f0602f9fabd785a0da2acacc5df046561832665fd73ec7620583ce'),
    14031211:(0x3ba18,8592,'4c6b6a6f70ff2420017481ce3f0d0f1e09fb0c0f8384fc3d2d565de1a98b79f7'),
    14112969:(0x24586,8609,'300fb74492c15f5f7f22f488ef42c624deec1211796342acc48f3dbf0e1e0285'),
    14186680:(0x6668,8604,'c3a1214f8cf6d2738f4ad79d61628bbfafcc44584b525dfe4ad617e081256cc0'),
    14260381:(0xf06a,8607,'6297c67a28687b32085ea1c9cbd234ec5fbb50e84f73808f2a50b4319ab70322'),
    14346146:(0x3bc68,8606,'306a208a6e47e7abc9292e0ea36e8c71c7686bc630812ec4e7226e82d14c8f9f'),
    14420473:(0x34454,8612,'b19c4e2e496fde035d43f2a62acaad9f4f4bfd680a7f7a7db24441f2881b7e88'),
    14502017:(0x6692,8607,'3463b160aa060fe3303da2f6488e62d5656e85ea8c9f60fa3e9d752cf9c04bfa'),
    14581766:(0x3bb06,8589,'883be3b16f905b12fc03c08ef43795fa0986256bfe58546528e733d2144c2504'),
    14663103:(0x66b4,8607,'88b0dac8d5f473a8fa14a68ab69ec14363813b4280707f7c9155a1e0126b8f2a'),
    14735289:(0x341ea,8683,'96156add76b6f762e8bbc14cc22b0474458d3d61cc0fc3ce2edda87146b92b67'),
    13179123:(0x2a04e,8656,'12ef78a089ac83eb76b213f4e06e7b01fec1d1a5b8e13be421e3360e8c00b6ec'),
    13292392:(0x6656,8609,'8f2d0d21fb0c9ca9b388446ff6adea981026523ed192fb2aebf2d35a82899d6a'),
    14342177:(0xd4f4,8659,'33c656f1d589e4585e59dbb713f402355b7e9f6f790ed4826aa2fe041f379d4c'),
}
# RX packet, completed X, next T1, B, O, commands, UCSR0B, occupancy.
CLOCKS = {
    13182954:(139,4094,13185145,13185754,13189786,127,0x98,30),
    13288889:(140,4122,13290588,13292250,13304474,127,0xb8,30),
    13371220:(141,4144,13373338,13374170,13386394,128,0xb8,31),
    13457799:(142,4167,13459991,13460186,13468314,130,0x98,31),
    13560902:(143,4194,13562535,13562586,13566618,131,0x98,31),
    13650546:(144,4217,13652803,13652698,13664922,132,0xb8,31),
    13719433:(145,4234,13721686,13722330,13730458,132,0xb8,32),
    13805682:(146,4255,13807943,13808346,13812378,133,0xb8,32),
    13879539:(147,4273,13881795,13882074,13894298,135,0xb8,32),
    13949164:(148,4290,13951421,13951706,13959834,135,0xb8,33),
    14031211:(149,4310,14033476,14033626,14041754,137,0xb8,33),
    14112969:(150,4330,14115226,14115546,14123674,138,0xb8,33),
    14186680:(151,4348,14188936,14189274,14189210,139,0xb8,34),
    14260381:(152,4366,14262646,14263002,14271130,140,0xb8,34),
    14346146:(153,4387,14348485,14349018,14353050,141,0x98,35),
    14420473:(154,4405,14422730,14422746,14434970,142,0xb8,35),
    14502017:(155,4425,14504343,14504666,14516890,143,0x98,35),
    14581766:(156,4445,14584019,14582490,14582426,144,0xb8,36),
    14663103:(157,4466,14665422,14664410,14664346,145,0x98,36),
    14735289:(158,4484,14737541,14738138,14746266,146,0xb8,36),
    13179123:(139,4093,13181240,13181658,13189786,126,0xb8,30),
    13292392:(140,4123,13294582,13292250,13304474,128,0x98,30),
    14342177:(153,4386,14344441,14344922,14353050,140,0xb8,35),
}


def observe(args,save,times,stop):
    """Reuse the checked TURN and SLOW history. Later entries use the current ring line."""
    watch = p.r.j.cut.wake.state.x.win.watch
    stamps = {}
    class Capture(watch.Pause):
        def boundary(self,pc):
            t = self.cy-p.C
            if t in times and not self.irq and self.flag(7) and not self.skip:
                model = times[t]
                start = model.RING.start
                n = (self.mem[0x168d]-5-start)%40+start
                with patch.object(turn.h,'slot',model.slot):
                    stamps[t] = turn.h.sample(self,pc,n)
                save(t,bytes(self.mem)+bytes(self.r))
            return super().boundary(pc)
    with patch.object(watch,'Pause',Capture):
        head,earlier,old,rows = turn.observe(args,save,turn.PINS|prior.PINS,stop)
    if stamps.keys()!=times.keys():
        raise ValueError('Missing entry at an open foreground boundary')
    return head,earlier,old,rows,stamps


def table(image,model,previous):
    if len(image)!=8736 or sha256(image).hexdigest()!=previous.PINS[model.AT][-1]:
        raise ValueError('Different source memory and registers')
    n0 = model.RING.start
    step = previous.STEPS[-1]
    if model.AT!=previous.CUTS[-1] or previous.motion.locate(step)!=(n0,0):
        raise ValueError('Unbound source line')
    rows = {n:model.descriptor(image,n) for n in model.RING}
    active = bytearray(rows[n0])
    plan = model.plan(n0)
    if int.from_bytes(active[60:64],'little')!=plan['last']-step:
        raise ValueError('Different remaining length')
    active[60:64] = plan['dx'].to_bytes(4,'little')
    rows[n0] = bytes(active)
    if sha256(b''.join(rows.values())).hexdigest()!=model.TABLE:
        raise ValueError('Different ordered table')
    for n,raw in rows.items():
        plan = model.plan(n)
        model.validate_slot(raw,n,plan['dx'])
        if n in previous.motion.RING:
            assert plan==previous.motion.plan(n)
    return rows


def correction(data,start,end,expected):
    flag,selected,ret,up,command = expected
    edges = [tuple([t-p.C,*row]) for t,*row in data['pulses']
             if start<t-p.C<=end and row[0]==2]
    down = up+84
    if edges!=[(up,2,False,True,0x311ea,command),(down,2,False,False,0x3129a,command)]:
        raise ValueError('Different Z correction')
    timer = [[t-p.C for t in entry] for entry in data['rows']['17']
             if entry[1]-p.C<up<down<entry[-1]-p.C]
    if timer!=[[flag,selected,ret]]:
        raise ValueError('Z correction outside the expected Timer1 service')
    return dict(flag=flag,selected=selected,end=ret,up=up,down=down)


def observed(directory,rows,ticks,base,depth,expected,after):
    result = turn.observed(directory,rows,ticks,base,depth)
    windows = result[0]
    actual = p.r.j.v.host.actual
    checks = [correction(actual.load(directory/f'pause-{ms}.json',pin),base,windows[-1][-1],expected)
              for ms,(pin,_) in actual.PINS.items()]
    assert len(checks)==4 and checks==[checks[0]]*4
    z = checks[0]
    i = after-windows[0][0]
    assert 0<=i<len(windows)-1 and windows[i][-1]<z['flag']<z['up']<z['down']<z['end']<windows[i+1][1]
    return (*result,z)


def history(args,postfg,morecut,morespan,turngrid,directory,shiftgrid,times,sources,stop):
    images = {}
    def capture(at,raw):
        if at in (*sources,prior.motion.AT,turn.motion.AT,turn.h.BASE,turn.h.START):
            images[at] = raw
    *values,stamps = observe(args,capture,times,stop)
    start = turn.finish(*values,images,postfg,morecut,morespan,turngrid,directory)
    previous = prior.finish(start,values[-1],images[prior.motion.AT],shiftgrid,directory)
    return previous,stamps,images


def verify(row,descriptors):
    at = row['at']
    if at not in CLOCKS:
        raise ValueError('Unknown entry')
    clock = CLOCKS[at]
    packet = clock[0]
    targets = prior.TARGETS if packet==139 else TARGETS
    samples = 1 if packet==139 else 2 if packet<=148 else 0
    return turn.opening(row,PINS[at],clock,FIRST[packet-139],samples,targets,descriptors,motion,
                        4 if at==EXTRA[1] else 0,correction=-1-int(packet>=156),origin=-1)


def finish(previous,stamps,image,tailgrid,directory):
    if not __debug__:
        raise ValueError('Enable assertions')
    if sha256(('WAIT_RXSLOWCUT '+p.line(previous)+'\n').encode()).hexdigest()!=INPUTS['SLOWCUT']:
        raise ValueError('Different SLOWCUT history')
    clock = p.fg.s.load('TAILGRID',tailgrid.read_bytes(),INPUTS['TAILGRID'])
    assert previous['cuts'][-1]['at']==motion.AT==prior.CUTS[-1]
    assert previous['cuts'][-1]['queue'][-1]==previous['depths']['last']==30
    assert previous['windows'][-1][-1]<clock['start']<CUTS[0]<date(TICKS[0])
    assert clock['first']==list(FIRST)==list(grid.TIMES)
    assert clock['through']==grid.END and clock['ticks']==[[k,date(k),c]
                    for k,c in zip(TICKS,(349,342),strict=True)]
    assert set(CLOCKS)==set(CUTS)|set(EXTRA) and set(PINS)==set(CLOCKS)|set(HEADS)
    assert set(PINS)<=stamps.keys() and all(stamps[at]['at']==at for at in PINS)
    raw = table(image,motion,prior)
    rows = [verify(stamps[at],raw) for at in CUTS]
    assert [r['packet'] for r in rows]==list(range(139,159))
    assert tuple(r['step'] for r in rows)==STEPS
    assert [motion.bind(r) for r in rows]==[motion.trajectory(n) for n in range(139,159)]
    assert tuple(motion.WINDOWS[r['packet']][0]-1 for r in rows)==STEPS
    heads = [turn.dispatcher(stamps[at],PINS[at],2-2*i,TARGETS,rows[1+9*i]['reads'])
             for i,at in enumerate(HEADS)]
    windows,depths,service,grants,z = observed(directory,rows,TICKS,motion.AT,30,
                                     (14565089,14565089,14567087,14566003,143),155)
    assert depths==DEPTHS
    assert grants==[(13256060,TARGETS[0])] and grants[0][0]<HEADS[0]
    assert all(r[-1]-r[1]<=a[-1] for r,a in zip(service,clock['ticks'],strict=True))
    assert rows[0]['nextB']==date(TICKS[0])==FIRST[0]+2748<windows[0][-1]<HEADS[0]<CUTS[1]
    assert windows[9][-1]<date(TICKS[1])<service[1][-1]<HEADS[1]<CUTS[10]
    assert windows[-1][-1]<grid.END
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=INPUTS,table=motion.TABLE,source=motion.AT,dispatchers=heads,
                cuts=rows,windows=windows,depths=depths,ticks=service,grants=grants,correction=z,
                extra=[verify(stamps[at],raw) for at in EXTRA])


def run(postfg,morecut,morespan,turngrid,directory,shiftgrid,tailgrid,*args):
    previous,stamps,images = history(args,postfg,morecut,morespan,turngrid,directory,shiftgrid,
                                     dict.fromkeys(PINS,motion),(motion.AT,),14833753)
    return finish(previous,stamps,images[motion.AT],tailgrid,directory)


if __name__=='__main__':
    print('WAIT_RXTAILCUT',p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
