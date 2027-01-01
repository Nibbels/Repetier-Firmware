"""Paired X44 contours with the retained crossing layer.

Arguments: #2992 ZIP, Arduino ZIP, Native ZIP, Arduino and Native directories,
--pins COMMIT SHA_A SHA_N [--pilot X44_DIR avr-objdump] [--dense].
The optional --profiles selects a diagnostic subset. No release claim.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import contour_check as cc
import reloc_sites as site
from reloc_ram import locations,observe
import grant_bound
from parallel.a import restart_check, quiet


def machine(img):
    table=site.sites(img)
    addr=locations(img)
    assert (addr[cc.tx.HEAD],addr[cc.tx.TAIL])==(0x672,0x673)
    assert img.symbols['__vector_17']==0x2be32 and img.symbols['_etext']==247704
    assert (table[0x2d454],table[0x2d4f4])==(0x36e7e,0x36f22)
    # ECMP carry has already been reduced at the extra booking.
    for i in range(4):
        pc=0x36ef4+4*i
        target=addr[0x7de+i]
        assert img.code[pc][:3]==(4,'sts',(f'0x{target:04X}',f'r{20+i}'))
        assert img.flash[pc:pc+4]==bytes((0x40+16*i,0x93,0xe6+i,0x07))
    delta=table[cc.tx.REGULATE]-cc.tx.REGULATE
    assert delta==0x9a2a and table[0x29f80]-0x29f80==delta
    for original,pcs in cc.tx.PCS.items():
        if original in (cc.tx.REGULATE,cc.tx.GRANT):
            continue
        address=addr.get(original,original)
        for pc in pcs:
            store=pc+delta-4
            size,op,args,_=img.code[store]
            assert (size,op)==(4,'sts') and int(args[0],0)==address
            assert img.flash[store+2:store+4]==address.to_bytes(2,'little')
    return table


def normalize(data):
    # Compare both raw files first. Only the two TX owner addresses are
    # translated here. The original trace validator adjusts all seven PCs.
    events=[]
    for row in data['txevents']:
        tag=row[2]
        assert tag not in (cc.tx.HEAD,cc.tx.TAIL)
        if tag in (0x672,0x673):
            row=[*row[:2],tag-8,*row[3:]]
        events.append(row)
    return dict(data,txevents=events)


def windows(left,right,name):
    assert right is None or not left.samefile(right)
    def read(suffix):
        raw=(left/(name+suffix)).read_bytes()
        if right:
            assert raw==(right/(name+suffix)).read_bytes()
        return raw
    data=normalize(json.loads(read('')))
    result={}
    if name in restart_check.NAMES:
        pins=tuple({name:sha256(read(s)).hexdigest()} for s in ('','.gaps','.trains'))
        result['trains']=pins[-1][name]
        with patch.object(cc.old.admission,'first_poll',cc.changed_byte), \
             patch.object(cc.old,'first_after_wait',lambda data,grid:cc.changed_byte(data,grid['rxIrq'])):
            result['busy']=restart_check.profile(left,right,name,pins)
    if name=='aligned':
        raw=read('.open')
        result['open']=sha256(raw).hexdigest()
        result['grant']=grant_bound.measure(data,json.loads(raw))
    if name in restart_check.NAMES or name=='aligned':
        result['idle']=quiet.inspect(data)
    return result


def run(args):
    site.VERIFY(args.previous,site.BASE)
    ref=site.route.s.candidate_image(args.previous)
    def image_sites(img,loader,gates):
        machine(img)
        with observe(img):
            return site.preflight(ref,img,gates)

    folders=[]
    manifests=cc.manifests
    def locate(*inputs):
        sources=manifests(*inputs)
        folders.append(sources)
        return sources

    original=cc.programs
    def programs(archives,pilot,pins):
        a,n=original(archives,pilot,pins)
        if pilot:
            # program() established identical decoded machines and the
            # same gates. The pilot recorded the structural reference.
            assert len(a)==2 and a[1]['kind']=='pilot' and not a[1]['map']['pilotOnly']
            a[1]['map']=dict(a[1]['map'],pilotOnly=True)
        return a,n

    audit=cc.audit
    def check(data,grid,pcmap,previous,dense):
        assert not previous
        return audit(normalize(data),grid,pcmap,False,dense)

    profiles=args.profiles or list(cc.PROFILES)
    assert len(profiles)==len(set(profiles)) and set(profiles)<=cc.PROFILES.keys()
    with patch.object(cc,'image_sites',image_sites),patch.object(cc,'programs',programs), \
         patch.object(cc,'audit',check),patch.object(cc,'manifests',locate):
        cc.compare(args.archives,args.folders,profiles,args.dense,args.pilot,args.pins)
    a,n=folders
    for name in profiles:
        result=windows(a[name][0],n[name][0],name)
        print(json.dumps({name:result},sort_keys=True),flush=True)
    print('MATCH windows',len(profiles),'releaseProof=False')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous',type=Path)
    parser.add_argument('archives',nargs=2,type=Path)
    parser.add_argument('folders',nargs=2,type=Path)
    parser.add_argument('--pins',nargs=3,required=True)
    parser.add_argument('--pilot',nargs=2,type=Path)
    parser.add_argument('--profiles',nargs='+')
    parser.add_argument('--dense',action='store_true')
    if not __debug__:
        raise SystemExit('Assertions required')
    cc.controls()
    grant_bound.controls()
    restart_check.controls()
    quiet.controls()
    run(parser.parse_args())
