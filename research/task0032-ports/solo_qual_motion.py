"""X44 #2997 and #1433, local buffers used by the bed and motion paths."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import solo_qual_offset as prior
import solo_qual_ui as ui
from solo_qual_offset import caller_window,frame,irq,reach,region,straight,word


def cursor(code,graph):
    _,edges,rev,calls=graph
    assert rev[0x26c88]=={0x22d32} and calls[0x22d32]==0x26c88
    straight(code,rev,0x22d20,'9201ae014b5e5f4f2f966ead7fad2f97862d0f944436')
    for pc in (0x2278c,0x22d32):
        assert caller_window(code,graph,pc,53,16)==(53,111,16)
    straight(code,rev,0x2278c,'2e01b5e34b0e511ce0ecf6e06696ffafeeaf6697712c612c')
    straight(code,rev,0x2297c,'ffef6f1a7f0a24e0420e511c66964ead5fad66974c5f5f4f66965faf4eaf669754e06516710409f0')
    zone=region(graph,0x2278c,0x22d20)
    assert len(zone)==317 and 0x229a6 not in zone
    assert {k for k in zone if any(ui.low_write(word(code,k),r) for r in range(4,8))}=={
        0x22790,0x22792,0x227a0,0x227a2,0x2297e,0x22980,0x22984,0x22986}
    assert set(edges[0x229a2])=={0x229a4,0x229a6} and set(edges[0x229a4])=={0x227bc}
    # Start with cursor Y+53 and index zero. Each completed iteration
    # adds 4 and 1, respectively. On equality with 4 there is no further
    # call before resetting the cursor. Track all other edges freely.
    seen,work,indices=set(),[(0x227a4,0)],set()
    while work:
        pc,i=work.pop()
        if pc not in zone or (pc,i) in seen:
            continue
        seen.add((pc,i))
        assert i in range(4) and pc>=0x227a4
        if pc==0x22d20:
            indices.add(i)
        if pc==0x229a2:
            if i<3:
                work.append((0x229a4,i+1))
        else:
            work.extend((p,i)for p in edges[pc])
    assert indices==set(range(4)) and max(53+4*i+3 for i in indices)==68
    # Verify r4:r5 and r6:r7 through every helper in the loop.
    for registers in ((4,5),(6,7)):
        ui.restore(code,graph,{calls[p] for p in zone & calls.keys()},registers)
    # r18:r19 is copied into X and stored in the local frame. Both
    # paths reaching the spill preserve X. No call occurs in between.
    straight(code,rev,0x26c88,'2f923f924f925f926f927f928f929f92af92bf92cf92df92ef92ff920f931f93cf93df93cdb7deb765970fb6f894debf0fbecdbfd901')
    assert code[0x26cbc:0x26d36]==bytes.fromhex(
        'd901833010f010e099c1282f30e03c872b871901220c331c220c331cf101e258fd4f00811181228133810150'
        '1109210931090f3f1f4f2f473f4728f7f101e757fb4f008111812281338101501109210931090f3f1f4f2f47'
        '3f47a8f6e2e7f4e0823049f0eb85fc8593e0ee0fff1f9a95e1f7ea5af54fbf87ae87')
    assert region(graph,0x26cbc,0x26d32)==set(range(0x26cbe,0x26d34,2))-{0x26cc2,0x26cc4}
    assert rev[0x26d34]=={0x26d32}
    for pc in (0x270ba,0x2714e):
        straight(code,rev,pc-4,'4e855f850f94201b')
        for k in region(graph,0x26d34,pc):
            x=word(code,k)
            assert not frame.written(x)&6 and calls.get(k) not in frame.LOOSE_Y
            if x&0xd208==0x8208:
                assert ((x&7)|((x>>7)&24)|((x>>8)&32)) not in (14,15)
        assert caller_window(code,graph,pc,14,2)==(14,21,2)


def homing(code,graph):
    # The two calls before MOV YL,r15 must preserve the ABI's r15.
    _,edges,rev,calls=graph
    assert rev[0x203b4]=={0x23ada,0x23aec,0x23ee8}
    for pc in rev[0x203b4]:
        straight(code,rev,pc-2,('80' if pc==0x23ada else '81')+'e00f94da01')
        assert calls[pc]==0x203b4
    straight(code,rev,0x203b4,'8f929f92af92bf92df92ef92ff920f931f93cf93df93f82e')
    section=region(graph,0x203ca,0x203fc)
    assert {k for k in section if ui.low_write(word(code,k),15)}=={0x203d4}
    assert word(code,0x203d4)==0x20ff and section & calls.keys()=={0x203e0,0x203f8}
    ui.restore(code,graph,{calls[k] for k in section & calls.keys()},(14,15))
    straight(code,rev,0x203fc,'cf2dd0e0')
    straight(code,rev,0x20430,'cc0fdd1fcc0fdd1f')
    straight(code,rev,0x2046a,'0f9497e10f94dddcc258dd4f288139814a815b81')
    path=region(graph,0x203fc,0x20476)
    assert {p for p in path if frame.written(word(code,p))&6}=={
        0x203fe,0x20430,0x20432,0x20434,0x20436,0x20472,0x20474}
    assert 0x20476 not in reach(0x203fc,edges,0x20430)
    assert all(calls[k] not in frame.LOOSE_Y for k in path & calls.keys())
    assert {4*i+0x27e+j for i in range(2) for j in range(4)}==set(range(0x27e,0x286))
    return set(range(0x20476,0x2047e,2))


def active(code,graph):
    import solo_irq_objects as objects
    _,edges,rev,calls=graph
    # The IRQ object pass covers the interrupt-side assignments. The
    # current slot can also be cleared by a foreground queue reset.
    assert {p for p in edges if word(code,p)&0xfe0f==0x9200 and
            0x168b<=word(code,p+2)<=0x168e}=={0x2740e,0x27412,0x27416,0x1706c}
    straight(code,rev,0x2740a,'20918e1620938d1610928c1610928b16')
    assert code[0x3b370:0x3b380].hex()=='10928c1610928b1610928d1610928e16'
    # All four callers snapshot both bytes under CLI. The nested
    # queuedMotionMoving probe restores its own incoming SREG.
    gates={0x9368:0x9338,0x93c4:0x93aa,0x9460:0x91e0,0x97c0:0x92aa}
    assert rev[0x2064a]==gates.keys()
    def locked(ps):
        for k in ps:
            x=word(code,k)
            assert x!=0x9478 and x&0xfe0f!=0x900f
            assert not (x&0xf800==0xb800 and ((x>>5)&48 | (x&15))==63)
            assert not (x&0xfe0f==0x9200 and word(code,k+2)==0x5f)
    for pc,start in gates.items():
        assert word(code,start)==0x94f8 and calls[pc]==0x2064a
        ps=region(graph,start,pc)
        assert not (ps-{pc}) & calls.keys()
        locked(ps)
    inner=region(graph,0x2064a,0x206d4)
    assert inner & calls.keys()=={0x206b2} and calls[0x206b2]==0x30eb0
    locked(inner)
    assert code[0x30eb0:0x30eda].hex()==(
        '9fb7f89420918b1630918c16232b51f080918b07813031f420918c0730918d07232b09f480e09fbf0895')
    straight(code,rev,0x206d4,'c0918b16d0918c16ce01112341f10e94f3f6882309f4b9cf')
    straight(code,rev,0x206ec,'4cad5dad6ead7fad14161506160617060cf0afcf')
    straight(code,rev,0x20732,'df91cf911f910f910c94f3f6')
    assert rev[0x20732]=={0x206e0} and rev[0x1ede6]=={0x206e2,0x2073a}
    assert rev[0x206ec]=={0x206e8} and rev[0x20700]=={0x206fc} and word(code,0x20700)==0x81ea
    # The null test in candidate returns zero. All earlier rejects
    # return zero as well. Each of the six Y reads requires non-null.
    assert code[0x1ede6:0x1ee4a]==bytes.fromhex(
        '0f931f93cf93df9320913004222311f080e023c0009128041091290420912a0430912b0410161106'
        '120613068cf7009128041091290420912a0430912b04041715072607370721f7ec010f9415058823'
        'f9f281e09a819230d8f6df91cf911f910f910895')
    assert calls[0x1ee30]==0x20a2a and calls[0x206e2]==0x1ede6
    assert 0x1ee3a not in reach(0x1ede6,edges,0x1ee30)
    assert set(edges[0x20a2e])=={0x20a30,0x20a64}
    straight(code,rev,0x20a2a,'fc010097d1f0')
    straight(code,rev,0x20a64,'80e00895')
    assert max(objects.SLOTS)+63<0xc63+40*65
    return {0x1ee3a,0x206ec,0x206ee,0x206f0,0x206f2,0x20700}


def verify(code,graph):
    _,edges,rev,calls=graph
    roots={0x8a48:{0xa54a,0xa634},0x8542:{0xc4fc,0x1fd46,0x26718,0x2e85e},
           0x23640:{0x16350,0x17794,0x27058,0x270ba,0x2714e}}
    for root,sites in roots.items():
        assert rev[root]==sites and all(calls[pc]==root for pc in sites)
    # Y <- r22, r18 or r20. The arithmetic helpers preserve Y.
    straight(code,rev,0x8a48,'cf93df93eb019ae0988319828a831b82')
    straight(code,rev,0x8542,'ef92ff920f931f93cf93df937c01cb01ba01e901209191043091920440919304509194048e010e944442282f8823e1f088819981aa81bb81')
    straight(code,rev,0x23640,'0f931f93cf93df938b019c013f770115110521053f4468f4ea010f94e3df688379838a839b83')
    assert {calls[0x8568],calls[0x2365a]}.isdisjoint(frame.LOOSE_Y)
    # The loop compares the end address held in r16:r17, then moves
    # that same address to r22:r23. Other exits cannot reach this call.
    assert code[0xa51e:0xa54e]==bytes.fromhex(
        '8e01075f1f4f81918f3f61f4e017f107d1f781e017c08b81f701808380e012c083e010c08b818a3060f4b8010e942445')
    assert region(graph,0xa51e,0xa54a)==set(range(0xa520,0xa530,2))|set(range(0xa542,0xa54c,2))
    caller_window(code,graph,0xa51e,9,4)
    for start,pc,offset,raw in (
            (0xa62c,0xa634,9,'be01675f7f4f8f2d0e942445'),
            (0xc4ee,0xc4fc,67,'9e012d5b3f4fb301a20187ec9be00e94a142'),
            (0x1fd3c,0x1fd46,1,'9e012f5f3f4f87ec9be00e94a142'),
            (0x2670e,0x26718,49,'9e012f5c3f4f87ec9be00e94a142'),
            (0x2e854,0x2e85e,43,'9e01255d3f4f87ec9be00e94a142')):
        straight(code,rev,start,raw)
        caller_window(code,graph,start,offset,4)
    for pc in (0x16350,0x17794,0x27058):
        straight(code,rev,pc-6,'ae014f5f5f4f0f94201b')
        caller_window(code,graph,pc-6,1,4)
    cursor(code,graph)
    return homing(code,graph)|active(code,graph)|{start+2*i for start in (0x8a50,0x8572,0x2365e)for i in range(4)}


def run(arduino,native):
    results=[]
    for path,pin in zip((arduino,native),irq.PINS,strict=True):
        import solo_irq_objects as objects
        code,_=objects.verify(path,pin)
        prior.prior.objects(path)
        prior.objects(path)
        graph=frame.fg.graph(code)
        obs={}
        frame.audit(code,graph,inspect=obs.update)
        prior.geometry(code,graph)
        sites=verify(code,graph)
        assert len(obs['other']&sites)==8 and len(obs['other_r']&sites)==14
        results.append(sites)
        for pc in (0xa520,0xc4f0,0x229a0,0x26d34,0x270b6,0x23664,0x23ada-2,0x20434,0x206d4,0x9338):
            changed=bytearray(code)
            changed[pc]^=1
            try:
                verify(changed,graph)
            except AssertionError:
                continue
            raise AssertionError(('accepted',hex(pc)))
        print('MOTION_BUFFER',path.name,len(sites),'controls',10,flush=True)
    assert results[0]==results[1]
    print('MOTION_BOTH',8,14,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
