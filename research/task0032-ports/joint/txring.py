"""X44. Published marker with at least four trailing bytes. Called by txready.py."""
from types import SimpleNamespace
from unittest.mock import patch

import solo_auto_inventory as inv
import solo_auto_uart as uart
import solo_e_age_native as native
import solo_tx_marker as marker


def publish(code,graph):
    """The marker writer calls tryWriteSpan with the same count and live Y+1."""
    _,edges,rev,calls = graph
    inv.output_xz.serial(code,graph,SimpleNamespace(rows={}))
    writes = {p:inv.irq.word(code,p+2) for p in edges
              if inv.irq.word(code,p)&0xfe0f==0x9200 and
              inv.irq.word(code,p+2) in (0x628,0x629,0x66a,0x66b)}
    assert writes == {0x10698:0x628,0x1069e:0x629,0x2a02a:0x66a,0x2a09e:0x66a,
                      0x2a0f0:0x66b,0x2a0f4:0x66a,0x2a100:0x629}
    for lo,hi in ((0x1064e,0x106ac),(0x29fd2,0x2a04a),(0x2a05a,0x2a0a2)):
        assert all(lo<=q<hi for p in range(lo+2,hi,2) for q in rev.get(p,()))
    assert calls[0x1066a]==0x2a04a and calls[0x106a8]==0x29fd2
    # Fall-through to publication follows the modulo-64 capacity check.
    assert edges[0x29fde]=={0x29fe0,0x2a046}
    assert edges[0x29ff4]=={0x29ff6,0x2a046}
    assert code[0x29fe4:0x29ff6].hex()=='90916a0620916b062150291b2f73261740f1'
    assert code[0x2a002:0x2a00a].hex()=='9f5f9f736150b1f7'
    assert code[0x2a02a:0x2a02e].hex()=='90936a06'
    # Single-byte writer publishes head+1 only for a free slot, including
    # the retry path. Initialization resets both indices and the flag.
    assert code[0x2a05a:0x2a0a2].hex()==(
        '90912305911135c090916a069f5f9f7320916b06921310c020e030e140916b0694130ac0'
        '0fb607fe03c021503109b1f781e0809323050895e0916a06f0e0e65df94f808390936a06')
    assert rev[0x2a092]=={0x2a070,0x2a07c}
    assert code[0x2a0f0:0x2a104].hex()=='10926b0610926a06109225051092240510922906'


def closure():
    # Quotient by translation on Z/64Z, old tail at zero. At any point
    # after checking free and before publishing the new head the consumer
    # can retire only the previous bytes. The second capacity test passes.
    histories = 0
    for head in range(64):
        for count in range(5,64-head):
            mark = (head+count-4)&63
            for tail in range(head+1):
                assert count <= ((tail-head-1)&63) and mark > tail
                new = (head+count)&63
                size,delta = (new-tail)&63,(mark-tail)&63
                assert 1 <= delta == size-4
                histories += 1
    # Each later successful append increases size, not delta. Each
    # retirement decreases both by one or clears the bit at delta=1.
    # RX and empty polling cannot create a marker.
    states = 0
    for size in range(64):
        for delta in range(1,size-3):
            assert 5<=size<=63 and delta<=size-4
            if delta>1:
                assert 1<=delta-1<=(size-1)-4
            for count in range(64-size):
                assert delta<=size+count-4 and size+count<=63
            states += 1
    assert histories==35990 and states==1770
    # Tight at five bytes. If the suffix shrank to three, four could
    # hit the marker. Without the publication guard even one old byte
    # and a prospective marker outside the old head can cost 78.
    assert uart.tx_bound(True,5,0,1)==84
    assert uart.tx_bound(True,4,0,1)==84
    assert uart.tx_bound(True,1,0,2)==78
    assert [uart.tx_bound(True,n,0,None) for n in range(5)]==[61,74,74,74,74]
    print('TX_RING',histories,states)


def check(arduino,other,data):
    codes = []
    for path,h,old in zip((arduino,other),inv.DURABLE,inv.irq.PINS,strict=True):
        pins = (h,*old[1:])
        assert uart.admission.irq is inv.irq
        with patch.object(inv.irq,'REV',inv.BASES[inv.DURABLE]):
            code = inv.irq.image(path,pins)
            sites = uart.admission.invariant(path,pins)
        uart.uart_anchors(code,sites)
        graph = native.stack.graph(code)
        publish(code,graph)
        assert inv.cooldown.verify(code,graph,set().union(*sites.values()))==(((0,36,40),2470),11)
        codes.append(code)
    assert set(inv.irq.VECTORS) == {17,21,22,23,25,26,32,33}
    native.linked(*codes)
    uart.prices.linked(arduino)
    closure()
    fg = {int(q,16) for rows in data.values() for p,q,n,c in rows}
    assert len(fg)==85
    # At none of these foreground PCs can the marker setter be suspended
    # between storing the bit and publishing head, or in a UART reset.
    assert not any(0x1069e<=q<0x106ac or 0x29fd2<=q<0x2a10e for q in fg)
    for name in ('broad','recent'):
        def pairs(cost):
            return {(p,q):n for p,q,n,c in data[name,cost,1]}
        cheap,full = pairs(74),pairs(84)
        assert all(n<=full[pair] for pair,n in cheap.items())
        print('TX_RING_CLASS',name,len(full),len(cheap),sum(full.values()),sum(cheap.values()))
