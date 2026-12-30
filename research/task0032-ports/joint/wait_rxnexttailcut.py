"""X44 #2995. Verified entries around the feature-only tick B30694, N159..175."""
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxtailcut as prior, wait_rxnexttailx as motion, wait_rxnexttailgrid as grid

turn,p,date = prior.turn,prior.p,prior.date
INPUTS = {
    'TAILCUT':'6a59cad5318afa90a4ef632d22b9f6392d8c4f9c7bf07bfb441d550b25bf3a9c',
    'NEXTTAILGRID':'89f9b47d7baeae009bbf99707d9f1352263cf8f5e75e8aea6f265e2dbfe23d01',
}
TICKS = (30498,30694)
TARGETS = (41830,41832)
DEPTHS = dict(minimum=36,last=40,removed=13,published=17,
              windows=[36,37,37,37,38,38,38,39,39,39,39,40,40,40,39,40,40])
FIRST = (14836617, 14930957, 15021643, 15108326, 15186517, 15264497, 15353691, 15426187, 15505106, 15595459, 15671359, 15769694, 15890278, 16008110, 16158945, 16250657, 16372689)
STEPS = (4508, 4531, 4555, 4577, 4596, 4616, 4638, 4657, 4677, 4700, 4720, 4744, 4775, 4805, 4843, 4866, 4896)
CUTS = (14833754, 14927446, 15021492, 15108186, 15183633, 15261758, 15349811, 15425452, 15502230, 15592034, 15671241, 15767290, 15887522, 16005374, 16156709, 16247268, 16370157)
HEADS = (14821732, 15654252)
PINS = {
    14821732:(0x36304,8687,'fdb636f434490ce6fa92746af2fdc12ea936e14d875c5c5a56daf389b207d2ff'),
    15654252:(0x36304,8687,'eb30b458714a3dfe36ed40b937c90f52ab813f15c9267d006a0d33a8b30f9c58'),
    14833754:(0x27902,8595,'f939d9b014942e70bebf544ec0d8d477d82d8d4051e28fe1c9d897913a3606dc'),
    14927446:(0x33c50,8552,'78405e180e2cf2a2e7dd52224a3e6bce38677dcafddd243c0bd54d5b7b03e7e0'),
    15021492:(0x34570,8612,'27f3d075b637a8f9889700f792871335f81950d26bdf54cdc691d06797a9e160'),
    15108186:(0x34570,8612,'0ee37ded3c9a1e40a81231574e3623fb1367d49facf065eb10bed2490b91ac66'),
    15183633:(0x3badc,8589,'e941cdedb9ff153ddbea821990afdaf23e89941f2ded50a8ddcc9c8ecd923c87'),
    15261758:(0x6694,8604,'9156327be17e39e9bef749fe0e23928d013e60f3b602f97f02a46e760d882a9a'),
    15349811:(0x70f4,8683,'99ecd8337551e2d9282928f59fe0a9b2492854cf261852f8fc9f41f7fbfc9b97'),
    15425452:(0x6694,8604,'d26387e38572c0b8474820501e24fa2977d93ebcd8b587519ce7ef92e0728d5d'),
    15502230:(0x3bac0,8589,'2fcb6f7f62f86892f91572a2a25f62d140d7cafee23cd41585aa24026d629a04'),
    15592034:(0x34384,8612,'a1bf38671ba54a59332491c184dca4b2f1e78b4207fe6a893e960588fa32eb9b'),
    15671241:(0x915a,8537,'71f82b5cc6e50e421d78e3b63ec116f37ec5aa1c4969a35d9238fb82913427e6'),
    15767290:(0xd440,8570,'c1d03d0d9a02d67051364ae67ab9e0fd3d73d11f4f6e057bb2803b64abfc44ee'),
    15887522:(0x27930,8606,'a097dc99194619ab42e3cb931ba72fb6af1d6f0c72bd0f238af06fa8b3d584c5'),
    16005374:(0x3442c,8612,'ec24b1a33259df4a98ac76eb5012f3b6a8ffe8b245dabd6b84e23193535270fc'),
    16156709:(0x3b9cc,8592,'786a67bd9d3415b21de63013ddea98cc5e656dd32e1c797bd1f330fbb832c2a0'),
    16247268:(0x343aa,8612,'ad7fb5d8c508ba45c1aa00d72ecdec060b29173bac1144ac11dbd1692ce9923c'),
    16370157:(0x66d8,8607,'fd671b0473ebf410aa27168468a3568f3ff2ab1875de94399d3d29f5113c33ab'),
}
# RX packet, completed X, next T1, B, O, commands, UCSR0B, occupancy.
CLOCKS = {
    14833754:(159,4508,14836007,14836442,14844570,147,0xb8,37),
    14927446:(160,4531,14929272,14930650,14942874,147,0xb8,37),
    15021492:(161,4555,15023486,15024858,15024794,149,0x98,37),
    15108186:(162,4577,15110513,15110874,15123098,150,0x98,37),
    15183633:(163,4596,15185886,15184602,15188634,151,0xb8,38),
    15261758:(164,4616,15264003,15262426,15270554,152,0xb8,38),
    15349811:(165,4638,15352043,15352538,15352474,152,0xb8,38),
    15425452:(166,4657,15427759,15426266,15434394,154,0x98,39),
    15502230:(167,4677,15504455,15504090,15516314,155,0xb8,39),
    15592034:(168,4700,15594266,15594202,15598234,156,0xb8,39),
    15671241:(169,4720,15673548,15672026,15680154,157,0x98,40),
    15767290:(170,4744,15769251,15770330,15778458,158,0xb8,40),
    15887522:(171,4775,15889754,15889114,15893146,159,0xb8,40),
    16005374:(172,4805,16007599,16007898,16007834,160,0xb8,40),
    16156709:(173,4843,16157666,16159450,16171674,161,0xb8,40),
    16247268:(174,4866,16249567,16249562,16253594,162,0xb8,40),
    16370157:(175,4896,16372457,16372442,16384666,163,0xb8,40),
}


