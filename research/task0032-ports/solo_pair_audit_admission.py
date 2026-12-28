"""X44 #2997/#1433, foreground hits and UDRE mask across Timer1.

Pass both ZIPs, origin sets, and the two directories made by
solo_pair_audit_foreground.py. Uses the indirect-store preconditions
and active-vector set of solo_irq_mask. Assertions required.
"""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

import solo_build_check as paired
import solo_build_print as images
import solo_irq_mask as mask

irq = mask.irq
FIELDS = ('execute','print','open','queue','tx','both','timer1','nested')


def names(archive,sites):
    with ZipFile(archive) as source:
        syms = source.read(images.BOARD+'/symbols.txt')
    assert sha256(syms).hexdigest()==images.PINS['symbols.txt']
    labels = [(int(m[1],16),m[2].decode()) for m in re.finditer(
        rb'^([0-9a-f]{8}) (?:[0-9a-f]{8} )?[tTwW] (.+)$',syms,re.M)]
    # Select the closest text symbol. The floating-point helpers have
    # overlapping ranges and additional labels without an explicit size.
    result = {pc:max(s for s in labels if s[0]<=pc)[1] for pc in sites}
    assert result[0x3be36]=='__fixsfsi' and result[0x3bbf8]=='__fp_szero'
    return result


def direct(code,sites):
    for vector,reached in sites.items():
        stores = {pc for pc in reached if irq.word(code,pc)&0xfe0f==0x9200
                  and irq.word(code,pc+2)==0xc1}
        assert stores == ({0x29f18} if vector==26 else set())
    assert [irq.word(code,p) for p in range(0x29f12,0x29f1c,2)] == [
        0x9180,0x00c1,0x7d8f,0x9380,0x00c1]  # LDS, ANDI 0xdf, STS


def invariant(path,pins):
    code,graph = mask.verify(path,pins)
    # mask.verify calls objects.verify and requires exact target sets.
    assert all(0xc1 not in group for group in mask.objects.expected().values())
    sites = {17:{p for p,calls in graph}}
    sender = {}
    for v in irq.VECTORS:
        if v!=17:
            sites[v] = irq.audit(code,v,edges=sender if v==26 else None)[1]
    direct(code,sites)
    for op,prior in ((0x29f18,0x29f16),(0x29f16,0x29f12)):
        assert {k[0] for k,edges in sender.items() for dst in edges if dst[0]==op}=={prior}
    # Change a Timer1 store into a UCSR0B store, then remove the clear
    # inside vector 26. The original CFG still has the right widths.
    for address,value in ((0xe788,0xc1),(0x29f16,0xff)):
        copy = bytearray(code)
        assert copy[address]!=value
        copy[address] = value
        try:
            direct(copy,sites)
        except AssertionError:
            continue
        raise AssertionError(('accepted bad UDRIE0 write',address))
    print('UDRIE0',path.name,'stores',1,'rejected',2)
    return sites


def counts(d,a,raw,sites):
    result = defaultdict(Counter)
    opens,arms = Counter(),Counter()
    for (pc,phase,irq_active,can,queued,udrie,kind),n in json.loads(raw):
        assert pc in sites and phase in (0,1,2) and n>0
        assert not irq_active
        r = result[pc]
        if kind=='execute':
            r['execute'] += n
            r['print'] += n*(phase==1)
        elif kind=='open':
            assert can
            r['open'] += n
            r['queue'] += n*queued
            r['tx'] += n*udrie
            r['both'] += n*(queued and udrie)
            opens[phase,pc,queued,udrie] += n
        else:
            assert kind=='timer1' and can
            r['timer1'] += n
            r['nested'] += n*udrie
            arms[phase,pc,queued,udrie] += n
    assert all(arms[k]<=opens[k] for k in arms)
    def stage(t):
        return 0 if t<d['commands'][7] else 1 if t<d['commands'][264] else 2
    # Check every admission against the independent, unchanged old rows.
    assert arms==Counter((stage(t),p,bool(count),False) for t,p,w,count,*_ in a['entries'] if p in sites)
    admissions = sum(arms.values())
    live = sum(n for (phase,*_),n in arms.items() if phase==1)
    assert (admissions,live) == {0:(56,11),200:(60,15),275:(62,17),500:(63,18)}[d['ms']]
    assert not any(u for phase,p,q,u in opens if phase==1)
    count = sum(n for (phase,*_),n in opens.items() if phase==1)
    assert count=={0:15557,200:16641,275:18020,500:22766}[d['ms']]
    for when in (0,1,2):
        show = [(hex(pc),n) for (phase,pc,q,u),n in opens.items() if phase==when and q and u]
        tx = sum(n for (phase,pc,q,u),n in opens.items() if phase==when and u)
        accepted = sum(n for (phase,*_),n in arms.items() if phase==when)
        assert sum(n for pc,n in show)==(58 if when==0 else 0)
        print('FG_PHASE',d['ms'],when,'timer1',accepted,'tx',tx,'both',show)
    return result


def summary(sets,stats,functions):
    def group(group_pcs):
        return tuple(sum(bool(stats[pc][f]) for pc in group_pcs) for f in FIELDS)
    assert all(functions[pc]=='Commands::serviceStrainGauge()' for pc in stats if stats[pc]['both'])
    expected = {('84','initial'):(55,32,44,30,20,8,12,0),
                ('74','initial'):(42,29,36,27,15,7,9,0)}
    print('FG_FIELDS',FIELDS)
    for price in ('84','74'):
        for label in ('initial','early'):
            raw = sets[price][label]
            places = {pc for _,pc in raw}
            assert group(places)==expected.get((price,label),(4,4,4,4,0,0,0,0))
            assert group([pc for _,pc in raw])[5]==(0 if label=='early' else 35 if price=='84' else 31)
            print('FG_GROUP',price,label,len(places),group(places),
                  'projection',group([pc for _,pc in raw]))
    for fn in sorted(set(functions.values())):
        at = {p for p,name in functions.items() if name==fn}
        print('FG_FUNCTION',len(at),group(at),fn)
    for p in sorted({p for _,p in sets['84']['early']}):
        print('FG_EARLY',hex(p),[stats[p][f] for f in FIELDS],functions[p])


def run(first,second,sets,arduino,native):
    data = sets.read_bytes()
    assert sha256(data).hexdigest()=='ed89571d3f9a2e01b458abd11086ac0844d30cf49a32e145675ffb8564a201b7'
    groups = json.loads(data)['pairs']
    sites = {p for _,p in groups['84']['initial']}
    assert len(sites)==133 and {p for _,p in groups['74']['initial']}<=sites
    functions = names(first,sites)
    assert functions == names(second,sites)
    paired.pair(arduino,native)
    digest = sha256()
    stats = defaultdict(Counter)
    for ms in paired.PAUSES:
        path = f'foreground{ms}.json'
        raw = (arduino/path).read_bytes()
        digest.update(raw)
        assert not (arduino/path).samefile(native/path) and (native/path).read_bytes()==raw
        d,a = (json.loads((arduino/f'{k}{ms}.json').read_bytes()) for k in ('stop','arrivals'))
        for p,row in counts(d,a,raw,sites).items():
            stats[p].update(row)
    assert digest.hexdigest()=='c93102eebcfbb1a05ba1aed8247a74713bb67fa7031f5d43e75f2ece718cbef7'
    summary(groups,stats,functions)
    assert invariant(first,irq.PINS[0])==invariant(second,irq.PINS[1])
    print('FG_PAIR',digest.hexdigest(),'releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=6:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
