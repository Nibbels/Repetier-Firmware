"""Reproduce the AVR parser on the hash-pinned board ELF; the token map remains private."""
from hashlib import sha256
from pathlib import Path
import argparse,json,runpy,struct
from zipfile import ZipFile
from job_input import ELF_SHA,SOURCE_SHA,host,records,read_job

def token_sets(raw):
    previous={};coast=False;geometry=set();material=set()
    for _,code,fields in records(raw):
        if code in (b'G1',b'G92') and b'E' in fields:material.add(fields[b'E'])
        if code!=b'G1':continue
        if set(fields)=={b'E',b'F'}:
            geometry.update(fields.values())
            coast=fields[b'E'].startswith(b'-')
        elif coast:
            for axis in (b'X',b'Y',b'Z'):
                if axis in fields:
                    geometry.add(fields[axis])
                    if axis in previous:geometry.add(previous[axis])
        previous.update(fields)
    return geometry,material

def linked(source,archive):
    with ZipFile(archive) as z:
        assert sha256(z.read('RF2000/build/Repetier.ino.elf')).hexdigest()==ELF_SHA
        assert json.loads(z.read('summary.json'))['sha']==SOURCE_SHA
    sim=runpy.run_path(str(source/'research/task0032-step-output/linked_timer1.py'))['load_interpreter']()
    image=sim.Image(archive,'RF2000')
    def parse(token):
        ptr=0x2100
        assert len(token)<32 and image.addr('__bss_end')<=ptr
        cpu=sim.CPU(image)
        cpu.mem[ptr:ptr+len(token)+2]=token+b' \0'
        cpu.setpair(24,ptr);cpu.setpair(22,ptr+32)
        bits=cpu.run(image.symbols['strtod'])
        assert cpu.get(ptr+32,2)==ptr+len(token) and cpu.r[1]==0 and cpu.sp==0x21ff
        return struct.unpack('<f',bits.to_bytes(4,'little'))[0]
    return parse

def decode_fields(source,archive,raw):
    geometry,material=token_sets(raw)
    parse=linked(source,archive)
    values={k:parse(k) for k in sorted(geometry|material)}
    return values,dict(coastLiterals=len(geometry),allSourceELiterals=len(material),
                       differentBinary32CoastLiterals=sum(values[k]!=host(k) for k in geometry))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','archive','job','private_cache'):p.add_argument(name,type=Path)
    a=p.parse_args();values,stats=decode_fields(a.source,a.archive,read_job(a.job))
    # Optional local cache for this lengthy decoder operation; excludes no token.
    a.private_cache.write_text(json.dumps({'values':{k.decode():v for k,v in values.items()},'stats':stats},separators=(',',':')))
    print(json.dumps(stats))
