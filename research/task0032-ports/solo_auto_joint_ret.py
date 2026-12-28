"""X44 #2995. Reuse DMS bounds across the RET at 0x2077e."""
from functools import partial
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import solo_m400_timing as build
import solo_native_stack as stack
from solo_tx_dms_zstage import chain,dms

RET,CLI = 0x2077e,0x91e0
SITES = {0xec26,0x28454,0xe7f6,0xe802}


def check(code,edges,reverse,calls):
    # All incoming edges from outside the function, including jump tables.
    # Return edges from its callees resume at the in-function CALL successor.
    sites={0x91da,0x97b4,0x9c3a}
    assert {(p,q) for p,pred in reverse.items() if 0x2073e<=p<=RET
            for q in pred if not 0x2073e<=q<=RET}=={(0x2073e,q) for q in sites}
    assert all(calls[q]==0x2073e and edges[q]=={q+4} for q in sites)
    assert code[RET:RET+2]==bytes.fromhex('0895') and not edges[RET]
    # IN SREG and CLI, or MOV followed by RJMP / LDS. Each short
    # continuation admits the third selection after 5+1+2 clocks.
    for p,hexbytes in ((0x91de,'0fb7f894'),(0x97b8,'c82e73cd'),(0x9c3e,'c82e80912404')):
        assert code[p:p+len(hexbytes)//2]==bytes.fromhex(hexbytes)
        assert edges[p]=={p+2}
    assert 5+1+2 < 5+1+151
    return RET


def prepare(archive):
    if not __debug__:
        raise RuntimeError('Assertions required')
    assert sha256(Path(archive).read_bytes()).hexdigest()==build.ARCHIVE
    with ZipFile(archive) as z:
        elf=z.read('RF2000-X44/build/Repetier.ino.elf')
    code=elf[148:247464]
    assert sha256(code).hexdigest()=='a69f29cb84c19eaafae2ffcfef81fc9288afd8e14cf1d705b13ce4eb76c8079a'
    _,edges,reverse,calls=stack.graph(code)
    return check(code,edges,reverse,calls)


def refine(proof,case):
    assert proof==RET
    name,tx,first,pairs,table,adjusted,short,fresh,rows,fees,costs,inside,gap,pending = case
    out=dict(pairs)
    for empty in (True,False):
        group={k:b for k,b in pairs.items()
               if k[1]==RET and k[0] in SITES and (k[0] in dms.NULL)==empty}
        if not group:
            continue
        caps=table | adjusted if empty else table
        assert tuple(caps[RET])==(5,6,347,348,350,352,365)
        # No foreground publication of a new active slot. In the NULL
        # model a new Timer1 cannot retire before all seven selections.
        delay=caps[CLI][0]
        assert delay==(151 if empty else 286)
        curves={RET:(5,6,6+delay)+tuple(caps[RET][3:])}
        active,returns=(short,{}) if empty else fresh
        result=chain.check(group,rows,fees,curves,active,returns,costs,gap,pending,
                           allowed=partial(dms.pref.allowed,tx=tx,earliest=first),prefixes=inside)
        for k,b in group.items():
            left=b & result.get(k,0)
            if left:
                out[k]=left
            else:
                del out[k]
    return out
