"""Linked #2995 heater sample reservation and Timer3 continuity.

Requires initialized X44 controller ownership, valid sample/ADC objects,
preserved registers, no external stores or restart and the existing
assumptions of solo_tx_heat_clock. Use the clean source and #2995 ZIP.
"""
from contextlib import contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

import solo_auto_build as builds
import solo_auto_cache as cache
import solo_auto_thermal as thermal
import solo_auto_ticket as ticket
import solo_adc_queue as queue
import solo_tx_heat_clock as clock

CAP = {
    'broad': {
        0xe432: (2, 3, 547, 549, 551, 553, 555),
        0xe434: (1, 2, 546, 548, 550, 552, 554),
        0xe436: (1, 545, 547, 549, 551, 553, 555),
        0xe438: (544, 546, 548, 550, 552, 554, 556),
        0x1f40e: (2, 3, 323, 324, 325, 326, 331),
        0x1f412: (1, 321, 322, 323, 324, 329, 331),
        0x1f414: (320, 321, 322, 323, 328, 330, 332),
    },
    'recent': {
        0xe432: (2, 3, 542, 544, 546, 548, 550),
        0xe434: (1, 2, 541, 543, 545, 547, 549),
        0xe436: (1, 540, 542, 544, 546, 548, 550),
        0xe438: (539, 541, 543, 545, 547, 549, 551),
        0x1f40e: (2, 3, 318, 319, 320, 321, 326),
        0x1f412: (1, 316, 317, 318, 319, 324, 326),
        0x1f414: (315, 316, 317, 318, 323, 325, 327),
    },
}


