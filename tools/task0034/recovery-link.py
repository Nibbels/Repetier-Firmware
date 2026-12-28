"""Task0034: guarded experiment for the Mega2560 EIND watchdog boot bug.

Arduino's historic STK500v2 loader can EICALL word address 0x10000
(byte 0x20000) after disabling WDT. Reserve that address in the linked
application; never patch bytes over ordinary code after linking.
See HAL.cpp and coordination/tasks/Task0034.md A15/A16.
"""
import json
import re
import subprocess

RECOVERY = 0x20000
BOOT_START = 0x3e000
ENTRY_SIZE = 30
# Serial-only parser after typed internal programs; GCC7 may specialize the
# sole call site. Match the entire function name, never its local data.
PARSER_FUNCTION = r"GCodeInput::parseAscii\(GCode&, char\*\)(?: \[clone \.constprop\.\d+\])?"

# GCC7 can privatize the scan dispatcher without changing its bounded
# switch pattern. Keep the full owner (including suffix) for all targets.
SCAN_DISPATCH = r"dispatchScanWork\(bool\)(?: \[clone \.lto_priv\.[0-9]+\])?"

EVENT_SERVICE = (r"EventLog::Service<\(unsigned char\)([23]), ThermalEmergency::ReportLine, "
                 r"ThermalEmergency::Cause, UsbSerial>::service\(ThermalEmergency::Ledger<"
                 r"\(unsigned char\)\1> const&\) \[clone \.constprop\.\d+\]")


def make_script(bin_dir, directory, fill_named_text=False, partitions=(0,), probe=False):
    # Retain the pinned toolchain's own memory, vector, PROGMEM, trampoline,
    # CRT, .data LMA, .noinit, EEPROM and debug section rules. Fail closed
    # when the expected script shape/partition layout changes.
    raw = subprocess.check_output([str(bin_dir / "avr-ld"), "-m", "avr6", "--verbose"],
                                  text=True)
    match = re.search(r"(?ms)^=+\s*\n(.*?)^=+\s*$", raw)
    if not match:
        raise ValueError("Cannot extract the AVR6 default linker script")
    script = match[1]
    if not re.search(r"OUTPUT_ARCH\s*\(\s*avr:6\s*\)", script):
        raise ValueError("Wrong linker emulation")
    # The current pinned LTO emits large indivisible .text input blocks.
    # Place ltrans0 first, then the recovery entry, then all remaining code.
    # A future compiler may make the low block too large; a backwards
    # location-counter assignment intentionally fails rather than silently
    # moving the entry. Padding is explicitly a first experiment, not an
    # optimized final layout.
    old = "*(.text)"
    if script.count(old) != 1:
        raise ValueError("Unexpected .text wildcard in default script")
    snippet = """/* RFx000 historical STK500v2 watchdog/EIND compatibility.
       Byte 0x20000 is WORD PC 0x10000, not an ordinary callable function.
       Keep this even if no call sites exist; see HAL.cpp Task0034. */
    __rf_near_parser_start = ABSOLUTE(.);
    *(.text.rf_near_parser)
    __rf_near_parser_end = ABSOLUTE(.);
    ASSERT(__rf_near_parser_end > __rf_near_parser_start, "RF near parser missing");
    ASSERT(__rf_near_parser_end <= 0x20000, "RF near parser beyond word range");
    *ltrans0.ltrans.o(.text)
    __rf_watchdog_padding_start = ABSOLUTE(.);
    . = 0x20000;
    __rf_watchdog_recovery_link_guard = ABSOLUTE(.);
    KEEP(*(.rf_watchdog_recovery))
    ASSERT(heaterWatchdogRecoveryEntry == 0x20000, "RF recovery entry moved");
    ASSERT((. - __rf_watchdog_recovery_link_guard) == 30, "RF recovery entry size changed");
    *(.text)"""
    if fill_named_text:
        # Move the existing ordinary named code sections, not near
        # PROGMEM, vectors, CRT init/fini or the recovery entry.
        # The ltrans0 block remains last before padding, so the existing
        # no-fallthrough audit still applies. Never change entry address.
        if script.count("*(.text.*)") != 1:
            raise ValueError("Unexpected named-text wildcard")
        snippet = snippet.replace("*ltrans0.ltrans.o(.text)", "*(.text.*)\n    *ltrans0.ltrans.o(.text)")
    if tuple(sorted(set(partitions))) != tuple(partitions) or any(not isinstance(p,int) or p<0 or p>63 for p in partitions):
        raise ValueError("Invalid LTO partition selection")
    snippet = snippet.replace("*ltrans0.ltrans.o(.text)", "\n    ".join(f"*ltrans{p}.ltrans.o(.text)" for p in partitions))
    if probe:
        # Diagnostic link only: no fixed recovery address or padding.
        # Never pass this ELF to verify_image or publish it as a candidate.
        snippet = snippet.replace(". = 0x20000;", "/* sizing probe: no reserved hole */")
        snippet = snippet.replace('ASSERT(heaterWatchdogRecoveryEntry == 0x20000, "RF recovery entry moved");',
                                  '/* sizing probe: recovery address intentionally unconstrained */')
    script = script.replace(old, snippet)
    path = directory / "avr6-recovery.x"
    path.write_text(script)
    print("BEGIN GENERATED AVR6 RECOVERY SCRIPT")
    print(script)
    print("END GENERATED AVR6 RECOVERY SCRIPT", flush=True)
    return path


