"""X44 #2995, conditional first COMPA threshold at each remaining DMS origin.

Same three inputs as solo_tx_dms_null, with assertions enabled.
"""
from functools import partial
from pathlib import Path
import sys

import solo_tx_dms_null as dms


# Old Timer1 PC, first allowed COMPA selection for TX up to 84/74.
# None means no DMS pair remains even with immediate COMPA.
LIMITS = {0xe7a8:(286,276), 0xe7f4:(86,76), 0xe7f6:(1339,1329), 0xe802:(1333,1323),
          0xe8f4:(87,77), 0xe8f6:(87,77), 0xec24:(86,76), 0xec26:(1092,1082),
          0x28454:(1015,882), 0x2d216:(1110,1100), 0x31464:(90,None)}


def verify(name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
           costs,inside,gap,pending):
    if name != 'broad' or first != 1:
        return
    pairs = {k:b for k,b in remaining.items() if 0x9034 <= k[1] < 0x9df2}
    assert len(pairs) == {84:79, 74:71}[tx]
    limits = {pc:values[tx == 74] for pc,values in LIMITS.items() if values[tx == 74]}
    assert {pc for pc,p in pairs} == limits.keys()

    for pc,limit in sorted(limits.items()):
        group = {k:b for k,b in pairs.items() if k[0] == pc}
        curves,entry = (table | adjusted,(short,{})) if pc in dms.NULL else (table,fresh)
        def check(earliest):
            result = dms.chain.check(group,rows,prices,curves,*entry,costs,gap,pending,
                    allowed=partial(dms.pref.allowed,tx=tx,earliest=earliest),prefixes=inside)
            assert all(bits & ~group[key] == 0 for key,bits in result.items())
            return result
        assert not check(limit)
        witness = {hex(p):b.bit_count() for (_,p),b in check(limit-1).items()}
        assert witness
        if limit == max(limits.values()):
            assert pc == 0xe7f6 and witness == {
                '0x93a8':164 if tx == 84 else 62, '0x93aa':232 if tx == 84 else 96}
        if pc == 0xec26:
            assert witness == {'0x92aa':10196}
        print('DMS_LIMIT',tx,hex(pc),len(group),limit,witness,'releaseProof=False',flush=True)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    dms.run(*(Path(x).resolve() for x in sys.argv[1:]),follow=verify)
