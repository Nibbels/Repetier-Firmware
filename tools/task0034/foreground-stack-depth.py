#!/usr/bin/env python3
"""A73 instruction-level foreground frame and callsite inventory.

Not a whole-program stack proof: conditional branches are overapproximated
and guarded foreground call recursion still needs a feasible-chain model.
Inputs are a CI artifact, its SHA256 and board; use --canonical for the
new root-level combined-image layout. No AVR toolchain needed.
"""
import argparse
import bisect
import collections
import hashlib
import json
import re
import zipfile
from weak_serial_guard import prove_weak_main

BOARDS=("RF1000","RF2000","RF2000v2","RF2000-X44")

from system_register_sites import register_site


def target(arg):
    m=re.search(r";\s*0x([0-9a-f]+)\s*<",arg) or re.match(r"0x([0-9a-f]+)",arg)
    if not m: raise ValueError(arg)
    return int(m[1],16)

def signed16(n):
    return n-65536 if n>=32768 else n

def recover_table_boundary(ins, raw, base, end, board):
    """Split the final table word from a misaligned linear objdump record.

    Decode the actual instruction word, not the mnemonic assigned to its
    preceding table entry. Support MOVW, LDI and the full-width direct
    SRAM access class. Unknown opcodes or further desynchronization
    fail closed. Keep direct MMIO accesses outside this recovery contract.
    """
    assert end-2 >= base and ins.get(end-2, (0,))[0] == 4
    assert end+2 in ins, (board, hex(end), "missing table boundary")
    word = raw[end] | raw[end+1] << 8
    if word & 0xf000 == 0xe000:
        reg = 16+((word>>4)&15)
        imm = ((word>>4)&0xf0)|(word&15)
        ins[end] = (2, "ldi", f"r{reg}, 0x{imm:02X}")
    elif word & 0xff00 == 0x0100:
        # MOVW copies one register pair. Both encoded fields name even
        # register numbers divided by two. The next word remains an instruction.
        dst = 2 * ((word >> 4) & 15)
        src = 2 * (word & 15)
        ins[end] = (2, "movw", f"r{dst}, r{src}")
    elif word & 0xfe0f in (0x9000, 0x9200):
        # ATmega2560 LDS/STS k16: same width and register field.
        assert ins[end+2][0] == 2 and end+4 in ins, (board, hex(end), "direct-memory boundary")
        address = raw[end+2] | raw[end+3] << 8
        assert 0x200 <= address <= 0x21ff, (board, hex(end), hex(address))
        reg = f"r{(word>>4)&31}"
        ins[end] = ((4, "sts", f"0x{address:04X}, {reg}") if word & 0x0200 else
                    (4, "lds", f"{reg}, 0x{address:04X}"))
        del ins[end+2]  # operand word is not an executable instruction
    else:
        raise AssertionError((board, hex(end), hex(word), "unsupported table boundary opcode"))
    assert end+ins[end][0] in ins
    return ins[end]


def table_boundary_self_test():
    # RF2000 #1671: final pointer 0x945e looks like CALL; its second
    # word is actually LDS r18,0x0290. The operand looks like MULS.
    def fixture(word, address, width=2):
        data = bytes.fromhex("5e94") + word.to_bytes(2, "little") + address.to_bytes(2, "little")
        return ({0x100:(4,"call","0x152240"), 0x104:(width,"muls","r25, r16"),
                 0x106:(2,"ret","")}, dict(enumerate(data, 0x100)))
    for word, address, expected in (
            (0x9120, 0x0290, (4,"lds","r18, 0x0290")),
            (0x9210, 0x186d, (4,"sts","0x186D, r1")),
            (0x01f7, 0xa162, (2,"movw","r30, r14")),
            (0x010f, 0x0000, (2,"movw","r0, r30")),
            (0x01f0, 0x0000, (2,"movw","r30, r0")),
            (0xe42a, 0x0000, (2,"ldi","r18, 0x4A"))):
        ins, raw = fixture(word, address)
        assert recover_table_boundary(ins,raw,0x100,0x102,"fixture") == expected
        assert (0x104 in ins) == (expected[0] == 2)
    for word, address, width in ((0x9120,0x00c1,2), (0x9210,0x005f,2),
                                  (0x9120,0x2200,2), (0x9120,0x0290,4),
                                  (0x940e,0x0290,2), (0x00ff,0,2), (0x0200,0,2)):
        ins, raw = fixture(word, address, width)
        try:
            recover_table_boundary(ins,raw,0x100,0x102,"fixture")
        except AssertionError:
            pass
        else:
            raise AssertionError("invalid table boundary accepted")