def named_text_retry(map_text, compile_log):
    """Only retry a size-rejected linked image with a proven padding opportunity.

    The first map is evidence for a candidate, not an assurance that LTO
    will reproduce sizes. A second link must pass all ordinary checks.
    """
    if "text section exceeds available space in board" not in compile_log:
        return None
    size = re.search(r"Sketch uses (\d+) bytes .*Maximum is (\d+) bytes", compile_log)
    padding = re.search(r"^\s*(0x[0-9a-f]+)\s+__rf_watchdog_padding_start = ABSOLUTE", map_text, re.M)
    if not size or not padding:
        return None
    used, maximum = map(int,size.groups())
    if maximum != BOOT_START or used <= maximum:
        return None
    gap = RECOVERY-int(padding[1],16)
    # The pinned default script places this wildcard immediately before
    # the align/fini sequence. Count only live ordinary named text there.
    start=map_text.find("\n *(.text.*)", map_text.find("__rf_watchdog_recovery_link_guard"))
    if start<0:
        return None
    # Parse the section rows (some names wrap onto a separate line).
    block=map_text[start:]
    stop=re.search(r"^\s*0x[0-9a-f]+\s+\. = ALIGN",block,re.M)
    if not stop:
        return None
    rows=re.findall(r"^\s+\.text\.\S+\s+0x[0-9a-f]+\s+(0x[0-9a-f]+)\s+\S+",block[:stop.start()],re.M)
    named=sum(int(n,16) for n in rows)
    # Leave a conservative 256-byte layout margin on both sides;
    # if this cannot fit, keep the failing build and investigate.
    if named < used-maximum+256 or named+256 > gap:
        return None
    return {"used":used,"maximum":maximum,"padding":gap,"named_text":named,
            "projected_used":used-named}


class NoProbeLayout(ValueError):
    """A complete sizing map has no feasible whole-block layout."""


