"""Check the exact #2935 to #2942 projections, with bounded timing changes.
Do not assume all unrelated cycle counts remain invariant.
"""
import os, re
from hashlib import sha256
import json, sys
from zipfile import ZipFile

GROUPS = ('Z','continuousChainCases','nestedChainCases','stableCmpChainCases')
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
EXPECTED_ELF = [['1a27136d073f91768b38bfb38da45b01352e66243b061a04dd127dd01cfe3fac',
  'bdf5da241855e3c753f9a85553d0c17367e41534e58f35578a6963ab1dc024ad',
  '8bcb7a94f56a8be5c8ba8c3f3e43106ef2008ff26c8f2716055532a2167e1035',
  '26b49dcf964589a19848b8f070c5348be8ec7dde934676bc846ac25de0422085'],
 ['eb938e838d6fee6a2e9da8eb550abab1ca2131ba2db31eb3ddd021827c90efd2',
  '73b9687e3494891a60b48c1802473a484ac4a617e320c70229471af38dd07b8f',
  'eae8f8014bfda2cbfa0f28317c68e686573eaca41755d4ac1e29c3c423a58844',
  'e7f3c650b0bc1c3ea1e5103363b7803f83e9382ef7744ccf271b34087c9038ce']]

def read(fn, commit, digest, elf, extra_fields=None):
    out={}
    with ZipFile(fn) as z:
        sm=json.loads(z.read('summary.json'))
        assert not sm['failures'] and len(sm['targets'])==4
        assert sm['sha']==commit and re.fullmatch('[0-9a-f]{40}',commit)
        with open(fn,'rb') as archive:
            assert sha256(archive.read()).hexdigest()==digest
        assert set(sm['targets'])==set(BOARDS)
        for board,expected in zip(BOARDS,elf):
            assert sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()==expected
            assert sm['targets'][board]['elf_sha256']==expected
        print('bound',commit,digest,flush=True)
        for k in ['linked-z-chain','linked-advance-debt']:
            r=json.load(z.open('task0032/'+k+'.json'))
            assert r['candidate_sha']==sm['sha']
            if k=='linked-advance-debt':
                assert r['releaseProof'] is False
            assert set(r['boards'])==set(BOARDS)
            for b,board in r['boards'].items():
                assert b in sm['targets']
                for group,count in ([('Z',66)] if k=='linked-z-chain' else [
                    ('continuousChainCases',18),('nestedChainCases',8),('stableCmpChainCases',8)]):
                    rows=board if group=='Z' else board[group]
                    assert len(rows)==count
                    for i,row in enumerate(rows):
                        if group=='Z':
                            fields='name delta rate negative profile dynamicScale staticScale scaleChanges ratio correction advance calls zero_slot_deferrals service_only serialNominalEServices serialNominalECycles elapsed_ticks z_net'
                        elif group=='continuousChainCases':
                            fields='maximum joinRate ratioUnits finalRatioUnits advance intervalTicks completedSlots nominalESlots minimumSignedPending maximumSignedPending maximumObservedHeldAgeCycles maximumPending maximumExactLagCycles netBase netPhysicalE nominalDebtRetries maximumObservedOutstandingAgeCycles'
                        else:
                            fields='initialTimer0PrescalerPhase maximum ratioUnits advance stableCmpTarget intervalTicks completedSlots physicalRises finalPending maximumAtomicPending maximumOutstandingAgeCycles maximumDeliveredAgeCycles nominalRetryCount cancelledOppositePairs'
                        extra=(extra_fields or {}).get(group, ())
                        out[b,group,i]=project(group,i,row,fields.split()+list(extra))
            del r
    assert len(out)==400
    return out


def project(group,i,row,fields):
    if group=='Z':
        fields+='counts logical_profile_sha256 primary_rise_count primary_min_gap primary_max_gap z_min_gap z_min_high z_min_low z_min_dir_setup z_min_dir_hold max_cycles own_cycles'.split()
        deadlines=row['successorDeadlines']
        assert all(d['programmedSuccessorSlack']>0 for d in deadlines)
        row['negativeNominal']=sum(d['nominalSuccessorSlack']<0 for d in deadlines)
        fields.append('negativeNominal')
    else:
        assert row['releaseProof'] is False
        fields.append('segments')
        assert row['completedSlots']==sum(s[0] for s in row['segments'])
        if group==GROUPS[1]:
            fields+='heldSingleton minimumBaseResidual maximumBaseResidual'.split()
            assert row['heldSingleton']==(-1 if i==15 else 0)
            assert row['netBase']-row['netPhysicalE']==row['heldSingleton']
        else:
            fields+='cmpPhysicalRises minimumObservedDirectionSetupCycles'.split()
            assert row['finalPending']==(-1 if group==GROUPS[2] and i in (3,7) else 0)
            assert row['cmpPhysicalRises']==abs(row['stableCmpTarget'])
            assert row['minimumObservedDirectionSetupCycles']>=2560
    return {f:row[f] for f in fields}