# The only bit-3 setter for a reserved batch is the OR in sampleForControl.
# In this image both controller IDs are fixed. The third slot is diagnostic.
def anchors(code):
    for p,s in (
        (0x1f3f0,'f801b080'), (0x1f420,'eb2cf12c'), (0x1f472,'f701e457f74f8081'),
        (0x1f542,'80818c618083'), (0x1f49c,'80818c748083'), (0xdcc2,'908193729083'),
        (0xe062,'90819c749083'), (0xe074,'908194709083'),
        (0xe322,'9091d80463e2911101c063e09081962b9083'),
        (0xd1d4,'80918e0885ff21c08c7c86ff22c0877a80938e08'),
        (0xd21e,'80ffdecf8062dccf83ffddcf8064dbcf'), (0xd242,'80918e08847080938e08')):
        assert code[p:p+len(s)//2]==bytes.fromhex(s),hex(p)


def ownership(archive):
    image = builds.inspect(archive)
    assert image.info['archiveSha256']==cache.ARCHIVE
    assert image.info['elfSha256']==thermal.irq.PINS[0][1]
    code = image.elf[148:247464]
    assert code==image.flash[:247316]
    anchors(code)
    graph,_ = thermal.st.local.check(code)
    objects = thermal.mem.axis.allocation(archive)
    data = thermal.initial(archive)
    thermal.startup.startup(code,graph)
    interrupts = set().union(*(thermal.irq.audit(code,v)[1] for v in thermal.irq.VECTORS))
    for body in thermal.BODIES:
        thermal.block(code,graph,*body)
    out = thermal.Targets(code,objects)
    thermal.controllers(code,graph,data,interrupts,out)
    thermal.acquisition(code,graph,out)
    ticket.verify(code,graph,interrupts)
    assert objects[0x88e][:2]==(0x88c,3)
    assert b'0080088c 00000003 B ' in image.symbols
    _,edges,rev,calls = graph
    assert rev[thermal.SAMPLE]=={0x2b84e,0x38f84,0x3921a,0x39714}
    assert data[0xbe]==0 and data[0x158]==1
    assert rev[0x1f3f2]=={0x1f3f0}
    assert thermal.mem.axis.origins(code,graph,0x1f420,11)=={0x1f3f2}
    assert thermal.sources(code,graph,0x1f472,14)=={(0x1f422,14,False)}
    assert rev[0x1f422]=={0x1f420}
    assert all(rev[p]=={p-2} for p in (0x1f474,0x1f476,0x1f478))
    # Z = &state[r11] remains intact from the first LD to the reservation.
    between = thermal.region(graph,0x1f478,0x1f546)
    assert not between.intersection(calls)
    for p in between:
        word = thermal.word(code,p)
        assert thermal.st.overwrites(word)!=30 and p not in graph[0]
        assert word & 0xfc0f not in (0x9001,0x9002,0x9005,0x9007)
    assert rev[0x1f546]=={0x1f544} and rev[0x1f544]=={0x1f542}
    assert {(i-0xf774)&0xffff for i in (0,1)}=={0x88c,0x88d}
    direct = {p for p in set(edges)|interrupts if thermal.word(code,p)&0xfe0f==0x9200
              and thermal.word(code,p+2)==0x88e}
    assert direct=={0xd1e4,0xd248}
    # Startup zero, ADC mask/rail/OR, sync, expiration, release and
    # consumption never add bit 3. Other aliases remain an explicit premise.
    for state in range(256):
        if not state&8:
            for v in (0,state & 0x4c,state & 4,state | 3,state | 0x23,
                      state & 0xcc,state | 0x20,state & 0xa7,state & 0x23,state & 0xfd):
                assert not v&8
    for p in (0x1f3f2,0x1f420,0x1f474,0x1f544,0xe326,0xe32c,0xd226,0xd242):
        changed=bytearray(code)
        changed[p]^=1
        try:
            anchors(changed)
        except AssertionError:
            continue
        raise AssertionError(('accepted',hex(p)))


def prices(solve,merge,common,one,failed,*,prior=clock.refine):
    # Reuse the two old upper bounds for the two-sync and failed exits.
    base = prior(solve,merge,common,one,failed)
    dual = solve(common|{0xd17c:0xd180,0xd1a8:0xd1aa,0xe48c:0xe48e,0x1f47a:0x1f47c},True)
    ticket.recompute(solve,merge,common,one,failed,dual)
    result = {}
    for name in ('broad','recent'):
        reset = {0xd1ec:0xd1f0} if name=='recent' else {}
        sensor,grant = [dual],[dual,failed]
        for test in ({0xde54:0xde5a},{0xde66:0xde6a}):
            gates = test|reset|{0xd226:0xd228}
            sensor.append(solve(common|gates,True))
            for age in ({0xe4c4:0xe454},{0xe50e:0xe4a6}):
                grant.append(solve(one|gates|age|{0xd17c:0xd17e},False))
        a,b = merge(sensor),merge(grant)
        result[name] = {p:a[p] if p>=0x1f40e else b[p] for p in clock.wrap.START}
        assert all(tuple(x-2 for x in base[name][p]) == result[name][p]
                   for p in (0xe438,0x1f414))
    assert result==CAP
    return result


@contextmanager
def observe():
    seen = []
    original = clock.refine
    def capture(*args):
        seen.append(prices(*args))
        return original(*args)
    assert builds.fingerprint(CAP)=='07317484c5e00e04a52c78cdbc5dbeeacc56c6461055dc0a7101319bfb680577'
    assert builds.fingerprint({k:ticket.cap(k) for k in ticket.ENTRY}) == \
        '34388f0731b37437e427d64c49313133670c5f568007c65113e713d010af5485'
    with patch.object(clock,'refine',capture):
        yield seen


def restrict(case):
    table = case[4]
    limit = CAP[case[0]]
    assert case[5].keys().isdisjoint(limit)
    tighter = {p:tuple(map(min,zip(row,limit[p],ticket.cap(p),strict=True)))
               for p,row in table.items() if p in limit}
    return (*case[:4], table|tighter, *case[5:])


def verify(root,archive):
    if not __debug__:
        raise RuntimeError('Assertions required')
    ownership(archive)
    result = []
    def observe(*args):
        clock.clock(*args)
        clock.wrap.foreground(*args,inspect=lambda *s:result.append(prices(*s)))
    with patch.object(queue,'fresh',lambda *args:None),patch.object(queue,'refine',observe):
        queue.run(root,archive)
    curves, = result
    assert curves['broad'][0xe438][0]==544
    assert 84+618+544+33==1279<1280<=84+618+546+33
    print('TICKET_LIMIT',ticket.cap(0xe438),ticket.cap(0x1f414),'controls',10,flush=True)
    print('SLOT_TWO',builds.fingerprint(curves),curves,flush=True)
    return curves


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit(__doc__)
    verify(*(Path(x).resolve() for x in sys.argv[1:]))
