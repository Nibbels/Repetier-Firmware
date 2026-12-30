"""X44 #2995. Verified entries in a full queue, with one observed Z correction."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnexttailcut as prior, wait_rxfullx as motion, wait_rxfullgrid as grid

tail,turn,p,date = prior.prior,prior.turn,prior.p,prior.date


@dataclass(frozen=True)
class Block:
    """One bounded sequence of RX packets starting from the previous source image."""
    name: str
    previous: object
    motion: object
    grid: object
    inputs: dict
    first: tuple
    steps: tuple
    cuts: tuple
    heads: tuple
    pins: dict
    clocks: dict
    ticks: tuple
    targets: tuple
    grant: int
    samples: tuple
    depth: dict
    origin: int
    change: int
    pulse: tuple
    extra: dict
    stop: int

    @property
    def initial(self):
        return self.clocks[self.cuts[0]][0]

    def position(self,packet):
        return packet-self.initial

    def verify(self,row,table):
        at = row['at']
        if at not in self.clocks:
            raise ValueError('Unknown entry')
        clock = self.clocks[at]
        packet = clock[0]
        i = self.position(packet)
        index = sum(at>=h for h in self.heads)
        targets = self.targets if index else self.previous.TARGETS
        return turn.opening(row,self.pins[at],clock,self.first[i],self.samples[index],targets,
                            table,self.motion,origin=self.origin,
                            correction=self.origin-int(packet>=self.change))

    def inside(self,row,raw):
        at = row['at']
        packet,step,reads,received,word = self.extra[at]
        if len(raw)!=8736 or sha256(raw).hexdigest()!=self.pins[at][-1]:
            raise ValueError('Different inside-packet image')
        if int.from_bytes(raw[0x208:0x20c],'little')!=word:
            raise ValueError('Different Z clock')
        first = self.first[self.position(packet)]
        last = first+turn.TAIL
        closing = (last<at<self.cuts[self.position(packet)+1]
                   and reads==received==68+22*(packet-14))
        if not ((first<=at<=last or closing) and row['last17'][-1]<at<=row['last17'][-1]+5
                and 0<=received-reads<=2):
            raise ValueError('Missing post-Timer1 opening')
        index = sum(at>=h for h in self.heads)
        turn.fixed(row,self.pins[at],self.samples[index],self.targets)
        delta = self.origin-int(at>=self.pulse[2])
        turn.same(row,dict(reads=reads,received=received,fifo=received-reads,
                           **turn.settled(step,delta,self.origin)))
        return dict(packet=packet,step=step,firstByte=first,repeat=0,zClock=word,**row)

    def verify_pulse(self,windows,directory):
        actual = p.r.j.v.host.actual
        checks = [tail.correction(actual.load(directory/f'pause-{ms}.json',pin),
                  self.motion.AT,windows[-1][-1],self.pulse) for ms,(pin,_) in actual.PINS.items()]
        assert len(checks)==4 and checks==[checks[0]]*4
        z = checks[0]
        i = self.position(self.change)
        if not (0<i<len(windows) and windows[i-1][1]<z['flag']<=z['selected']
                <z['up']<z['down']<z['end']<windows[i][1]):
            raise ValueError('Z change outside the selected interval')
        if z['flag']<=windows[i-1][-1]:
            if z['end']>windows[i-1][-1]:
                raise ValueError('Only part of Z service in the packet window')
            z['packet'] = windows[i-1][0]
        return z

    def finish(self,previous,stamps,images,calendar,directory):
        if not __debug__:
            raise ValueError('Enable assertions')
        (old,pin),(new,digest) = self.inputs.items()
        if sha256(('WAIT_RX'+old+' '+p.line(previous)+'\n').encode()).hexdigest()!=pin:
            raise ValueError('Different previous history')
        clock = p.fg.s.load(new,calendar.read_bytes(),digest)
        source = previous['cuts'][-1]
        assert source['at']==self.motion.AT==self.previous.CUTS[-1]
        assert source['z'][3:]==[self.origin,self.origin]
        assert previous['windows'][-1][-1]<self.cuts[0] and clock['start']<self.cuts[0]
        assert clock['first']==list(self.first)==list(self.grid.TIMES)
        assert clock['through']==self.grid.END and clock['ticks']==[[k,date(k),c]
                    for k,_,c in self.grid.calendar()[0] if k in self.ticks]
        assert set(self.clocks)==set(self.cuts)
        assert set(self.pins)==set(self.cuts)|set(self.heads)|set(self.extra)
        assert set(self.pins)<=stamps.keys() and all(stamps[t]['at']==t for t in self.pins)
        raw = tail.table(images[self.motion.AT],self.motion,self.previous)
        rows = [self.verify(stamps[t],raw) for t in self.cuts]
        packets = list(range(self.initial,self.initial+len(self.first)))
        assert [r['packet'] for r in rows]==packets
        assert tuple(r['step'] for r in rows)==self.steps
        assert [self.motion.bind(r) for r in rows]==[self.motion.trajectory(n) for n in packets]
        heads = []
        for j,t in enumerate(self.heads):
            i = next(i for i,at in enumerate(self.cuts) if at>t)
            if i:
                assert self.first[i-1]+turn.TAIL<t
            heads.append(turn.dispatcher(stamps[t],self.pins[t],self.samples[j+1],
                                        self.targets,rows[i]['reads']))
        windows,depths,service,grants = turn.observed(directory,rows,self.ticks,
                                                     self.motion.AT,source['queue'][-1])
        assert depths==self.depth
        assert grants==[(self.grant,self.targets[0])] and service[0][-1]<self.grant<self.heads[0]
        assert all(r[-1]-r[1]<=a[-1] and r[-1]<t for r,a,t in
                   zip(service,clock['ticks'],self.heads,strict=True))
        assert windows[-1][-1]<=self.grid.END
        extra = [self.inside(stamps[t],images[t]) for t in self.extra]
        return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                    prior=self.inputs,table=self.motion.TABLE,source=self.motion.AT,dispatchers=heads,
                    cuts=rows,windows=windows,depths=depths,ticks=service,grants=grants,
                    correction=self.verify_pulse(windows,directory),extra=extra)


def replay(chain,files):
    postfg,morecut,morespan,turngrid,directory,shiftgrid,tailgrid,nextgrid,*rest = files
    calendars,args = rest[:len(chain)],rest[len(chain):]
    times = dict.fromkeys(tail.PINS,tail.motion)|dict.fromkeys(prior.PINS,prior.motion)
    sources = [tail.motion.AT,prior.motion.AT]
    for group in chain:
        times.update(dict.fromkeys(group.pins,group.motion))
        sources.extend((group.motion.AT,*group.extra))
    slow,stamps,images = tail.history(args,postfg,morecut,morespan,turngrid,directory,shiftgrid,
                                     times,sources,chain[-1].stop)
    first = tail.finish(slow,stamps,images[tail.motion.AT],tailgrid,directory)
    record = prior.finish(first,stamps,images[prior.motion.AT],nextgrid,directory)
    for group,calendar in zip(chain,calendars,strict=True):
        record = group.finish(record,stamps,images,calendar,directory)
    return record

INPUTS = {
    'NEXTTAILCUT':'9a43da3bf57b04c74c435afc4e004d8cc4629ea1f01530ab8888711774b6e29c',
    'FULLGRID':'0be51e6ff709bbd12bc0c6793f5aced77e5010dcc3bfd8e15f12837ab51712dd',
}
TICKS = (30889,31085)
TARGETS = (48087,48106)
DEPTHS = dict(minimum=39,last=40,removed=12,published=12,windows=[40]*12)
FIRST = (16497559, 16624405, 16745331, 16873165, 17016987, 17115589, 17245664, 17365141, 17492808, 17615602, 17758353, 17860180)
STEPS = (4927, 4958, 4987, 5018, 5053, 5078, 5109, 5138, 5170, 5200, 5237, 5265)
CUTS = (16497099, 16624074, 16742782, 16869862, 17014283, 17115533, 17242576, 17361445, 17492427, 17615258, 17758187, 17858917)
HEADS = (16482514, 17230557)
PINS = {
    17619435:(0x3baac,8479,'8a0201c11a6b7a5b3ec3e4f6c7823cba98cfcfa8f237562e5621589544ba23fb'),
    17623682:(0x3c288,8466,'fd1e0bc49abbf7f3a352480eeb00d87e7e879a4675407cc58dfe553bb17b7f72'),
    17628506:(0x926c,8537,'5d7eaded77fd6e73d4ff7d82549acb42f9fe2dec08601f05cbda93ca671a4680'),
    17631932:(0xf244,8593,'5d23b5c66872b70f76943223fdcbe439cb0d36c669c2dc4d1389c7547619ceb3'),
    16482514:(0x36304,8687,'c43512752d546c4ac081fe832b693535199d06131dc9e19ca350cc34d0cc9c00'),
    17230557:(0x36304,8687,'575dc19c9bed3ee7cd64399d340c58bc1dd1590d6802a3796f08da715e431a36'),
    16497099:(0xf19a,8593,'5223e2aa903ee0b427e28a4e6d452c432d19d4cd7559b3b6dfaca6751b69a3cd'),
    16624074:(0xf280,8591,'a53dd0a5fbd8c0fb507e61bedbed2a0b022f7df9505d25f7888001342f1d0bac'),
    16742782:(0x66ba,8607,'04754d47afdfb11336ea18393c2c4d700a4ecefe1eaa15bee301c9166489abed'),
    16869862:(0x3441e,8612,'b8a7c9ad969d176f2a1bf2337edb3d9962320466dea15531071f940bf6588502'),
    17014283:(0x36472,8687,'aec0bf3bf425b5113472dad66941d69132c9c0ab5f290b018c1d4a09c63bb99d'),
    17115533:(0x15e6c,8542,'fda36a7157491a2f57de845a8d024f7aebc4030dcbce490eff9b0057972a851b'),
    17242576:(0x278ea,8595,'f1ec4f3533950a9fc552b9054c6ac871fa58c28230edd2e37e8cf1cffc43b5c4'),
    17361445:(0x341e8,8684,'2a0de72a0ef515d38ce9ea159debfafe85605eed0bbc06401940785674a3a29d'),
    17492427:(0xf15e,8588,'5bf8e4da95b026a1f126cf7370b60847caaf7118e978f73951462b8b45002aa9'),
    17615258:(0xf412,8592,'648557471a64ac5b195a696611aa75ab913464525ce8814bbcc6843fdd365f5c'),
    17758187:(0x70ea,8595,'827f7697cba8633b0ece9e57ea378b0a8f65e8426327a2048ba58ee9cc6c3a7a'),
    17858917:(0x27912,8595,'af9d30ee1ed70dcd24e66ce5e84431cc7d0b6663c75fc50256d754ed728cb58a'),
}
# RX packet, completed X, next T1, B, O, commands, UCSR0B, occupancy.
CLOCKS = {
    16497099:(176,4927,16499472,16499418,16499354,164,0x98,40),
    16624074:(177,4958,16626447,16626394,16630426,165,0x98,40),
    16742782:(178,4987,16745082,16745178,16745114,166,0xb8,40),
    16869862:(179,5018,16872162,16872154,16876186,167,0xb8,40),
    17014283:(180,5053,17015641,17015514,17023642,167,0xb8,40),
    17115533:(181,5078,17117944,17117914,17121946,169,0x98,40),
    17242576:(182,5109,17244909,17244890,17253018,170,0xb8,40),
    17361445:(183,5138,17363778,17363674,17367706,170,0xb8,40),
    17492427:(184,5170,17494837,17494746,17498778,172,0x98,40),
    17615258:(185,5200,17617668,17617626,17629850,173,0x98,40),
    17758187:(186,5237,17760250,17760986,17760922,174,0x98,40),
    17858917:(187,5265,17860914,17859290,17859226,175,0x98,40),
}
EXTRA = {
    17619435:(185,5201,3814,3814,1481862),
    17623682:(185,5202,3821,3821,1485958),
    17628506:(185,5203,3828,3829,4294965607),
    17631932:(185,5204,3830,3830,2851),
}

block = Block('FULL',prior,motion,grid,INPUTS,FIRST,STEPS,CUTS,HEADS,PINS,CLOCKS,TICKS,
              TARGETS,16407956,(0,1,2),DEPTHS,-3,186,(17626011,17626153,17628504,17627674,173),
              EXTRA,18093780)
chain = (block,)


def run(*files):
    return replay(chain,files)


if __name__=='__main__':
    print('WAIT_RXFULLCUT',p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))

