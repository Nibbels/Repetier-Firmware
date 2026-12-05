#!/usr/bin/env python3
"""Bind a board's reviewed begin/advance call sites to exact DWARF, disassembly and ELF."""
import hashlib,json,re,sys
from pathlib import Path
evidence,inventory,output=map(Path,sys.argv[1:])
report=json.loads(inventory.read_text())
assert report['selection_completed']
board,details=next(iter(report['boards'].items()))
layout=details['layout']
assert layout['trace_offset']==136 and layout['trace_epoch_offset']==314 and layout['trace_members']['epoch_']==147 and layout['trace_members']['active_']==153
d=evidence/board
elf_hash=hashlib.sha256((d/'build/Repetier.ino.elf').read_bytes()).hexdigest()
assert elf_hash==details['elf_sha256']
dis=(d/'disassembly.txt').read_text()
symbols=(d/'symbols.txt').read_text()
m=re.search(r'^([0-9a-fA-F]+) ([0-9a-fA-F]+) [Bb] Calibration::scanPressure$',symbols,re.M)
assert m and int(m[2],16)==layout['pressure_size']
base=int(m[1],16)-0x800000
result={'mode':'cooperative','elf_sha256':elf_hash}
for kind in ('begin','advance'):
    rows=[row for row in details['entries'] if 'ProbeTrace::'+kind+'Fit(' in row['entry']]
    assert len(rows)==1
    row=rows[0]
    assert len(row['callsite_windows'])==1 and row['dwarf']
    window=row['callsite_windows'][0]
    load1,load2,call=window[-5:-2]
    assert call[1][1]=='call' and int(call[1][2][0],16)==row['address']
    for n,(pc,inst) in enumerate((load1,load2)):
        assert inst[1]=='lds' and inst[2][0]=='r'+str(24+n) and int(inst[2][1],16)==base+314+n
    head=re.search(r'^0*'+format(row['address'],'x')+r' <'+re.escape(row['entry'])+r'>:',dis,re.M)
    assert head
    body=dis[head.end():]
    body=body[:re.search(r'^\w+ <',body,re.M).start()]
    # The singleton's active and epoch are read through absolute SRAM addresses
    # at the DWARF offsets. Both guards compare requested r25:r24 to stored epoch.
    for reg,offset in [(18,136+153),(18,136+147),(19,136+148)]:
        assert re.search(r'\blds\s+r'+str(reg)+r',\s*0x0*'+format(base+offset,'x')+r'\b',body,re.I)
    assert re.search(r'\bcp\s+r18, r24',body) and re.search(r'\bcpc\s+r19, r25',body)
    note='One direct call at '+hex(call[0])+'. Caller loads the requested epoch from scanPressure+314 into r25:r24. The entry reads the singleton trace at +136 and compares its stored epoch against r25:r24.'
    if kind=='advance':
        setup=[(inst[1],inst[2]) for pc,inst in window[-8:-5]]
        assert setup==[('movw',['r22','r28']),('subi',['r22','0xFF']),('sbci',['r23','0xFF'])]
        assert re.search(r'std\s+Y\+42, r23',body) and re.search(r'std\s+Y\+41, r22',body)
        note+=' Caller loads Y+1 into r23:r22 and entry saves r23:r22 to Y+42/Y+41 for the result.'
    result[kind]=dict(entry=row['entry'],entry_sha256=row['entry_sha256'],owner='trace',owner_register=None,
                      epoch_register=24,output_register=22 if kind=='advance' else None,review=note)
output.write_text(json.dumps({'source_sha':report['source_sha'],'boards':{board:result}},indent=2)+'\n')
