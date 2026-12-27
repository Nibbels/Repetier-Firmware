"""Match six Solo #2995 TX histories to the normal-start Timer0 proof.

Run after solo_tx_grid and solo_rx_audit with the same firmware, Arduino
archive, trace directory, admission directory and N238 peak directory.
"""
from bisect import bisect_left
from collections import Counter
from functools import partial
from hashlib import sha256
import json
from zipfile import ZipFile
from pathlib import Path
import sys

import solo_rx_audit as audit
import solo_tx_grid as grid
from solo_tx_queue import edges, extend, phase, SIX

PRICE = (724,835,793,793)
PROOF = "aacb1107775f47b5921ce2e43834532b404663542ec8c122bdb975c80e7bf431"
POSITIONS = [(j,k) for j,size in enumerate([22]*256+[10,10,14]) for k in range(size)]


def masks(results, rows, prior):
    parts = grid.geometry()
    digest = sha256()
    for pc, times in sorted((rows | prior).items()):
        bits = sum(part & grid.allowed(times,cost) for part,cost in zip(parts,PRICE,strict=True))
        if pc in prior:
            assert bits == grid.FULL
        else:
            digest.update(pc.to_bytes(4,"little"))
            digest.update(bits.to_bytes(grid.PERIOD//8,"little"))
        results[pc] = bits
    assert len(prior)==3691 and len(rows)==347 and len(results)==4038
    assert digest.hexdigest()==PROOF
    assert sum(v!=grid.FULL for v in results.values())==225
    assert {p for p,v in results.items() if not v}==set(SIX)


def tables(results,g,root,ins,irq,gate,prior,passed):
    current=edges.prefixes(g,ins,irq,prior,gate,refine=partial(extend,{}))
    assert current.keys()==prior.keys()
    masks(results, {p:t for p,t in current.items() if p not in passed},
          {p:t for p,t in current.items() if p in passed})


def transport(archive):
    with ZipFile(archive) as z:
        tx=json.loads(z.read("task0032/linked-transport.json"))["boards"][grid.m.BOARD]["udre"]
        assert [(r["cycles"],r["writes"],r["first_write"]) for r in tx]==[
            ([61],0,[]),([74,78,84],1,[42])]


def credits(d):
    # Reconstruct the finish of each LF from TX selections and the
    # UART rate. Do not trust the sender's ACK times to infer credit.
    sent=[]
    end=0
    for _,start,reti in d["rows"]["26"]:
        assert reti-start in (61,74)
        if reti-start==74:
            end=max(start+42,end)+640
            sent.append(end)
    assert len(sent)==len(d["tx"])
    acks=[]
    for n in range(15,274):
        line=f"ok {n}\r\n"
        assert d["tx"].count(line)==1
        lf=d["tx"].index(line)+len(line)-1
        acks.append([n,sent[lf]])
    assert acks==d["acknowledgements"]
    return [t for _,t in acks]


def exclude(d,t,end,i,acks):
    """Use only the prefix through TX selection. ACK times at or after t
    cannot authorize even the start of a byte completing by TX RETI.
    """
    assert end-t <= grid.TX == 84 < 640
    if i==5734:
        return "finished",0
    assert i
    first=max(t+1,d["reads"][i-1][0]+640)
    if first>t+grid.TX:
        return "spacing",first-t-grid.TX
    if i==68:
        # Even the seventh command has not yet been reached.
        assert d["commands"][6]>t
        return "pre_N15",0
    j,pos=POSITIONS[i-68]
    ack=acks[:bisect_left(acks,t)]
    assert j>=6 and j-len(ack)==5
    # Counterexample to this exclusion with *one* extra packet credit.
    # Preserve the original 640 clocks of host response even here.
    start=max(first,ack[j-6]+(pos+2)*640)
    assert start<=end
    return "credit",end-start+1


def inspect(d,results,seen,first,rows,expected):
    acks=credits(d)
    check=audit.pauses.print_check
    nested,hits=check.nested_tx(d)
    assert len(nested)==expected
    b0=d["rows"]["22"][0][0]
    o0=d["rows"]["23"][0][0]
    assert (b0-o0)%16384==4160
    assert all(end-start<=PRICE[n%4] for n,(_,start,_,end) in enumerate(d["rows"]["22"],1))
    ends=[x[0] for x in d["reads"]]
    assert len(ends)==68+len(POSITIONS)==5734 and all(b-a>=640 for a,b in zip(ends,ends[1:]))
    assert d["acknowledgements"]==sorted(d["acknowledgements"],key=lambda x:x[1])
    assert d["commands"][6]<d["packets"][0][1]
    groups={}
    for (t,end),(start,pc,o,c,a) in zip(nested,d["nested"],strict=True):
        assert t==start and end-t in (61,74)
        i=bisect_left(ends,t)
        assert not i or d["rows"]["25"][i-1][-1] <= t
        assert i==len(ends) or ends[i]>t
        assert o-t == 1+(o0-t-1)%16384
        if t < b0:
            assert c==b0 and i==0 and results[pc]!=grid.FULL
            assert t+grid.TX < d["states"][0]["at"] == d["sender"][0][0]-10000
            group="startup"
        else:
            assert c-t == 1+(b0-t-1)%4096 == 1+(o-t+63)%4096
            assert ((c-b0)//4096+1)%4 == ((c-o-64)//4096)%4
            mask=results[pc]
            group=("all" if mask==grid.FULL else "six" if not mask else
                   "in" if mask>>(o-t-1)&1 else "out")
        detail=exclude(d,t,end,i,acks) if group in ("out","six") else None
        row=(pc,i,end,o,c,a,group,detail)
        assert seen.setdefault(t,row)==row
        # Coalesce only identical AVR input and credit histories.
        ref=first.setdefault(t,d)
        if ref is not d:
            assert ref["reads"][:i]==d["reads"][:i]
            for key in ("commands","acknowledgements"):
                def past(x):
                    return [v for v in x[key] if (v if key=="commands" else v[1])<t]
                assert past(ref)==past(d)
        groups[t]=group
        rows[group]+=1
    actual=[]
    for i,_,pc,t,end,due,read,p,b,a in hits:
        assert groups[t] in ("all","in") and results[pc]>>(p-1)&1
        assert d["rows"]["25"][i-1][-1]<t<due<=end<read
        assert d["rows"]["25"][i][-1]<ends[i+1]
        actual.append((i,pc,groups[t],p,b,due-t,read-due))
    expected_hits=[(56,0xec12,"in",2950,3014,53,55)]
    if d["ms"]==275:
        expected_hits.extend([(5027,0x2ed9a,"all",9767,1639,2,106),
                              (5028,0x2d290,"all",9127,999,2,107)])
    assert actual==expected_hits
    print("CREDIT", d.get("pauseTicks",d["ms"]), Counter(groups.values()),actual,flush=True)


def run(results,folder,slots,peaks):
    read=audit.read
    base=read(folder/"binary.json")
    audit.pauses.print_check.check(base,"binary")
    seen,first,rows={}, {}, Counter()
    # Corrupt the full-wire stamp, then one contributing vector.
    index=next(i for i,(_,a,b) in enumerate(base["rows"]["26"]) if b-a==74)
    damaged=base["rows"]["26"][index]
    assert audit.reject(lambda:credits(base),
                        (base["acknowledgements"][0],1,base["acknowledgements"][0][1]+1),
                        (damaged,2,damaged[1]+61))==2
    more=[]
    for ms,count in ((0,859),(200,859),(275,820),(500,807)):
        d=read(folder/f"stop{ms}.json")
        audit.pauses.inspect(d,ms,base)
        inspect(d,results,seen,first,rows,count)
        if ms in (200,275):
            s=read(slots/f"opportunities{ms}.json")
            audit.opportunities(d,s)
            shifted=read(peaks/f"peak{ms}.json")
            audit.peak(d,s,shifted,read(peaks/f"ages{ms}.json"))
            more.append(shifted)
    assert len(seen)==1128
    for d,count in zip(more,(865,842),strict=True):
        inspect(d,results,seen,first,rows,count)
    total=Counter(row[-2] for row in seen.values())
    assert len(seen)==1349 and total=={"all":893,"in":338,"out":71,"six":45,"startup":2}
    assert rows=={"all":3399,"in":1210,"out":271,"six":160,"startup":12}
    pcs={row[0] for row in seen.values() if results[row[0]]!=grid.FULL}
    residual=[row for row in seen.values() if row[-1]]
    assert all(r[0] in pcs for r in residual)
    assert len(pcs)==22 and len(residual)==116 and len({r[0] for r in residual})==11
    excluded=Counter(r[-1][0] for r in residual)
    assert excluded=={"finished":13,"spacing":4,"pre_N15":3,"credit":96}
    assert min(v for *_,(reason,v) in residual if reason=="spacing")==183
    blocked=[r for r in residual if r[-1][0]=="credit"]
    assert sum(r[1]<5700 for r in blocked)==89
    extra=sum(r[-1][1] for r in blocked)
    assert extra==6870
    assert len([r for r in residual if r[6]=="six"])==45
    assert {r[0] for r in residual if r[6]=="six"}=={0xe7a6,0xe7a8,0x2d32c}
    print("CREDIT_TOTAL",rows,total,excluded,"one_extra",extra,"releaseProof=False")


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    root,archive,*paths=(Path(x).resolve() for x in sys.argv[1:])
    results={}
    phase.run(root, archive, follow=partial(tables,results))
    transport(archive)
    run(results,*paths)
