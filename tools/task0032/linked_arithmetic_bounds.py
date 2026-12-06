"""Fail-closed acyclic own-cycle upper bound for linked arithmetic helpers.

Counts all CFG paths, even infeasible branches. AVR ATmega2560, 22-bit PC.
Optional exact fallback symbol: report path overhead outside its body,
not a bound on the fallback itself. No nested IRQ or peripheral timing.
"""
from functools import lru_cache

ONE=set("adc add and andi asr bld bst clr com cp cpc cpi dec eor in inc ldi lsl lsr mov movw neg nop or ori out rol ror sbc sbci ser sub subi swap tst".split())
TWO=set("adiw sbiw ld ldd lds st std sts push pop mul muls mulsu fmul fmuls fmulsu".split())
THREE={"lpm","elpm"}
SKIP={"cpse","sbrc","sbrs","sbic","sbis"}

def acyclic_bounds(img,symbol,fallback=None,required_branches=None):
    # Only use a constrained branch after the caller has independently
    # established its actual instruction/operand and input-domain guard.
    required_branches=required_branches or {}
    observed_branches=set()
    start=img.symbols[symbol];size=img.sizes[symbol]
    code={a:(n,op,args) for a,(n,op,args,_) in img.code.items() if start<=a<start+size}
    assert sum(n for n,_,_ in code.values())==size,(img.board,symbol,size)
    fallback_address=img.symbols[fallback] if fallback else None
    active=set()
    @lru_cache(None)
    def walk(pc,used):
        state=(pc,used)
        assert state not in active,(img.board,symbol,"cycle",hex(pc))
        assert pc in code,(img.board,symbol,"non-code target",hex(pc))
        active.add(state)
        n,op,args=code[pc];nextpc=pc+n
        def follow(target,cycles,used_fallback=used):
            return {k:v+cycles for k,v in walk(target,used_fallback).items()}
        def merge(a,b):
            return {k:max(a.get(k,0),b.get(k,0)) for k in a.keys()|b.keys()}
        if op=="ret":
            result={"fallback" if used else "fast":5}
        elif op.startswith("br"):
            assert len(args)>=1 and args[-1].startswith(".")
            target=nextpc+int(args[-1][1:])
            if pc in required_branches:
                observed_branches.add(pc)
                result=follow(target,2) if required_branches[pc] else follow(nextpc,1)
            else:
                result=merge(follow(nextpc,1),follow(target,2))
        elif op in SKIP:
            assert nextpc in code
            width=code[nextpc][0]
            result=merge(follow(nextpc,1),follow(nextpc+width,1+width//2))
        elif op in ("jmp","rjmp","call","rcall"):
            dest=nextpc+int(args[0][1:]) if op.startswith("r") else int(args[0],0)
            cycles={"jmp":3,"rjmp":2,"call":5,"rcall":4}[op]
            if op in ("jmp","rjmp") and dest in code:
                result=follow(dest,cycles)
            else:
                assert fallback_address is not None and dest==fallback_address and not used,(
                    img.board,symbol,"unreviewed transfer",hex(pc),op,hex(dest))
                result=follow(nextpc,cycles,True) if op in ("call","rcall") else {"fallback":cycles}
        else:
            assert op in ONE|TWO|THREE,(img.board,symbol,hex(pc),op)
            result=follow(nextpc,1 if op in ONE else 2 if op in TWO else 3)
        active.remove(state)
        return result
    result=walk(start,False)
    assert observed_branches==set(required_branches),(img.board,symbol,required_branches,observed_branches)
    return result