def decode_linked(s,board,flash=None):
    table_boundary_self_test()
    labels={int(m[1],16):m[2] for m in re.finditer(r"^([0-9a-f]+) <(.*)>:$",s,re.M)}
    ins,raw={},{}
    for line in s.splitlines():
        m=re.match(r"^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$",line)
        if m:
            a=int(m[1],16);bs=bytes.fromhex(m[2])
            ins[a]=(len(bs),m[3],m[4])
            raw.update({a+i:v for i,v in enumerate(bs)})
    # Establish the inline table extent before recovering instruction
    # alignment. These remain candidates until prove_tables checks the
    # guard, base, owners and every direct/indirect destination.
    tables={}
    regions=[]
    for j,(w,op,arg) in sorted(ins.items()):
        if any(lo<=j<hi for lo,hi in regions) or j not in ins:continue
        if op not in ("jmp","rjmp") or "<__tablejump2__>" not in arg:continue
        prev=[ins.get(j-k,(0,"","")) for k in (6,4,2)]
        m=[re.match(r"r(?:30|31|24), 0x([0-9A-Fa-f]+)",i[2]) for i in prev]
        assert [i[1] for i in prev]==["subi","sbci","sbci"] and all(m),(board,hex(j),prev)
        base=((-sum(int(x[1],16)<<(i*8) for i,x in enumerate(m)))&0xffffff)*2
        assert base==j+w,(board,hex(j),hex(base))
        c=[(a,re.match(r"r\d+, 0x([0-9A-Fa-f]+)",ins[a][2]))
           for a in range(j-28,j-6,2) if a in ins and ins[a][1]=="cpi"]
        assert c and c[-1][1],(board,hex(j),"count")
        count=int(c[-1][1][1],16)
        assert 0<count<128
        end=base+2*count
        if end not in ins:
            recovered=recover_table_boundary(ins,raw,base,end,board)
            if flash is not None:
                assert flash[end-2:end+recovered[0]] == bytes(raw[i] for i in range(end-2,end+recovered[0]))
        if flash is not None:
            assert flash[base:end] == bytes(raw[i] for i in range(base,end))
        tables[j]=[2*(raw[base+i*2]+256*raw[base+i*2+1]) for i in range(count)]
        regions.append((base,end))
    # Do not expose pointer-shaped data as instructions to consumers that
    # enumerate direct stores or transfers. Targets must be code boundaries
    # outside every table and every recovered operand word.
    for lo,hi in regions:
        for p in range(lo,hi,2):
            ins.pop(p,None)
    for j,ts in tables.items():
        assert all(t in ins for t in ts),(board,hex(j),"target")
    return ins,tables,labels


def terminal_reset_site(ins, pc, owner):
    # The existing pre-watchdog resetFunc call belongs to the physical
    # emergency-stop body even if a panel confirmation tail-jumps into it.
    # Require the witnessed exact two zero loads and terminal self-loop;
    # do not excuse another indirect transfer merely by its frame root.
    if owner != "Commands::emergencyStop()":
        return False
    seq = [ins.get(pc + offset, (0, "", "")) for offset in (-4, -2, 0, 2)]
    if [(w, op) for w, op, _ in seq] != [(2,"ldi"),(2,"ldi"),(2,"eicall"),(2,"rjmp")]:
        return False
    args = [arg.split(";")[0].strip() for _, _, arg in seq]
    if args[:3] != ["r31, 0x00", "r30, 0x00", ""]:
        return False
    try:
        return target(seq[-1][2]) == pc + 2
    except ValueError:
        return False