def select_probe_layout(map_text, used):
    """Choose whole input blocks from a successful no-hole sizing link.
    All ordinary final image audits still run; never assume LTO stability.
    """
    import itertools
    m = re.search(r"^\s*(0x[0-9a-f]+)\s+__rf_near_parser_end = ABSOLUTE", map_text, re.M)
    if not m:
        raise ValueError("No complete near parser end in probe map")
    start = int(m[1],16)
    if not 0 < start < RECOVERY or used > BOOT_START:
        raise ValueError("Invalid or oversized sizing probe")
    rows = re.findall(r"^\s+\.text\s+0x[0-9a-f]+\s+(0x[0-9a-f]+)\s+\S*\.ltrans(\d+)\.ltrans\.o\s*$", map_text, re.M)
    blocks = {}
    for size, index in rows:
        index = int(index)
        if index in blocks:
            raise ValueError("Ambiguous LTO block")
        blocks[index] = int(size,16)
    if not 1 <= len(blocks) <= 16 or 0 not in blocks:
        raise ValueError("Unexpected LTO partition inventory")
    # Named sections after the recovery entry, excluding parser and CRT.
    guard = map_text.index("__rf_watchdog_recovery_link_guard")
    begin = map_text.index("\n *(.text.*)", guard)
    block = map_text[begin:]
    stop = re.search(r"^\s*0x[0-9a-f]+\s+\. = ALIGN",block,re.M)
    if not stop:
        raise ValueError("Missing end of named text")
    named = sum(int(n,16) for n in re.findall(
        r"^\s+\.text\.\S+\s+0x[0-9a-f]+\s+(0x[0-9a-f]+)\s+\S+",block[:stop.start()],re.M))
    options=[]
    ids=sorted(blocks)
    for count in range(1,len(ids)+1):
        for chosen in itertools.combinations(ids,count):
            for fill in (False,True):
                if fill and not named:continue
                gap=RECOVERY-start-sum(blocks[i] for i in chosen)-(named if fill else 0)
                if gap>=256 and used+gap+256<=BOOT_START:
                    options.append((gap,fill,chosen))
    if not options:
        raise NoProbeLayout("No whole-partition layout with 256-byte margins")
    gap,fill,chosen=min(options)
    return {"partitions":list(chosen),"fill_named_text":fill,"padding":gap,
            "projected_used":used+gap,"probe_used":used,"parser_end":start,
            "blocks":blocks,"named_text":named}


def decode_hex(path):
    image = {}
    base = 0
    eof = False
    for line in path.read_text().splitlines():
        if not line.startswith(":") or eof:
            raise ValueError("Malformed Intel HEX")
        record = bytes.fromhex(line[1:])
        size, hi, lo, kind = record[:4]
        if len(record) != size + 5 or sum(record) & 255:
            raise ValueError("Bad Intel HEX checksum/length")
        addr = (hi << 8) | lo
        data = record[4:-1]
        if kind == 0:
            for i, byte in enumerate(data):
                pos = base + addr + i
                if pos in image:
                    raise ValueError("Overlapping HEX records")
                image[pos] = byte
        elif kind in (2, 4):
            if size != 2 or addr:
                raise ValueError("Malformed extended address")
            base = int.from_bytes(data, "big") << (4 if kind == 2 else 16)
        elif kind == 1:
            if size or addr:
                raise ValueError("Malformed EOF")
            eof = True
        elif kind not in (3, 5):
            raise ValueError("Unexpected Intel HEX record")
    if not eof or not image:
        raise ValueError("Incomplete Intel HEX")
    return image



