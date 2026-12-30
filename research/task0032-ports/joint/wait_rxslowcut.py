"""X44 #2995. Verified entries from the in-packet B29716 through N138."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxturncut as prior, wait_rxslowx as motion, wait_rxshiftgrid as grid

p,date = prior.p,prior.DATE
INPUTS = {
    'TURNCUT':'4e4120fe4d2d524391233fae337dc551d5d1965fa1e30c274a559de6a32a349e',
    'SHIFTGRID':'958a9970fccba612ad50501ee3054b6f6d710a2e5947fd040a675a1e485a609b',
}
TICKS = (29716,29912)
TARGETS = (29537,29546)
EXTRA = (12079833,12159968,12677973)
FIRST = (11583797, 11692288, 11788744, 11870952, 11965721, 12079932, 12159992, 12241341, 12342390, 12455622, 12568365, 12678861, 12828706, 12936445, 13010707, 13103963)
STEPS = (3657, 3687, 3714, 3737, 3764, 3795, 3817, 3840, 3867, 3898, 3929, 3958, 3999, 4028, 4048, 4073)
CUTS = (11582891, 11689404, 11786060, 11868170, 11965039, 12076762, 12156014, 12240864, 12341176, 12454408, 12568251, 12674903, 12826002, 12933353, 13010208, 13103529)
HEADS = (11676019, 12439961)
PINS = {
    11676019:(0x36304,8687,'397e1d621efa79a195aa3e72b11dc0856a0948da16eee7770603036f1d6700e3'),
    12439961:(0x36304,8687,'96b75b5b0071867e9880e2c630f704600884a384be3a1a30de9d10dfba99a0c7'),
    11582891:(0x344d0,8612,'9644e94b5e5ae8fcb0eddc186a3cf06f7df38f2ed7bf3fca0bdfa23a3b1290be'),
    11689404:(0x3bb92,8592,'5e79604c86c0a11f3aa7f3106ad497f23214fb642218bbe7ad157ddd3fb5cdf1'),
    11786060:(0x665a,8607,'ef580e4fae5b6450b88c63feb052a1e55e9dac00237fbd3d788e777ca467a8f7'),
    11868170:(0x6660,8604,'d11fc330c322c199140ae0a6f383c037de8f81c948bb1c83a6c143e738a2456b'),
    11965039:(0x343a6,8612,'5f8d9530c4130145fb6343efde26a916d22b3a9d96fb23aa2a476c8b6d626527'),
    12076762:(0x3b9cc,8592,'f67edbff2b4b7ed521235dbfe3ed637067d81be4ab8d4414f77a05a520e4eb5e'),
    12156014:(0xd3e2,8659,'ec552c40c353968869cb40116916520871e7fe79508e57b524033b25510f9ba0'),
    12240864:(0x2b42e,8609,'5c6aacb97f785d96075dff1b473c4e6dac01227b391aef3e0e0d9ed2987e2ade'),
    12341176:(0x33d90,8523,'02b6e0283df4661abfd707a2044df97fbc8d2c0f00f95ed3ef8b7bb039fd5979'),
    12454408:(0x33d90,8523,'112937b919510bc03bf6a356e0ef70339e24e5220f51caef26c9c7cf597ba80a'),
    12568251:(0xd6bc,8558,'730ff9a6db9c6aa313d472f87d7c39e8f67321c16a5ae27ebeaafa2dc3c7103c'),
    12674903:(0xd5aa,8558,'cb7328aba272f303522d1e7c58e0195da7733198dced05b0c38c2c4f033f8990'),
    12826002:(0x33d50,8553,'b96bdaa247e0da0cd0d3f664fa45ea0f08c17b4c3fcb17593e0af2ae5e7c7422'),
    12933353:(0xf200,8682,'475058082b6221491378f950446e0d3fd6f56015bf8ded5572a3fe803c4767e6'),
    13010208:(0x3baf2,8589,'69c9ed0f4244bf252636f914ea0cbfb5edefc2be0ae615546b1514319d76df36'),
    13103529:(0x3456e,8612,'22796daffc335caf793ff06c378534589bfca1d11af4a216ab195372a5069985'),
    12079833:(0x3bc94,8603,'aab12cfcc88cde2e8fb0b979a262337f3b10dfd7dbf8e5538dee073421d23580'),
    12159968:(0x24586,8609,'167ba423e6e8e1bd0f3f79e391ff7a311d0a8f1c8b10031f5397457b14430e49'),
    12677973:(0x33e26,8523,'cc24f7fc10c4bccb0aa32787b575422c0e1d88f003302550175334d77e59a0ae'),
}
# RX packet, completed X, next T1, B, O, commands, UCSR0B, occupancy.
CLOCKS = {
    11582891:(123,3657,11584901,11584218,11584154,111,0x98,29),
    11689404:(124,3687,11691348,11690714,11698842,112,0xb8,29),
    11786060:(125,3714,11787658,11789018,11797146,113,0xb8,29),
    11868170:(126,3737,11870115,11870938,11879066,114,0xb8,29),
    11965039:(127,3764,11966430,11965146,11977370,115,0x98,29),
    12076762:(128,3795,12078452,12079834,12092058,116,0xb8,29),
    12156014:(129,3817,12158045,12157658,12157594,116,0xb8,29),
    12240864:(130,3840,12242973,12243674,12255898,118,0x98,30),
    12341176:(131,3867,12343224,12341978,12354202,118,0x98,30),
    12454408:(132,3898,12456456,12456666,12468890,119,0x98,30),
    12568251:(133,3929,12570012,12571354,12583578,120,0x98,30),
    12674903:(134,3958,12676530,12677850,12681882,121,0xb8,30),
    12826002:(135,3999,12827712,12829402,12829338,122,0xb8,29),
    12933353:(136,4028,12935471,12935898,12944026,123,0xb8,29),
    13010208:(137,4048,13012056,13013722,13025946,125,0x98,30),
    13103529:(138,4073,13105720,13103834,13107866,126,0x98,30),
    12079833:(128,3796,12081942,12079834,12092058,116,0x98,29),
    12159968:(129,3818,12162077,12161754,12173978,117,0x98,29),
    12677973:(134,3959,12680081,12677850,12681882,121,0x98,30),
}


def table(image):
    if len(image)!=8736 or sha256(image).hexdigest()!=prior.PINS[motion.AT][-1]:
        raise ValueError('Different X3633 observation')
    rows = {n:motion.descriptor(image,n) for n in motion.RING}
    # Six steps have already been executed in N88. Only restore those six.
    if rows[88][60:64]!=(25).to_bytes(4,'little') or motion.plan(88)['first']!=3628:
        raise ValueError('Different remaining length on entry')
    rows[88] = rows[88][:60]+(31).to_bytes(4,'little')+rows[88][64:]
    if sha256(b''.join(rows.values())).hexdigest()!=motion.TABLE:
        raise ValueError('Different ordered N88..105 table')
    for n,raw in rows.items():
        plan = motion.plan(n)
        motion.validate_slot(raw,n,plan['dx'])
        if n<=96:
            assert plan==prior.motion.plan(n)
    return rows


def verify(row,descriptors):
    at = row['at']
    if at not in CLOCKS:
        raise ValueError('Unknown entry')
    clock = CLOCKS[at]
    packet = clock[0]
    targets = prior.TARGETS if packet==123 else TARGETS
    return prior.opening(row,PINS[at],clock,FIRST[packet-123],int(packet>=132),targets,
                         descriptors,motion,4 if at==EXTRA[2] else 0,correction=-int(packet==138))


def correction(data,start,end):
    edges = [tuple([t-p.C,*row]) for t,*row in data['pulses']
             if start<t-p.C<=end and row[0]==2]
    if edges!=[(13084461,2,False,True,0x311ea,125),(13084545,2,False,False,0x3129a,125)]:
        raise ValueError('Different Z correction')
    up,down = [edge[0] for edge in edges]
    timer = [[t-p.C for t in entry] for entry in data['rows']['17']
             if entry[1]-p.C<up<down<entry[-1]-p.C]
    if timer!=[[13083174,13083202,13085209]]:
        raise ValueError('Z correction outside the expected Timer1 service')
    return dict(flag=timer[0][0],selected=timer[0][1],end=timer[0][2],up=up,down=down)


def finish(previous,stamps,image,shiftgrid,directory):
    if not __debug__:
        raise ValueError('Enable assertions')
    if sha256(('WAIT_RXTURNCUT '+p.line(previous)+'\n').encode()).hexdigest()!=INPUTS['TURNCUT']:
        raise ValueError('Different TURNCUT history')
    clock = p.fg.s.load('SHIFTGRID',shiftgrid.read_bytes(),INPUTS['SHIFTGRID'])
    assert previous['cuts'][-1]['at']==motion.AT==prior.CUTS[-1]
    assert previous['cuts'][-1]['queue'][-1]==previous['depths']['last']==28
    assert previous['windows'][-1][-1]<clock['start']<CUTS[0]<date(TICKS[0])
    assert clock['first']==list(FIRST)==list(grid.TIMES)
    assert clock['through']==grid.END and clock['ticks']==[[k,date(k),c]
                    for k,c in zip(TICKS,(280,267),strict=True)]
    assert set(CLOCKS)==set(CUTS)|set(EXTRA) and set(PINS)==set(CLOCKS)|set(HEADS)
    assert set(PINS)<=stamps.keys() and all(stamps[at]['at']==at for at in PINS)
    raw = table(image)
    rows = [verify(stamps[at],raw) for at in CUTS]
    assert [r['packet'] for r in rows]==list(range(123,139))
    assert tuple(r['step'] for r in rows)==STEPS
    assert [motion.bind(r) for r in rows]==[motion.trajectory(n) for n in range(123,139)]
    assert tuple(motion.WINDOWS[r['packet']][0]-1 for r in rows)==STEPS
    heads = [prior.dispatcher(stamps[at],PINS[at],i,TARGETS,rows[1+8*i]['reads'])
             for i,at in enumerate(HEADS)]
    windows,depths,service,grants = prior.observed(directory,rows,TICKS,motion.AT,28)
    actual = p.r.j.v.host.actual
    checks = [correction(actual.load(directory/f'pause-{ms}.json',pin),motion.AT,windows[-1][-1])
              for ms,(pin,_) in actual.PINS.items()]
    assert len(checks)==4 and checks==[checks[0]]*4
    z = checks[0]
    assert windows[-2][-1]<z['flag']<z['up']<z['down']<z['end']<windows[-1][1]
    assert depths==dict(minimum=28,last=30,removed=14,published=16,windows=[28]*3+[29]*11+[30]*2)
    assert grants==[(11659153,TARGETS[0])] and grants[0][0]<HEADS[0]
    assert all(r[-1]-r[1]<=a[-1] for r,a in zip(service,clock['ticks'],strict=True))
    assert rows[0]['nextO']==clock['overlap'][1]==FIRST[0]+357
    assert rows[0]['nextB']==date(TICKS[0])==FIRST[0]+421<windows[0][-1]<HEADS[0]<CUTS[1]
    assert windows[8][-1]<date(TICKS[1])<service[1][-1]<HEADS[1]<CUTS[9]
    assert windows[-1][-1]<grid.END
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=INPUTS,table=motion.TABLE,source=motion.AT,dispatchers=heads,
                cuts=rows,windows=windows,depths=depths,ticks=service,grants=grants,correction=z,
                extra=[verify(stamps[at],raw) for at in EXTRA])


def run(postfg,morecut,morespan,turngrid,directory,shiftgrid,*args):
    images = {}
    def capture(at,raw):
        if at in (motion.AT,prior.motion.AT,prior.h.BASE,prior.h.START):
            images[at] = raw
    values = prior.observe(args,capture,PINS|prior.PINS)
    previous = prior.finish(*values,images,postfg,morecut,morespan,turngrid,directory)
    return finish(previous,values[-1],images[motion.AT],shiftgrid,directory)


if __name__=='__main__':
    print('WAIT_RXSLOWCUT',p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