def mesh_boot_progress_site(ins, pc, owner):
    # LTO can inline the EEPROM-word loop into the slot reload method.
    if not re.fullmatch(
        r"\(anonymous namespace\)::WorkingBedMesh::"
        r"(?:loadSector\(unsigned int, void \(\*\)\(\)\)|reload\(void \(\*\)\(\)\))"
        r"(?: \[clone \.(?:lto_priv|constprop)\.\d+\])?", owner
    ):
        return False
    guard = [ins.get(pc + offset, (0, "", "")) for offset in (-8, -6, -4, -2)]
    if [(width, op) for width, op, _ in guard] != [(2, "cp"), (2, "cpc"), (2, "breq"), (2, "movw")]:
        return False
    args = [arg.split(";")[0].strip() for _, _, arg in guard]
    pair = re.fullmatch(r"r30, r(\d+)", args[3])
    if not pair:
        return False
    low = int(pair[1])
    return args[:2] == [f"r{low}, r1", f"r{low+1}, r1"] and target(guard[2][2]) == pc + 2



def short_sp_cleanup(ins, pc, reg):
    """AVR-GCC outgoing argument cleanup: SP snapshot, ADIW, atomic writeback."""
    if reg not in (24, 26, 30):
        return None
    low, high = f"r{reg}", f"r{reg + 1}"
    expected = (("in", low+", 0x3d"), ("in", high+", 0x3e"), ("adiw", None),
                ("in", "r0, 0x3f"), ("cli", ""), ("out", "0x3e, "+high),
                ("out", "0x3f, r0"), ("out", "0x3d, "+low))
    amount = None
    for pos, (op, args) in enumerate(expected):
        size, actual_op, actual_args = ins.get(pc-14+2*pos, (0, "", ""))
        actual_args = actual_args.split(";")[0].strip()
        if size != 2 or actual_op != op:
            return None
        if op == "adiw":
            match = re.fullmatch(low+r", (0x[0-9a-fA-F]+|[0-9]+)", actual_args)
            if not match:
                return None
            amount = int(match[1], 0)
            if not 1 <= amount <= 63:
                return None
        elif actual_args != args:
            return None
    return amount