def proven_parser_tables(instructions):
    """Recognize pinned GCC7 bounded inline switch word tables.

    Linear objdump decodes table data as instructions (0x95a8 can be
    a code pointer, not a WDR). Do not whitelist a function or WDR address.
    Validate the dispatch instruction sequence, derived table base/size,
    actual table words and all destinations before excluding the data.
    """
    def word(ins): return int.from_bytes(ins[1],"little")
    def imm(w): return (w&15)|((w>>4)&0xf0)
    def target(ins): return int(re.search(r"(?:^|;\s*)0x([0-9a-f]+)\b",ins[3])[1],16)
    by_addr={ins[0]:ins for ins in instructions}
    flash={ins[0]+j:b for ins in instructions for j,b in enumerate(ins[1])}
    helper_ins=[ins for ins in instructions if ins[4]=="__tablejump2__"]
    tables=[]
    dispatches=[]
    repaired_operands=set()
    for i,ins in enumerate(instructions):
        if ins[2]!="jmp" or "<__tablejump2__>" not in ins[3]: continue
        scan_dispatch = re.fullmatch(SCAN_DISPATCH, ins[4])
        reason_table = ins[0] < RECOVERY and re.fullmatch(EVENT_SERVICE, ins[4])
        if re.fullmatch(PARSER_FUNCTION, ins[4]):
            seq=instructions[i-11:i+1]
            if len(seq)!=12 or any(x[4]!=ins[4] for x in seq):continue
            w=[word(x) for x in seq]
            if (w[0]&0xf0f0)!=0x50e0 or (w[1]&0xf0f0)!=0x30e0 or w[2]!=0xf008 or (w[3]&0xf000)!=0xc000:continue
            if w[4:8]!=[0x2e0e,0x0c00,0x0bff,0x2788]:continue
            check,branch,default,inside=seq[1:5]
            count=imm(w[1])
        elif reason_table:
            # EventLog::reasonText in the low partition. Index = reason-1
            # modulo 256. Only indices below 32 reach the zero extension.
            # Keep the ordinary instruction audit unless a decoded WDR
            # actually needs classification. Never mask a whole function.
            if not any(x[1]==b"\xa8\x95" and x[0]<ins[0]+4+64 for x in instructions[i+1:i+33]):
                continue
            seq=instructions[i-10:i+1]
            if len(seq)!=11 or any(x[4]!=ins[4] for x in seq):continue
            w=[word(x) for x in seq]
            if w[:7]!=[0xefef,0x0fe1,0x32e0,0xf008,0xc061,0xe0f0,0x2788]:continue
            if i<11 or word(instructions[i-11])!=0x731f or instructions[i-11][0]+2!=seq[0][0]:continue
            check,branch,default,inside=seq[2:6]
            count=imm(w[2])
        elif scan_dispatch:
            # HeatBedScan::step() / ZOffsetScan::tick() inlined into the dispatcher:
            # load an 8-bit phase, subtract one, check the bounded table
            # (observed 10, 21 or 40 entries), zero extend,
            # then use the same far-flash word-table helper. Unlike the
            # parser the default path may precede the table.
            seq=instructions[i-10:i+1]
            if len(seq)!=11 or any(x[4]!=ins[4] for x in seq):continue
            w=[word(x) for x in seq]
            if len(seq[0][1])!=4 or int.from_bytes(seq[0][1][:2],"little")!=0x91e0:continue
            if w[1]!=0x50e1 or w[2] not in (0x30ea,0x31e5,0x32e8) or w[3]!=0xf008 or (w[4]&0xf000)!=0xc000:continue
            if w[5:7]!=[0xe0f0,0x2788]:continue
            check,branch,default,inside=seq[2:6]
            count=imm(w[2])
        else:
            continue
        if [x&0xf0f0 for x in w[-4:-1]]!=[0x50e0,0x40f0,0x4080]:continue
        assert [x[1].hex() for x in helper_ins]==['ee0f','ff1f','881f','8bbf','0790','f691','e02d','1994'],helper_ins
        assert target(ins)==helper_ins[0][0]
        assert all(a[0]+len(a[1])==b[0] for a,b in zip(helper_ins,helper_ins[1:]))
        assert all(a[0]+len(a[1])==b[0] for a,b in zip(seq,seq[1:]))
        assert target(branch)==inside[0]
        assert 0<count<128
        start=ins[0]+len(ins[1]);end=start+2*count
        neg_base=imm(w[-4])|(imm(w[-3])<<8)|(imm(w[-2])<<16)
        assert ((-neg_base)&0xffffff)*2==start
        dest=target(default)
        assert dest in by_addr and by_addr[dest][4]==ins[4]
        assert not seq[0][0]<=dest<end
        if re.fullmatch(PARSER_FUNCTION,ins[4]):assert dest>=end
        words=[2*(flash[a]|flash[a+1]<<8) for a in range(start,end,2)]
        if reason_table:
            # Verify the encoded far JMP as well as objdump's label.
            assert len(ins[1])==4 and (w[-1]&0xffff) in (0x940c,0x940d)
            assert 2*((w[-1]>>16)|((w[-1]&1)<<16))==helper_ins[0][0]
            # Wire reasons 1..11 and 32 select causes 1..12. All holes
            # select the default. Check each low word address, LDI r22
            # and the RJMP back to the shared formatter, including the
            # final pointer that can decode as WDR in a linear listing.
            assert dest==end+0x74 and dest<RECOVERY
            cases=[end]+list(range(end+0x48,dest,4))
            assert words==cases[:11]+[dest]*20+cases[11:]
            for ordinal,pc in enumerate(cases,1):
                assert word(by_addr[pc])==0xe060+ordinal
                if pc!=end:
                    assert word(by_addr[pc+2])==(0xc000|(((end-pc-2)//2)&0xfff))
        # Above the 128-KiB byte boundary GCC7 uses linker-generated
        # low word-address trampolines. Only accept a single actual JMP
        # in the named trampoline region, resolving to this same function.
        if scan_dispatch:
            for j,a in enumerate(words):
                entry=by_addr.get(a)
                if entry and entry[4]=="__trampolines_start":
                    assert entry[2]=="jmp" and len(entry[1])==4
                    first=int.from_bytes(entry[1][:2],"little")
                    assert first&0xfe0e==0x940c
                    resolved=2*(((first&0x01f0)<<13)|((first&1)<<16)|int.from_bytes(entry[1][2:],"little"))
                    assert target(entry)==resolved
                    words[j]=resolved
        # Objdump's linear decode can consume the first real opcode as
        # the second word of a four-byte pseudo-instruction at table end.
        # Recognize the observed GCC7 scan switch boundary explicitly:
        # the final table word looks like LDS, STS, JMP or CALL. Reconstruct
        # only the reviewed STS r1, LDS r24 or scan argument LDI from
        # the existing contiguous bytes, never a whitelisted code address.
        crossing=[x for x in instructions if x[0]<end<x[0]+len(x[1])]
        if crossing:
            assert scan_dispatch and len(crossing)==1,crossing
            tail=crossing[0]
            operand=by_addr.get(end+2)
            assert tail[0]==end-2 and len(tail[1])==4 and tail[4]==ins[4],tail
            # The last proven table word is itself a destination word
            # address. X44 #97 moves it to 0x93d0 (STS encoding); the
            # real instruction still starts at the same checked boundary.
            # A changed layout may encode the final *table word* as
            # an absolute JMP instead (RF2000 #124: 0x94dc).
            # Only repair the already proven scan-table boundary.
            assert tail[2] in ("lds","sts","jmp","call"),tail
            mask,opcode={"lds":(0xfe0f,0x9000),"sts":(0xfe0f,0x9200),
                         "jmp":(0xfe0e,0x940c),"call":(0xfe0e,0x940e)}[tail[2]]
            assert int.from_bytes(tail[1][:2],"little")&mask==opcode,tail
            assert operand and len(operand[1])==2 and operand[4]==ins[4],(tail,operand)
            assert by_addr.get(end+4) and by_addr[end+4][4]==ins[4]
            address=int.from_bytes(operand[1],"little")
            data=(end-2,tail[1][:2],".word","",ins[4])
            short_scan = tail[2]=="sts" and tail[1][2:]==bytes.fromhex("61e0")
            if short_scan:
                # The last ZOffsetScan pointer can decode as STS and consume
                # LDI r22,1 at the first case. Check both argument pairs, the
                # actual CALL destination and the boolean test. The next word
                # is a separate instruction and must remain in the audit.
                assert count==10 and words[0]==end
                for delta,encoded in ((2,0xe070),(4,0xe081),(6,0xe090),(12,0x2388)):
                    x=by_addr.get(end+delta)
                    assert x and x[4]==ins[4] and len(x[1])==2 and word(x)==encoded
                call=by_addr.get(end+8)
                assert call and call[4]==ins[4] and call[2]=="call" and len(call[1])==4
                first=int.from_bytes(call[1][:2],"little")
                assert first&0xfe0e==0x940e
                resolved=2*(((first&0x01f0)<<13)|((first&1)<<16)|int.from_bytes(call[1][2:],"little"))
                assert target(call)==resolved
                callee=by_addr.get(resolved)
                assert callee and callee[4]=="Commands::waitForMotion(Commands::MotionWait, Commands::PauseWait)"
                assert not any(x[4]==callee[4] and x[0]<resolved for x in instructions)
                real=(end,tail[1][2:],"ldi","r22, 0x01",ins[4])
            elif tail[2]=="call" or (tail[2]=="jmp" and tail[1][2:]==bytes.fromhex("8091")):
                # RF1000 #2106, RF2000v2 #2200 (Mesh) and #887 (Q18): the
                # last word may decode as CALL (0x94bf) or JMP (0x940c/0x945d),
                # consuming the first word of the real LDS r24. The status path
                # jumps directly to this boundary, independently of the
                # switch destinations. Require the encoded entry, SRAM
                # operand and following zero test, not just a comment.
                assert tail[1][2:]==bytes.fromhex("8091") and 0x200<=address<0x2200,tail
                assert by_addr[end+4][1]==bytes.fromhex("8823"),by_addr[end+4]
                entry_branches=[]
                for x in instructions:
                    if x[4]!=ins[4] or x[0]>=seq[0][0] or x[2]!="rjmp" or len(x[1])!=2:continue
                    # Earlier proven table words may decode as RJMP too.
                    # They cannot witness an independent executable entry.
                    if any(lo<=x[0]<hi for lo,hi in tables):continue
                    encoded=word(x)
                    assert encoded&0xf000==0xc000,x
                    disp=encoded&0xfff
                    if disp&0x800:disp-=0x1000
                    if x[0]+2+2*disp==end:
                        assert target(x)==end,x
                        entry_branches.append(x)
                assert entry_branches,("no proven entry to reconstructed LDS",tail)
                real=(end,tail[1][2:]+operand[1],"lds",f"r24, 0x{address:04x}",ins[4])
            else:
                assert end in words and tail[1][2:]==bytes.fromhex("1092"),tail
                real=(end,tail[1][2:]+operand[1],"sts",f"0x{address:04x}, r1",ins[4])
            pos=instructions.index(tail)
            assert instructions[pos+1]==operand
            if short_scan:
                assert data[1]+real[1]==tail[1]
                instructions[pos:pos+1]=[data,real]
            else:
                assert data[1]+real[1]==tail[1]+operand[1]
                instructions[pos:pos+2]=[data,real]
                del by_addr[end+2]
                repaired_operands.add(end+2)
            by_addr[end-2]=data
            by_addr[end]=real
        assert all(not seq[0][0]<=a<end for a in words),words
        assert all(not (x[0]<start<x[0]+len(x[1]) or x[0]<end<x[0]+len(x[1])) for x in instructions)
        tables.append((start,end))
        dispatches.append((seq[0][0],start,branch[0],inside[0],words))
    # No direct transfer into a guarded dispatch interior (which could
    # bypass its bounds check), or into any proven data range. The only
    # interior entry is the checked branch itself. Ignore decoded data.
    for a,b,guard,inside,words in dispatches:
        # A later table repair can remove a spurious instruction start or
        # expose a real one. Resolve all case destinations against the final
        # instruction map, not the partially repaired map of the first pass.
        owner=by_addr[a][4]
        for w in words:
            assert w in by_addr and by_addr[w][4]==owner, ("invalid final switch destination",hex(w),owner)
        assert all(not any(lo<=w<hi for lo,hi in tables) for w in words)
        assert all(not any(lo<w<hi for lo,hi,_,_,_ in dispatches) for w in words)
        for addr,raw,op,operands,fn in instructions:
            if any(lo<=addr<hi for lo,hi in tables):continue
            if op in ("jmp","call","rjmp","rcall") or op.startswith("br"):
                m=re.search(r"(?:^|;\s*)0x([0-9a-f]+)\b",operands)
                if m:
                    dest=int(m[1],16)
                    assert not any(lo<=dest<hi for lo,hi in tables), (addr,op,operands,fn)
                    assert dest not in repaired_operands,(addr,op,operands,fn)
                    assert not a<dest<b or (addr==guard and dest==inside), (addr,op,operands,fn)
    return tables


def verify_watchdog_instructions(dump, cookie_address, padding):
    """Static linked audit, not a model of reset, silicon or WCET.

    Match actual disassembled instruction lines; ignore mixed-in C++ source.
    Reject a new WDR site, timed-register sequence or recovery branch until
    explicitly reviewed. This guard is intentionally pinned to AVR GCC7.
    """
    instructions = []
    function = ""
    for line in dump.splitlines():
        symbol = re.match(r"^[0-9a-f]+ <(.+)>:$", line)
        if symbol:
            function = symbol[1]
        match = re.match(r"^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+[0-9a-f]{2})\s+(\S+)(?:\s+(.*))?$", line)
        if match:
            addr, raw, op, operands = match.groups()
            instructions.append((int(addr,16), bytes.fromhex(raw), op, operands or "", function))
    assert instructions
    tables=proven_parser_tables(instructions)
    instructions=[ins for ins in instructions if not any(a<=ins[0]<b for a,b in tables)]
    # The retained cookie has to lie beyond BSS, in the actual .noinit.
    noinit = re.search(r"^\s*\d+\s+\.noinit\s+([0-9a-f]+)\s+([0-9a-f]+)\s+",dump,re.M)
    assert noinit, "No linked .noinit"
    size,start = (int(x,16) for x in noinit.groups())
    assert start <= 0x800000+cookie_address <= start+size-4
    feeds = [(i, ins) for i, ins in enumerate(instructions) if ins[1] == b"\xa8\x95"]
    assert len(feeds)==3, feeds
    def following(index,n):
        return [ins[1].hex() for ins in instructions[index:index+n]]
    early = next(i for i,ins in feeds if ins[4]=="heaterWatchdogEarlyInit")
    assert following(early,4)==["a895","88e1","80936000","10926000"]
    # Removing the debug watchdog command lets LTO inline the only
    # startup enable into main or Printer::setup(). Still require exactly one enable site,
    # its actual timed register sequence and all three total WDR sites.
    enables = [i for i,ins in feeds if ins[4] in ("main", "Printer::setup()") or re.fullmatch(r"HAL::startWatchdog\(\)(?: \[clone \.part\.\d+\])?",ins[4])]
    assert len(enables)==1, feeds
    enable = enables[0]
    assert following(enable,4)==["a895","80936000","0fbe","90936000"]
    # Actual register values immediately before the enable sequence.
    # r25=0x0e (WDE | WDP2 | WDP1), r24=0x18 (WDCE | WDE).
    assert following(enable-4,4)==["88e1","9ee0","0fb6","f894"], instructions[enable-4:enable]
    thermal = next(ins for _,ins in feeds if ins[4].startswith("tryThermalWatchdogFeed("))
    # No fall-through from the low code partition into linker padding.
    padding_start = RECOVERY-padding
    last = next(ins for ins in reversed(instructions) if ins[0]<padding_start)
    assert last[0]+len(last[1])==padding_start and last[2] in ("ret","reti","jmp","rjmp"), last
    # No ordinary direct transfer to the special entry or its interior.
    # This is not proof against corrupted PC or arbitrary indirect transfers.
    for addr,raw,op,operands,fn in instructions:
        if op in ("jmp","call","rjmp","rcall") or op.startswith("br"):
            target = re.search(r"(?:^|;\s*)0x([0-9a-f]+)\b",operands)
            if target:
                dest=int(target[1],16)
                assert not padding_start <= dest < RECOVERY+ENTRY_SIZE, (addr,op,operands,fn)
                assert not any(a<=dest<b for a,b in tables), (addr,op,operands,fn)
    result={"wdr_sites":[{"address":hex(ins[0]),"function":ins[4]} for _,ins in feeds],
            "noinit_range":[hex(start),hex(start+size)],"direct_recovery_transfers":0,"proven_parser_table_ranges":[[hex(a),hex(b)] for a,b in tables]}
    print("Recovery watchdog instruction audit",json.dumps(result),flush=True)
    return result

def verify_image(directory):
    symbols = (directory / "symbols.txt").read_text()
    def symbol(name):
        m = re.search(r"^([0-9a-f]+)\s+(?:[0-9a-f]+\s+)?\w\s+"+re.escape(name)+r"$",
                      symbols, re.M)
        if not m:
            raise ValueError("Missing linked symbol: "+name)
        return int(m[1], 16)
    assert symbol("__vectors") == 0
    assert symbol("heaterWatchdogRecoveryEntry") == RECOVERY
    assert symbol("__rf_watchdog_recovery_link_guard") == RECOVERY
    parsers = re.findall(r"^([0-9a-f]+) ([0-9a-f]+) [tT] ("+PARSER_FUNCTION+r")$", symbols, re.M)
    assert len(parsers) == 1, ("Missing or ambiguous exact linked parser function", parsers)
    parser_start, parser_size = (int(x,16) for x in parsers[0][:2])
    assert symbol("__rf_near_parser_start") <= parser_start < parser_start+parser_size <= symbol("__rf_near_parser_end") <= RECOVERY
    padding = RECOVERY-symbol("__rf_watchdog_padding_start")
    assert 0 <= padding < RECOVERY
    cookie = symbol("heaterResetCookie")-0x800000
    assert 0x200 <= cookie <= 0x21fc
    # Independently encode the intended machine instructions, not an
    # objdump source-text search. CLI, four LDI/STS pairs, absolute JMP 0.
    expected = bytearray(b"\xf8\x94")
    for i, value in enumerate((0x52, 0x6c, 0x9a, 0xd3)):
        ldi = 0xe080 | ((value & 0xf0)<<4) | (value & 0x0f)
        expected.extend(ldi.to_bytes(2,"little"))
        expected.extend(b"\x80\x93")
        expected.extend((cookie+i).to_bytes(2,"little"))
    expected.extend(b"\x0c\x94\x00\x00")
    assert len(expected) == ENTRY_SIZE
    build = directory / "build"
    images = list(build.glob("*.ino.hex"))
    assert len(images) == 1, images
    image = decode_hex(images[0])
    assert min(image) == 0 and max(image) < BOOT_START, "Application overlaps bootloader"
    actual = bytes(image[RECOVERY+i] for i in range(ENTRY_SIZE))
    assert actual == expected, (actual.hex(), expected.hex())
    props = dict(line.split("=",1) for line in
                 (directory/"properties-with-linker.txt").read_text().splitlines() if "=" in line)
    bin_dir = props["compiler.path"]
    elf = next(build.glob("*.elf"))
    text_bin = directory / "recovery-text.bin"
    from pathlib import Path
    subprocess.run([str(Path(bin_dir)/"avr-objcopy"), "-O", "binary", "-j", ".text",
                    str(elf),str(text_bin)],check=True)
    assert text_bin.read_bytes()[RECOVERY:RECOVERY+ENTRY_SIZE] == expected
    report = {"entry_byte_address":hex(RECOVERY), "entry_bytes":actual.hex(),
              "padding_bytes":padding, "cookie_sram_address":hex(cookie),
              "last_application_byte":hex(max(image))}
    report["watchdog_audit"] = verify_watchdog_instructions((directory/"disassembly.txt").read_text(),cookie,padding)
    # Replay the real bootloader from the pinned Arduino core, not a
    # synthetic EICALL at a guessed address. The restricted interpreter
    # stops at application entry (or the non-WDRF branch), and does not
    # model peripherals, oscillator timing or RWW protection.
    boot_path = Path(props["runtime.platform.path"])/"bootloaders/stk500v2/stk500boot_v2_mega2560.hex"
    boot_image = decode_hex(boot_path)
    import hashlib
    report["bootloader_hex_sha256"] = hashlib.sha256(boot_path.read_bytes()).hexdigest()
    payload = {"boot":boot_image, "app":{RECOVERY+i:b for i,b in enumerate(actual)}, "cookie":cookie}
    result = subprocess.check_output(["node",str(Path(__file__).with_name("boot-recovery-replay.cjs"))],
                                     input=json.dumps(payload),text=True)
    replay = json.loads(result)
    assert replay["cases"] == 36
    report["boot_replay"] = {"cases":replay["cases"], "wdt_entry":next(r for r in replay["results"] if r["cause"]==8)}
    print("Recovery boot opcode replay",result,flush=True)
    print("Recovery ELF/HEX verified",json.dumps(report),flush=True)
    return report
