"""X44 #2995, bounded libc transfers, conversion and current setup.

Run after the static, frame, parser, queue and EEPROM passes. All the
caller windows and data/table lengths here belong to the linked builds.
"""
from solo_auto_rest import previous, mem, thermal, text, PAYLOAD
from solo_qual_xzspill import caller_window, straight, region, sources, word
from solo_qual_xzaxis import origins
from solo_qual_xzqueue import labels

LIB = (
    (0x3c5d6,0x3c5f0,'e6bc06ff557b8812f08c3312323608e2ec7d7b5246fcd868136287c5dfaeacd8'),
    (0x3c5f0,0x3c602,'74cd92a46eea043a2d6580a0d2bdac3fbb428e3a68eff5dbf17b0f26b8eed5de'),
    (0x3c602,0x3c610,'a79af8a68bc5c68e82312d2bf026d8e169e9eebf0ffae46be2d497cc8c48ebb0'),
    (0x3b96a,0x3b97c,'a9629bc4130e57f80386459fe75fea1e05684644cdd0eec5ed2db77292c4f9ae'),
    (0x3b69c,0x3b958,'88961fb5f93cc670463fc7f070ac20c1723a53ecc8ff44aa456456fc16ffee7c'),
    (0x3b958,0x3b96a,'e81ba6d9e7ce3fbd4711582a7b9d47650d62a88836e6aca03452fab74b7f9f76'),
    (0x3b97c,0x3b9ac,'d64b48b34d980aba45c5b381a198769f48b4597af84bbe9db7f647bbfa1a4237'),
)


def transfers(code,graph,out):
    _,edges,rev,calls=graph
    # In all four loops the initial jump lands on the subtract. BRCC
    # takes one iteration per nonnegative remainder including zero.
    for n in range(97):
        left=n
        for offset in range(n):
            left-=1
            assert left>=0 and n-left-1==offset
        assert left==0
    # Static serial payload to a distinct local speculative frame.
    thermal.incoming(graph,0x3c5f0,{0xd576})
    straight(code,rev,0xd554,'409124074983809126078b83809127078c83809125078a8350e069e277e0ce0106960f94f8e2')
    assert caller_window(code,graph,0xd576,6,96)==(6,110,96)
    assert PAYLOAD==[(0x724,0x729,96),(-0xd528,6,96)]
    out.add(0x3c5f6,PAYLOAD[:1],repeat=96)
    out.add(0x3c5f8,PAYLOAD[1:],repeat=96)

    # Factory default writes use the same r15:r14 from r21:r20. Both
    # callers pass Y+1. The helper for r17 returns zero or a table byte.
    thermal.incoming(graph,0x3b96a,{0x12bfe})
    thermal.incoming(graph,0x3c602,{0x12cd2})
    text.block(code,graph,0x12ad4,0x12dd2,"8f72c852d6f3aef92f68204f1f3c01c5704e56b3887038fe1009e7dbf57baec2")
    thermal.incoming(graph,0x12ad4,{0x131ee,0x1ac24})
    straight(code,rev,0x131d8,'0e94472b682e282fae014f5f5f4f602fce018e5a9f4f0e946a95')
    straight(code,rev,0x1ac12,'0e94472be82e282fae014f5f5f4f6f2dc6010e946a95')
    assert code[0x568e:0x56a2]==bytes.fromhex('863130f4e82ff0e0ed50fe4d8491089580e00895')
    assert code[0x12b18:0x12b1c]==bytes.fromhex('122f7a01')
    assert code[0x12cc8:0x12cd6]==bytes.fromhex('412f50e070e060e0c7010f9401e3')
    assert code[0x12bfc:0x12c02]==bytes.fromhex('c7010f94b5dc')
    assert origins(code,graph,0x12cc8,17)=={0x12b18}
    for pc in (0x12bfe,0x12cd2):
        assert origins(code,graph,pc,14)=={0x12b1a}
    widths=code[0x21f3:0x2209]
    assert len(widths)==22 and max(widths)==26
    buffers=[]
    for call,root,depth in ((0x131ee,0x12dd2,99),(0x1ac24,0x1ab68,29)):
        assert caller_window(code,graph,call,1,29)==(1,depth,29)
        buffers.append((-root,1,29))
    sizes=[]
    for p in rev[0x12bfc]:
        (k,r,entry),=sources(code,graph,p,20)
        assert not entry and r==20 and word(code,k)==0xe050 and rev[k]=={k-2}
        ins=word(code,k-2)
        assert ins&0xf0f0==0xe040
        sizes.append((ins&15)|((ins>>4)&240))
    assert sorted(sizes)==[2,3,4,5,7,7,8,8,12,19,20,20,20,24,26]
    out.add(0x3b972,buffers,repeat=max(sizes))
    out.add(0x3c606,buffers,repeat=max(widths))