def inventory(z,board,canonical=False,trace=None,split_lcd_row_tail=False):
    p=board+"/" if canonical else "host/experimental-avr/emergency/"+board+"/"
    s=z.read(p+"disassembly.txt").decode()
    ins,tables,labels=decode_linked(s,board)
    syms={int(m[1],16):m[3] for m in re.finditer(
        r"^([0-9a-f]+) ([0-9a-f]+) [tTwW] (.+)$",z.read(p+"symbols.txt").decode(),re.M)}
    def name(a):return labels.get(a,syms.get(a,hex(a)))
    label_addrs=sorted(labels)
    def physical_name(pc):
        i=bisect.bisect_right(label_addrs,pc)-1
        assert i>=0,(board,hex(pc),"missing physical label")
        return labels[label_addrs[i]]
    # The bed-mesh loader's optional callback is the boot-eye lambda or null.
    boot=next(a for a,n in labels.items() if n.startswith("setupForPrinting()::{lambda()#1}::_FUN"))
    main=next(a for a,n in labels.items() if n=="main")
    # Re-evaluate the weak Arduino serialEventRun guard in each image.
    # An unexpected reachable CALL 0 is still an error, not a reset exception.
    weak_guard_errors=[]
    try:
        weak_zero=prove_weak_main(ins,tables,main,target)
    except (ValueError, KeyError) as exc:
        weak_zero=set()
        weak_guard_errors.append(str(exc))
    system_sites = set()
    pending=[main,boot];seen=set();local={};errors=set()
    edges=collections.defaultdict(dict)
    tail_transfers=set()
    jump_entries, cleanup_interiors = set(), set()
    while pending:
        root=pending.pop()
        if root in seen:continue
        seen.add(root)
        jump_entries.add(root)
        # depth includes three-byte return PC. Y is an affine offset from
        # entry SP, or unknown. ABI calls preserve Y; a compiler-generated
        # paired immediate adjustment is interpreted as a signed 16-bit delta.
        entry=(root,3,None,None)
        todo=[entry];visited=set();peak=3
        local_edges = collections.defaultdict(set) if trace is not None else None
        local_calls = {} if trace is not None else None
        def add(next_state):
            if next_state[0] != n:
                jump_entries.add(next_state[0])
            if local_edges is not None:
                local_edges[state].add(next_state)
            todo.append(next_state)
        while todo:
            state=todo.pop()
            pc,d,y,pair=state
            if state in visited:continue
            visited.add(state);peak=max(peak,d)
            if local_edges is not None:
                local_edges[state]  # terminal states also belong to the graph
            if len(visited)>200000 or not 0<=d<=2048:
                errors.add((name(root),hex(pc),"depth/state limit",d));break
            if pc not in ins:errors.add((name(root),hex(pc),"missing"));continue
            w,op,arg=ins[pc];n=pc+w;a=arg.split(";")[0].strip();toks=a.split(", ")
            site = register_site(pc, op, arg)
            if site:
                system_sites.add(site)
            if op.startswith("."):errors.add((name(root),hex(pc),"data"));continue
            if op=="push":d+=1
            if op=="pop":
                d-=1
                if a in ("r28","r29"):y=None;pair=None
            if op=="in" and a=="r28, 0x3d":y=None;pair=("sp",d,n)
            elif op=="in" and a=="r29, 0x3e":
                y=-d if pair==("sp",d,pc) else None;pair=None
            elif op=="subi" and toks[0]=="r28":
                pair=("sub",int(toks[1],0),n) if y is not None else None
            elif op in ("sbci","sbc") and toks[0]=="r29":
                if pair and pair[0]=="sub" and pair[2]==pc and y is not None and (op=="sbci" or toks[1]=="r1"):
                    y-=signed16(pair[1]+(256*int(toks[1],0) if op=="sbci" else 0))
                else:y=None
                pair=None
            elif op in ("adiw","sbiw") and toks[0]=="r28":
                if y is not None:y+=(1 if op=="adiw" else -1)*int(toks[1],0)
                pair=None
            elif op=="out" and a=="0x3d, r28":
                if y is None:errors.add((name(root),hex(pc),"unknown SP",d));continue
                d=-y
            elif op=="out" and a.startswith("0x3d,"):
                # Outgoing argument cleanup: exact contiguous compiler
                # SP snapshot, constant add, protected writeback sequence.
                reg=int(toks[1][1:]);lo=f"r{reg}";hi=f"r{reg+1}"
                seq=[ins.get(pc-2*k,(0,"","")) for k in range(8,0,-1)]
                ops=[i[1] for i in seq];args=[i[2].split(";")[0].strip() for i in seq]
                short = short_sp_cleanup(ins,pc,reg)
                if short is not None:
                    # ADIW raises the stack pointer and consumes exactly these bytes.
                    # Every reachable entry into the middle would bypass the snapshot.
                    d -= short
                    cleanup_interiors.update(range(pc-12,pc+2,2))
                elif (ops!=["in","in","subi","sbci","in","cli","out","out"] or
                    args[:2]!=[lo+", 0x3d",hi+", 0x3e"] or
                    not args[2].startswith(lo+", ") or not args[3].startswith(hi+", ") or
                    args[4:]!=["r0, 0x3f","", "0x3e, "+hi,"0x3f, r0"]):
                    errors.add((name(root),hex(pc),"unknown SP pair",a));continue
                else:
                    d+=signed16(int(args[2].split(", ")[1],0)+256*int(args[3].split(", ")[1],0))
            elif op=="sts" and re.match(r"0x00(?:5[dDeE]),",a):
                errors.add((name(root),hex(pc),"direct SP store",a));continue
            elif toks and toks[0] in ("r28","r29") and op not in (
                "push","cp","cpc","cpse","tst","sbrc","sbrs","st","std","out","sts","pop"):
                y=None;pair=None
            if op in ("ld","st") and re.search(r"(?:^|, )(?:Y\+|-Y)(?:,|$)",a):
                y=None;pair=None
            if pc in tables:
                for t in tables[pc]:add((t,d,y,pair))
                continue
            if op in ("icall","eicall","ijmp","eijmp"):
                if terminal_reset_site(ins,pc,physical_name(pc)):
                    # EICALL pushes a three-byte return PC even when its
                    # target is the non-returning recovery/CRT entry.
                    # Charge it before CRT resets SP; no returning edge.
                    peak=max(peak,d+3)
                    continue
                if op in ("icall", "eicall") and (
                    name(root).startswith("loadCompensationMatrix(") or mesh_boot_progress_site(ins, pc, name(root))
                ):
                    t=boot
                else:errors.add((name(root),hex(pc),"indirect",op));continue
            elif op in ("call","rcall"):
                t=target(arg)
                if op=="rcall" and t==n:add((n,d+3,y,pair));continue
            else:t=None
            if t is not None:
                if t==0:
                    if root==main and pc in weak_zero:
                        continue
                    if not name(root).startswith(("Commands::emergencyStop","HAL::resetHardware")):
                        errors.add((name(root),hex(pc),"unexpected reset call"))
                    peak=max(peak,d+3) # CALL 0 still pushes a return PC
                    continue
                pending.append(t)
                edges[root,t][pc]=max(d,edges[root,t].get(pc,0))
                if local_calls is not None:
                    local_calls[state]=t
                add((n,d,y,None));continue
            if op in ("jmp","rjmp"):
                t=target(arg)
                if t==0:
                    if not name(root).startswith(("Commands::emergencyStop","HAL::resetHardware")):
                        errors.add((name(root),hex(pc),"unexpected reset jump"))
                    continue
                if t in labels and physical_name(pc)!=labels[t]:
                    if (split_lcd_row_tail
                            and re.fullmatch(r"UIDisplay::renderNormalRow\(unsigned char\)(?: \[clone [^\]]+\])*", name(root))
                            and re.fullmatch(r"UIDisplay::parse\(char const\*, bool\)(?: \[clone [^\]]+\])*", labels[t])):
                        # A static page's final operation can be compiled as a
                        # tail jump to parse. The caller has popped its locals;
                        # parse inherits the row's three-byte return PC. Model
                        # that entry as a distinct recursion state with zero
                        # additional caller bytes and no fall-through edge.
                        assert physical_name(pc)==name(root) and d==3 and trace is None, (board,hex(pc),d)
                        edges[root,t][pc]=0
                        pending.append(t)
                        continue
                    tail_transfers.add((root,pc,t))
                # Tail jumps share the current frame (including aliases and
                # library helper entry labels), not another return address.
                add((t,d,y,pair));continue
            if op in ("ret","reti","break"):
                if d!=3 and op=="ret":errors.add((name(root),hex(pc),"return depth",d))
                continue
            if op.startswith("br"):add((target(arg),d,y,pair))
            if op in ("sbrc","sbrs","sbic","sbis","cpse"):
                if n not in ins:errors.add((name(root),hex(pc),"skip missing"));continue
                add((n+ins[n][0],d,y,pair))
            add((n,d,y,pair))
        if trace is not None:
            trace[root]={"entry":entry,"edges":local_edges,"calls":local_calls}
        local[root]=peak
    for site in sorted(jump_entries & cleanup_interiors):
        errors.add((physical_name(site), hex(site), "entry inside atomic SP cleanup"))
    result={"board":board,"tables":len(tables),"functions":len(seen),"edges":len(edges),
            "errors":sorted(errors),"main":hex(main), "explicitSystemRegisterSites": sorted(system_sites),
            "provenUnreachableWeakCalls":[hex(pc) for pc in sorted(weak_zero)],
            "weakGuardDiagnostics":weak_guard_errors,
            "frames":[{"address":hex(a),"name":name(a),"localPeakBytes":d} for a,d in sorted(local.items())],
            "tailTransfers":[{"root":hex(a),"pc":hex(pc),"target":hex(t),
                               "physicalCaller":physical_name(pc),"physicalTarget":labels[t]}
                              for a,pc,t in sorted(tail_transfers)],
            "calls":[{"caller":hex(a),"callee":hex(b),
                      "sites":[{"pc":hex(pc),"callerBytes":d,"physicalCaller":physical_name(pc)} for pc,d in sorted(xs.items())]}
                     for (a,b),xs in sorted(edges.items())],
            "limitations":["candidate jump-table range checks, callback/reset source assumptions",
                           "ABI and compiler atomic SP-write sequences assumed",
                           "CRT before main, feasible foreground recursion and IRQ response not bounded"]}
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("sha256")
    parser.add_argument("board",choices=BOARDS)
    parser.add_argument("--canonical",action="store_true")
    args=parser.parse_args()
    with open(args.archive,"rb") as f:assert hashlib.sha256(f.read()).hexdigest()==args.sha256
    with zipfile.ZipFile(args.archive) as z:result=inventory(z,args.board,args.canonical)
    print(json.dumps(result,indent=2))
    if result["errors"]:raise SystemExit(1)