def fingerprint(values):
    return sha256(json.dumps(values,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


# Projection hashes for #2935 and exact indexed old/new differences for #2942.
# Include board, zero-based index, field and both values. Do not export raw traces.
PINS = {'Z': ('e565f752bb7cd025b481bd1e3c080675b6fda406f7c84c6170a9cae76dfdca7c',
       {'elapsed_ticks': (16, 'eff346640d8fe68bbcb3b05fe169bc4034b94711036d80ae6064399413dbd449'),
        'max_cycles': (264, 'cca316cba0967aca2bfe21440fa9722c07558cdc73ce092e6188065d72834034'),
        'negativeNominal': (1, '1020011cf1c19a8cea557e6442bb6e1e5a6f98b71b246ae3f1e824db7718f0b3'),
        'own_cycles': (264, '3b34e1a2989f2076aaf537e6cce3a13588408a002efd516953cd939f0048e65b')}),
 'continuousChainCases': ('25afbc3e499d61a26a8f7828998d0787ade9a2320ce2f724b5e789f7733e9993',
                          {'maximumExactLagCycles': (21, 'd960ec416d0f6244f8a4edb0b6be514602286a7377a1d4bfbd795362e30747e4'),
                           'maximumObservedHeldAgeCycles': (35, '4613dd55294eb47c615bde8017a2aa505eb29aa2594f30e6aa07cdaedac9b342'),
                           'maximumObservedOutstandingAgeCycles': (22, 'ee1aba5c2ca61e39c98f7f29385464202130272e6759397eac298f39c8c00527'),
                           'maximumPending': (4, '05625fedca7f150a5eebef09d48f53e999d7679064472de07e37f79f84e609bf'),
                           'maximumSignedPending': (4, '05625fedca7f150a5eebef09d48f53e999d7679064472de07e37f79f84e609bf'),
                           'minimumBaseResidual': (5, '19d058bf05121f3813f2b4ad420a28c4d961a86fb37b137eeb25b728edd20a8f'),
                           'minimumSignedPending': (2, '41eff365f9e97aad9990b310080801878a5ac77c57fe8122f050870ef2a6745e'),
                           'nominalDebtRetries': (1, 'b018500820a111080b0f68aa76a5408e5a943d8ec47e07a8f77a2a26ce8e6985')}),
 'nestedChainCases': ('d0fd6e75c65aabf42fa6277198b94c80ae111a7c65b00ff9de923c2084ded39c',
                      {'maximumDeliveredAgeCycles': (10, 'bcc737bf011e321fd6e3df6e9f74e3941283583082b2cf4722b4fd7f244e34bb'),
                       'maximumOutstandingAgeCycles': (10, 'e907babb087a8017739f237d55aaf736db67d21ae93f6ebc4a8cd1dff9fe00d8'),
                       'minimumObservedDirectionSetupCycles': (6, '62eececd530477b6110d7806e7fd44c901aa9cde5c4561ac3d8543f6a2d7a1d1')}),
 'stableCmpChainCases': ('913a72d2931732d25f54dcb6b958b44c4f6b151cf1317c302ec796fbb7c70ef0',
                         {'maximumDeliveredAgeCycles': (16, '8361075cab5734a19bc8bf37312f6dfe4d3c63a7a645dc9c0f36e224eeb9d151'),
                          'maximumOutstandingAgeCycles': (16, 'b1a85054fbc7f3f45bf39580bf2a82baff98912cb41d16df20ba210a59a88c16'),
                          'minimumObservedDirectionSetupCycles': (24, '7448e57c9e35161c1b5d9505ba0d047b9d245fbde4334cc101c92554bba3c800')})}

def check(a,b):
    assert a.keys()==b.keys()
    for g in GROUPS:
        keys=sorted(k for k in a if k[1]==g)
        original=[(k,a[k]) for k in keys]
        assert fingerprint(original)==PINS[g][0],g
        changes={}
        for k in keys:
            assert a[k].keys()==b[k].keys()
            for f,x in a[k].items():
                y=b[k][f]
                if fingerprint(x)!=fingerprint(y):
                    changes.setdefault(f,[]).append((k[0],k[2],x,y))
        allowed=PINS[g][1]
        assert set(changes)==set(allowed),(g,changes.keys() ^ allowed.keys())
        for f,rows in sorted(changes.items()):
            assert (len(rows),fingerprint(rows))==allowed[f],(g,f)
            high=max(rows,key=lambda r:r[3]-r[2])
            print(g,f,len(rows),'increases',sum(y>x for _,_,x,y in rows),'largest delta',high)
        if g=='Z':
            assert all(y-x==-18 and 60<=i<=63 for _,i,x,y in changes['elapsed_ticks'])
            assert all(y<x for f in ('max_cycles','own_cycles') for _,_,x,y in changes[f])
        else:
            pending,age=(('maximumPending','maximumObservedOutstandingAgeCycles')
                         if g==GROUPS[1] else ('maximumAtomicPending','maximumOutstandingAgeCycles'))
            assert all(b[k][pending]<=a[k][pending] for k in keys)
            assert max(b[k][age] for k in keys)<=max(a[k][age] for k in keys)
    print('PASS 264 Z and 136 E chain projections. 12 held reverse singletons remain. No release proof.')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    old,new=sys.argv[1:]
    a=read(old,'6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880',
           'a7d6488d5dd2bdac00bffd73adefd21d5c228613525b31022f20a1b4dd65d400',EXPECTED_ELF[0])
    b=read(new,os.environ.get('TARGET_SHA','89618dd71560252616ab79eb79d4cd55cd055523'),
           os.environ.get('ZIP_SHA','1eac156e42e073d44a5ed84e629cbf1986f042c58578e69ce6f4056cab45cca9'),EXPECTED_ELF[1])
    check(a,b)