def verify(row,descriptors):
    at = row['at']
    if at not in CLOCKS:
        raise ValueError('Unknown entry')
    clock = CLOCKS[at]
    packet = clock[0]
    return turn.opening(row,PINS[at],clock,FIRST[packet-159],0,TARGETS,descriptors,motion,
                        correction=-2-int(packet>=173),origin=-2,ticks=256*int(packet==168))


def finish(previous,stamps,image,nextgrid,directory):
    if not __debug__:
        raise ValueError('Enable assertions')
    if sha256(('WAIT_RXTAILCUT '+p.line(previous)+'\n').encode()).hexdigest()!=INPUTS['TAILCUT']:
        raise ValueError('Different TAILCUT history')
    clock = p.fg.s.load('NEXTTAILGRID',nextgrid.read_bytes(),INPUTS['NEXTTAILGRID'])
    assert previous['cuts'][-1]['at']==motion.AT==prior.CUTS[-1]
    assert previous['cuts'][-1]['queue'][-1]==previous['depths']['last']==36
    assert previous['windows'][-1][-1]<clock['start']<date(TICKS[0])<HEADS[0]<CUTS[0]
    assert clock['first']==list(FIRST)==list(grid.TIMES)
    assert clock['through']==grid.END and clock['ticks']==[[k,date(k),c]
                    for k,c in zip(TICKS,(355,336),strict=True)]
    assert set(CLOCKS)==set(CUTS) and set(PINS)==set(CLOCKS)|set(HEADS)
    assert set(PINS)<=stamps.keys() and all(stamps[at]['at']==at for at in PINS)
    raw = prior.table(image,motion,prior)
    rows = [verify(stamps[at],raw) for at in CUTS]
    assert [r['packet'] for r in rows]==list(range(159,176))
    assert tuple(r['step'] for r in rows)==STEPS
    assert [motion.bind(r) for r in rows]==[motion.trajectory(n) for n in range(159,176)]
    heads = [turn.dispatcher(stamps[at],PINS[at],0,TARGETS,rows[10*i]['reads'])
             for i,at in enumerate(HEADS)]
    windows,depths,service,grants,z = prior.observed(directory,rows,TICKS,motion.AT,36,
                                            (16134533,16134533,16137083,16135780,160),172)
    assert depths==DEPTHS
    assert grants==[(14806213,TARGETS[0])] and grants[0][0]<HEADS[0]
    assert all(r[-1]-r[1]<=a[-1] for r,a in zip(service,clock['ticks'],strict=True))
    assert windows[8][-1]<date(TICKS[1])<service[1][-1]<CUTS[9]<windows[9][-1]<HEADS[1]<CUTS[10]
    assert rows[9]['ticks']==256 and rows[9]['counter']==196 and windows[-1][-1]<grid.END
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                prior=INPUTS,table=motion.TABLE,source=motion.AT,dispatchers=heads,
                cuts=rows,windows=windows,depths=depths,ticks=service,grants=grants,correction=z)


def run(postfg,morecut,morespan,turngrid,directory,shiftgrid,tailgrid,nextgrid,*args):
    times = dict.fromkeys(prior.PINS,prior.motion)|dict.fromkeys(PINS,motion)
    slow,stamps,images = prior.history(args,postfg,morecut,morespan,turngrid,directory,shiftgrid,
                                     times,(prior.motion.AT,motion.AT),16599356)
    previous = prior.finish(slow,stamps,images[prior.motion.AT],tailgrid,directory)
    return finish(previous,stamps,images[motion.AT],nextgrid,directory)


if __name__=='__main__':
    print('WAIT_RXNEXTTAILCUT',p.line(run(*(Path(f).resolve() for f in sys.argv[1:]))))
