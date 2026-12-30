"""X44 #2995. Bound stale parser time even if readFrame prints wait first."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeblock as block, wait_activepartial as packet

# Wrapper, message, byte writer. Each span is priced separately below.
SPANS = {
    0xf6ea:'80e298e10e94af40',
    0x1820:'7761697400',
    0x815e:'0e94e0360c941c3d',
    0x6dc0:'cf93df93ec01fe0184912196882319f00f942d50f8cfdf91cf910895',
    0x7a38:'8de00f942d508ae00d942d50',
    0x2a05a:('90912305911135c090916a069f5f9f7320916b06921310c020e030e1'
             '40916b0694130ac00fb607fe03c021503109b1f781e0809323050895'
             'e0916a06f0e0e65df94f808390936a0620912405309125052f5f3f4f'
             '30932505209324058091c10085fd07c020916b06921719f080628093c1000895'),
    0x29f12:'8091c1008f7d8093c100',
}
SEND = 0x2a05a


def match(flash):
    for p,s in SPANS.items():
        assert flash[p:p+len(s)//2].hex()==s,hex(p)


def own_wait():
    # Five cycles per word even on the longest CALL/RET. Reprice the
    # whole printF body for every LPM including the terminator. Reprice
    # the whole byte writer once per byte plus 165 full back edges.
    def words(p):
        return len(SPANS[p])//4
    wrapper = 5*(words(0x815e)+5*words(0x6dc0)+words(0x7a38))
    writer = 5*words(SEND)+165*11
    return wrapper+6*writer


def elapsed(reader,prints,prices):
    if (reader,prints) not in ((18,False),(109,False),(131,True)):
        raise ValueError('Unknown head sample')
    sent = 6 if prints else 0
    # No other publisher. Each empty IRQ clears UDRIE, and only a
    # publisher can arm it again. Even a stale enable gets one service.
    selects = 63+sent+1+sent
    own = reader+(own_wait() if prints else 0)
    total,_,_ = block.prefix(own+84*selects,prices)
    tail = packet.budget(22)['tail']
    assert total<=packet.budget(22)['firstEnd']
    span = packet.budget(22)['firstEnd']+21*packet.STEP-total
    last = total+span+packet.READ+packet.RX
    assert packet.millis(last)==200 and packet.millis(last+1)==201
    return dict(own=own,tx=selects,toHead=total,ms=packet.millis(total+tail),span=span)


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    with patch.object(block.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = block.fault.prepare(archive,root)
    img = block.boot.linked.Image(archive,block.x.BOARD)
    match(img.flash)
    reader = packet.linked(ins,irq,g,r,c)
    block.linked(img,ins,irq,g,r,c)
    loops = block.controls(img,ins,irq)
    for name in ('mixed740','wide'):
        slots,count,_ = loops['0x2a076-'+name]
        assert count<slots==700 and 64*11>block.column.FRAME and 64+100+1==165
    assert {p:c[p] for p in (0xf6ee,0x815e,0x6dd0,0x7a3a)}=={
        0xf6ee:0x815e,0x815e:0x6dc0,0x6dd0:SEND,0x7a3a:SEND}
    assert g[0x8162]=={0x7a38} and g[0x7a40]=={SEND}
    for lo,hi,back in ((SEND,0x2a0ce,{(0x2a088,0x2a076)}),
                       (0x6dc0,0x6ddc,{(0x6dd4,0x6dc6)})):
        edges = {(p,q) for p in g if lo<=p<hi for q in g[p]}
        assert all(lo<=q<hi for p,q in edges)
        assert {(p,q) for p,q in edges if q<=p}==back
    from pwm_sample_state import edge_cycles
    cpu = block.tx.Nested(img)
    cpu.run_case('negative',61)
    block.tx.verify_tx(cpu,ins,irq,edge_cycles)
    assert 0x29f18 in dict(cpu.tx_trace)
    rows = {k:[elapsed(n,i==2,prices) for i,(n,_) in enumerate(reader['profile'])]
            for k,prices in (('mixed740',block.MIXED),('wide',block.WIDE))}
    return dict(archive=block.fault.m.ARCHIVE,rows=rows,reader=reader['profile'],
                packets=259,maxLength=22,conditional=True,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVESTAMP',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