def comparisons(code,graph,out):
    _,_,rev,calls=graph
    thermal.incoming(graph,0x3c5d6,{0xa348,0xa47c,0xa558,0xa67a,0x23240,0x23258})
    # X receives r25:r24, Z receives r23:r22. The first difference
    # only shortens the read. Keep each calling frame distinct.
    rows={0x3c5dc:set(),0x3c5de:set()}
    for root,pc,x,z,n,depth,s in (
        (0xa2ba,0xa348,5,1,2,6,'42e050e0be016f5f7f4fce0105960f94ebe2'),
        (0xa36e,0xa47c,19,1,18,36,'42e150e0be016f5f7f4fce0143960f94ebe2'),
        (0xa4e2,0xa558,1,9,8,16,'48e050e0b801ce0101960f94ebe2'),
        (0xa5ec,0xa67a,9,1,8,17,'48e050e0be016f5f7f4fce0109960f94ebe2')):
        straight(code,rev,pc+4-len(s)//2,s)
        for site,first in zip(rows,(x,z),strict=True):
            assert caller_window(code,graph,pc,first,n)==(first,depth,n)
            rows[site].update((-root,i) for i in range(first,first+n))
    assert origins(code,graph,0xa558,16)=={0xa520}
    straight(code,rev,0xa51e,'8e01075f1f4f')
    # Both line indices originate from the previously proved queue
    # cursors. MUL uses their unsigned low bytes times the 65 byte stride.
    labels(code,graph)
    assert origins(code,graph,0x23224,16)=={0x23166}
    assert origins(code,graph,0x23224,10)=={0x23144}
    for p in (0x23224,0x2322a):
        assert sources(code,graph,p,24)=={(0x231c4,24,False)}
    straight(code,rev,0x23224,'089f80011124a89e50011124b8016959734f40e150e0c5018959934f0f94ebe2892b21f5'
             'b8016558734f4ce150e0c5018558934f0f94ebe2')
    for pc,local in rows.items():
        out.add(pc,previous.QUEUE,(*range(4,20),*range(24,52)))
        assert len(out.rows[pc])==40*(16+28)
        out.rows[pc].update(local)


def decimal(code,graph,out):
    _,edges,rev,calls=graph
    thermal.incoming(graph,0x3b69c,{0x33928})
    thermal.incoming(graph,0x3b97c,{0x3b6fe,0x3b718,0x3b76a})
    assert rev[0x33914]=={0x33912,0x3391e}
    straight(code,rev,0x33914,'8c010196f80120812032d1f3be016f5f7f4fc8010f944edb')
    assert code[0x3c6:0x3d1]==b'NANINITYINF'
    assert code[0x3bb52:0x3bb58]==bytes.fromhex('992788270895')
    # Classify every byte that can admit the next input load. All
    # loops stop at NUL. The (potentially one-past) incremented pointer
    # is only dereferenced after a successful class test.
    for c in range(256):
        digit=(c-48)&255
        consume=(c==32 or ((c-9)&255)<5 or c in (43,45) or digit<10
                 or digit==254 or c&0xdf==69)
        assert consume==(c in b' \t\n\v\f\r+-0123456789.eE')
        folded=(c+32 if 65<=c<91 else c)
        if consume or folded in b'nainfty':
            assert c!=0
    assert edges[0x3b74c]=={0x3b6c4} and rev[0x3b75a]=={0x3b758}
    assert rev[0x3b7a6]=={0x3b7a4} and rev[0x3b816]=={0x3b814}
    assert rev[0x3b822]=={0x3b820} and rev[0x3b86a]=={0x3b868}
    assert rev[0x3b980]=={0x3b97e,0x3b9a2}
    # The second literal comparison begins three bytes after a full
    # INF match. strncasecmp_P compares only nonzero flash characters.
    for pc in (0x3b6cc,0x3b6e8,0x3b7a6,0x3b816,0x3b86a,0x3b986):
        out.add(pc,PAYLOAD[:1],range(96))
    for pc in (0x3b75a,0x3b822):
        out.add(pc,PAYLOAD[:1],range(95))


def verify(code,graph,objects,interrupts,remaining,uses):
    for body in LIB:
        text.block(code,graph,*body)
    out=previous.Targets(code,objects)
    # First loop loads five defaults, second writes four fitted drivers.
    _,edges,rev,calls=graph
    assert code[0x36082:0x360b6]==bytes.fromhex(
        '85efe82e87e0f82e8aef97e0d70124912d9331968a179b07d1f710e0f70141917f011f5f50e0516061e0812f0e94dc351430a1f7')
    assert rev[0x36090]=={0x3608e,0x3609a} and rev[0x3609e]=={0x3609c,0x360b4}
    assert calls[0x360ae]==0x6bb8
    out.add(0x36092,previous.obj(0x7f5,5),repeat=5)
    out.add(0x360a0,previous.obj(0x7f5,5),repeat=4)
    transfers(code,graph,out)
    comparisons(code,graph,out)
    decimal(code,graph,out)
    assert out.rows.keys()<=remaining and mem.counts(code,out.rows)==(4,12)
    return out.rows


def controls(code,graph,objects,interrupts,remaining,uses):
    def reject(c=code,g=graph,obj=objects):
        try:
            verify(c,g,obj,interrupts,remaining,uses)
        except AssertionError:
            return
        raise AssertionError('libc counterexample accepted')

    mutations=(0x3608a,0x360b2,0xd554,0xd574,0x3c5fe,0x3c60c,0x3b978,
               0x12cc8,0x12c14,0xa346,0x23250,0x3b986,0x3b818,0x3c6)
    for p in mutations:
        changed=bytearray(code)
        changed[p]^=1
        reject(c=changed)
    truncated=(0x7f9,0x788,0xc63+39*65+51)
    for p in truncated:
        small=objects.copy()
        del small[p]
        reject(obj=small)
    tables,edges,rev,calls=graph
    bypass=(0x3c5f0,0x3c602,0x3c5d6,0x3b69c,0x3b97c)
    for p in bypass:
        bad=rev.copy()
        bad[p]=rev[p]|{0xd554}
        reject(g=(tables,edges,bad,calls))
    return len(mutations)+len(truncated)+len(bypass)
