#!/usr/bin/env python3
"""Check that the recovery WDR inventory excludes only verified GCC7 switch data."""
from pathlib import Path
import runpy

tables = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                            "tools/task0034/recovery-link.py"))["proven_parser_tables"]

# A 0x95a8 table word is an AVR function-local word address, or a WDR when
# decoded as executable code. Keep the two uses in the same fixture.
TABLE = 0x12998
CASE = 2 * 0x95a8


def fixture(count, *, first_target=CASE, external_target=None, guard_branch=0x1298a,
            owner="dispatchScanWork(bool)", case_owner=None):
    rows = []

    def row(pc, raw, op, args="", name=owner):
        rows.append((pc, bytes.fromhex(raw), op, args, name))

    row(0x128f4, "0895", "ret")
    row(0x1297e, "e0912709", "lds", "r30, 0x0927")
    row(0x12982, "e150", "subi", "r30, 0x01")
    compare = 0x30e0 | (count & 15) | ((count & 0xf0) << 4)
    row(0x12984, compare.to_bytes(2, "little").hex(), "cpi", f"r30, 0x{count:02x}")
    row(0x12986, "08f0", "brcs", f"0x{guard_branch:x}")
    row(0x12988, "b5cf", "rjmp", "0x128f4")
    row(0x1298a, "f0e0", "ldi", "r31, 0")
    row(0x1298c, "8827", "eor", "r24, r24")
    row(0x1298e, "e453", "subi", "r30, 0x34")
    row(0x12990, "fb46", "sbci", "r31, 0x6b")
    row(0x12992, "8f4f", "sbci", "r24, 0xff")
    row(0x12994, "0d94caeb", "jmp", "0x3d794 <__tablejump2__>")
    for index in range(count):
        raw = (first_target // 2 if not index else CASE // 2).to_bytes(2, "little")
        row(TABLE + 2 * index, raw.hex(), "wdr" if raw == b"\xa8\x95" else ".word")
    row(CASE, "a895", "wdr", name=case_owner or owner)
    for offset, raw in enumerate(("ee0f", "ff1f", "881f", "8bbf", "0790", "f691", "e02d", "1994")):
        row(0x3d794 + 2 * offset, raw, ".word", name="__tablejump2__")
    if external_target is not None:
        row(0x10000, "0c94" + (external_target // 2).to_bytes(2, "little").hex(),
            "jmp", f"0x{external_target:x}", name="caller")
    return sorted(rows)


def rejected(**kwargs):
    try:
        tables(fixture(21, **kwargs))
    except AssertionError:
        return
    raise AssertionError(f"unverified table accepted: {kwargs}")


# RF1000 also emits a private LTO clone. Only accept this exact label form
# and a complete dispatch whose executable destinations have the same owner.
plain = "dispatchScanWork(bool)"
clone = plain + " [clone .lto_priv.1115]"
for owner in (plain, clone):
    for count in (10, 21, 40):
        rows = fixture(count, owner=owner)
        data = tables(rows)
        assert data == [(TABLE, TABLE + 2 * count)]
        executable_wdr = [pc for pc, raw, _, _, _ in rows if raw == b"\xa8\x95" and
                          not any(start <= pc < end for start, end in data)]
        assert executable_wdr == [CASE]
    assert not tables(fixture(22, owner=owner))
    rejected(owner=owner, first_target=TABLE)
    rejected(owner=owner, guard_branch=0x1298c)
    rejected(owner=owner, external_target=TABLE + 8)
    rejected(owner=owner, external_target=0x1298c)
rejected(owner=clone, case_owner=plain)
rejected(owner=clone, case_owner=plain + " [clone .lto_priv.1116]")
for invalid in (clone+" extra", plain+" [clone .lto_priv.x]", "other"+clone):
    assert not tables(fixture(21, owner=invalid))
print("Recovery switch WDR inventory: plain and LTO, three table sizes and 15 rejection controls passed")

# RF1000 exact #2106 scan-dispatch boundary, retaining actual table
# words, bounds and branch encodings. Unrelated executable bodies are
# represented by instruction-boundary stubs; the full artifact is retained
# separately. The false CALL's second word is the real LDS r24 opcode.
def call_boundary(*, entry=True, lds="8091", operand="3f0a", zero="8823", into_operand=False,
                  apparent_jump=False):
    owner="dispatchScanWork(bool)"
    rows=[]
    def row(pc, raw, op, args="", name=owner):
        rows.append((pc,bytes.fromhex(raw),op,args,name))
    row(0x11d3a,"0895","ret")
    if entry:
        row(0x11d9c,"35c0","rjmp","0x11e08")
        row(0x11da4,"31c0","rjmp","0x11e08")
    row(0x11dc4,"e091ac08","lds","r30, 0x08ac")
    row(0x11dc8,"e150","subi","r30, 1")
    row(0x11dca,"e531","cpi","r30, 21")
    row(0x11dcc,"08f0","brcs","0x11dd0")
    row(0x11dce,"b5cf","rjmp","0x11d3a")
    row(0x11dd0,"f0e0","ldi","r31, 0")
    row(0x11dd2,"8827","eor","r24, r24")
    row(0x11dd4,"e151","subi","r30, 0x11")
    row(0x11dd6,"f147","sbci","r31, 0x71")
    row(0x11dd8,"8f4f","sbci","r24, 0xff")
    row(0x11dda,"0c948a58","jmp","0xb114 <__tablejump2__>")
    words=[0x8f35,0x8f56,0x8f60,0x8fa2,0x8fcb,0x900f,0x90a5,0x9101,0x9106,
           0x910b,0x9138,0x913d,0x9146,0x9149,0x9156,0x8f0e,0x9253,0x9279,
           0x927d,0x947a,0x94bf]
    if apparent_jump:
        words[-1]=0x940c
    for i,w in enumerate(words[:-1]):
        row(0x11dde+2*i,w.to_bytes(2,"little").hex(),".word")
    row(0x11e06,("0c94" if apparent_jump else "bf94")+lds,
        "jmp" if apparent_jump else "call","0x12300" if apparent_jump else "0x2f2300")
    row(0x11e0a,operand,"sbc")
    row(0x11e0c,zero,"and","r24, r24")
    for w in set(words):
        row(2*w,"0895","ret")
    for i,raw in enumerate(("ee0f","ff1f","881f","8bbf","0790","f691","e02d","1994")):
        row(0xb114+2*i,raw,".word",name="__tablejump2__")
    if into_operand:
        row(0x10000,"0c94058f","jmp","0x11e0a",name="caller")
    return sorted(rows)

for apparent_jump in (False,True):
    rows=call_boundary(apparent_jump=apparent_jump)
    assert tables(rows)==[(0x11dde,0x11e08)]
    assert (0x11e08,bytes.fromhex("80913f0a"),"lds","r24, 0x0a3f","dispatchScanWork(bool)") in rows
    assert all(x[0]!=0x11e0a for x in rows)
    for fault in (dict(entry=False),dict(lds="1092"),dict(operand="0022"),
                  dict(zero="0000"),dict(into_operand=True)):
        try:
            tables(call_boundary(apparent_jump=apparent_jump,**fault))
        except AssertionError:
            pass
        else:
            raise AssertionError(("unproven CALL/JMP table crossing accepted",apparent_jump,fault))
print("Recorded CALL and analogous JMP/table boundaries and ten negative controls passed")

# Two bounded switch tables sharing a dispatch owner and helper. The first
# table must be revalidated after repairing the second table's boundary.
# Only the first table is derived from the exact failed RF1000 image;
# the second boundary is synthetic.
def two_tables(*, target_later=None, entry_from_data=False):
    rows={r[0]:r for r in call_boundary()}
    owner="dispatchScanWork(bool)"
    end=TABLE+42
    for r in fixture(21):
        if r[4]!="__tablejump2__":
            rows[r[0]]=r
    rows[0x12994]=(0x12994,bytes.fromhex("0c948a58"),"jmp","0xb114 <__tablejump2__>",owner)
    # 0x94ef is both a CALL-like word and the address of a real case.
    rows[end-2]=(end-2,bytes.fromhex("ef948091"),"call","0x3b2300",owner)
    rows[0x129de]=(0x129de,bytes.fromhex("0895"),"ret","",owner)
    rows[end+2]=(end+2,bytes.fromhex("3f0a"),"sbc","",owner)
    rows[end+4]=(end+4,bytes.fromhex("8823"),"and","r24, r24",owner)
    entry=0x12970
    rjmp=0xc000 | ((end-entry-2)//2)
    if entry_from_data:
        # A previous table word can appear to be a branch to the LDS.
        # Its actual interpretation is a word address of a valid case.
        data=0x11dde
        apparent_rjmp=0xc000 | ((end-data-2)//2)
        rows[data]=(data,apparent_rjmp.to_bytes(2,"little"),"rjmp",f"0x{end:x}",owner)
        case=2*apparent_rjmp
        rows[case]=(case,bytes.fromhex("0895"),"ret","",owner)
    else:
        rows[entry]=(entry,rjmp.to_bytes(2,"little"),"rjmp",f"0x{end:x}",owner)
    if target_later is not None:
        # First table targets either the real LDS or its false operand entry.
        target=end+target_later
        rows[0x11dde]=(0x11dde,(target//2).to_bytes(2,"little"),".word","",owner)
    return sorted(rows.values())


expected=[(0x11dde,0x11e08),(TABLE,TABLE+42)]
assert tables(two_tables())==expected
assert tables(two_tables(target_later=0))==expected
try:
    tables(two_tables(target_later=2))
except AssertionError as error:
    assert error.args and error.args[0]==("invalid final switch destination",hex(TABLE+44),"dispatchScanWork(bool)"),error
else:
    raise AssertionError("earlier table accepted a later reconstructed instruction's operand")
print("Cross-table final instruction destinations: two positive controls and operand rejection passed")

try:
    tables(two_tables(entry_from_data=True))
except AssertionError as error:
    assert error.args and error.args[0][0]=="no proven entry to reconstructed LDS",error
else:
    raise AssertionError("earlier table data accepted as an independent executable RJMP")
print("Cross-table false RJMP witness rejected")


# RF2000v2 native #887, tested merge 936b2d8595652a72fae1c1d2b84afff4d3eb3ede.
# Actual 21-word scan table, helper and independently encoded entries from
# the failed disassembly. Unrelated executable bodies use boundary stubs.
# Artifact 16078975546, SHA256 530fabc4a8d025dd822dd1a0ef8ce27a7d760413e3c564df7019fd5732c35a44.
def jmp_lds_boundary(*, entry=True, lds="8091", operand="610a", zero="8823", into_operand=False):
    owner="dispatchScanWork(bool)"
    rows=[]
    def row(pc, raw, op, args="", name=owner):
        rows.append((pc,bytes.fromhex(raw),op,args,name))
    row(0x11c76,"0895","ret")
    if entry:
        row(0x11cd8,"35c0","rjmp","0x11d44")
        row(0x11ce0,"31c0","rjmp","0x11d44")
    row(0x11d00,"e0913409","lds","r30, 0x0934")
    row(0x11d04,"e150","subi","r30, 1")
    row(0x11d06,"e531","cpi","r30, 21")
    row(0x11d08,"08f0","brcs","0x11d0c")
    row(0x11d0a,"b5cf","rjmp","0x11c76")
    row(0x11d0c,"f0e0","ldi","r31, 0")
    row(0x11d0e,"8827","eor","r24, r24")
    row(0x11d10,"e357","subi","r30, 0x73")
    row(0x11d12,"f147","sbci","r31, 0x71")
    row(0x11d14,"8f4f","sbci","r24, 0xff")
    row(0x11d16,"0d9477b7","jmp","0x36eee <__tablejump2__>")
    words=[0x8ed3,0x8ef4,0x8efe,0x8f3e,0x8f67,0x8fab,0x9041,0x909d,0x90a2,
           0x90a7,0x90d2,0x90d7,0x90e0,0x90e3,0x90f0,0x8eac,0x91ed,0x9213,
           0x9217,0x9418,0x945d]
    for i,w in enumerate(words[:-1]):
        row(0x11d1a+2*i,w.to_bytes(2,"little").hex(),".word")
    row(0x11d42,"5d94"+lds,"jmp","0x172300")
    row(0x11d46,operand,"sbc")
    row(0x11d48,zero,"and","r24, r24")
    for w in set(words):
        row(2*w,"0895","ret")
    for i,raw in enumerate(("ee0f","ff1f","881f","8bbf","0790","f691","e02d","1994")):
        row(0x36eee+2*i,raw,".word",name="__tablejump2__")
    if into_operand:
        row(0x10000,"0c94a38e","jmp","0x11d46",name="caller")
    return sorted(rows)

rows=jmp_lds_boundary()
assert tables(rows)==[(0x11d1a,0x11d44)]
assert (0x11d44,bytes.fromhex("8091610a"),"lds","r24, 0x0a61","dispatchScanWork(bool)") in rows
assert all(x[0]!=0x11d46 for x in rows)
for fault in (dict(entry=False),dict(lds="1092"),dict(operand="0022"),
              dict(zero="0000"),dict(into_operand=True)):
    try:
        tables(jmp_lds_boundary(**fault))
    except AssertionError:
        pass
    else:
        raise AssertionError(("unproven JMP/LDS table crossing accepted",fault))
print("RF2000v2 recorded JMP/LDS table boundary and five negative controls passed")


# RF2000 #2570/#1006, tested merge 1432bac12cb63d4fb43eccc7226034554eed210e.
# Exact dispatch instructions and 21+10 table words from the retained failed
# native/canonical disassemblies; unrelated case bodies use boundary stubs.
# 0x19082 is NOT an RJMP into the first table: 0xc9f0 is a word address.
def scan_pair(*, second_count=10, bad_word=False, external=False):
    owner = "dispatchScanWork(bool)"
    rows = {}
    def row(pc, raw, op, args="", name=owner):
        rows[pc] = (pc, bytes.fromhex(raw), op, args, name)
    row(0x1839e, "0895", "ret")
    for pc, raw, op, args in (
        (0x18428,"e0913309","lds","r30, 0x0933"),
        (0x1842c,"e150","subi","r30, 1"),
        (0x1842e,"e531","cpi","r30, 21"),
        (0x18430,"08f0","brcs","0x18434"),
        (0x18432,"b5cf","rjmp","0x1839e"),
        (0x18434,"f0e0","ldi","r31, 0"),
        (0x18436,"8827","eor","r24, r24"),
        (0x18438,"ef5d","subi","r30, 0xdf"),
        (0x1843a,"fd43","sbci","r31, 0x3d"),
        (0x1843c,"8f4f","sbci","r24, 0xff"),
        (0x1843e,"0c940961","jmp","0xc212 <__tablejump2__>"),
        (0x19058,"e091a503","lds","r30, 0x03a5"),
        (0x1905c,"e150","subi","r30, 1"),
        (0x1905e,(0x30e0 | second_count).to_bytes(2,"little").hex(),"cpi",f"r30, {second_count}"),
        (0x19060,"08f0","brcs","0x19064"),
        (0x19062,"9dc9","rjmp","0x1839e"),
        (0x19064,"f0e0","ldi","r31, 0"),
        (0x19066,"8827","eor","r24, r24"),
        (0x19068,"e75c","subi","r30, 0xc7"),
        (0x1906a,"f743","sbci","r31, 0x37"),
        (0x1906c,"8f4f","sbci","r24, 0xff"),
        (0x1906e,"0c940961","jmp","0xc212 <__tablejump2__>"),
    ):
        row(pc, raw, op, args)
    first = [0xc267,0xc288,0xc292,0xc2d2,0xc2fb,0xc33f,0xc3d5,
             0xc431,0xc436,0xc43b,0xc466,0xc46b,0xc474,0xc477,
             0xc484,0xc240,0xc581,0xc5a7,0xc5ab,0xc7a8,0xc7ed]
    second = [0xc843,0xc876,0xc89a,0xc8f6,0xc901,0xc929,0xc94f,
              0xc973,0xc9f0,0xca2f]
    for w in set(first+second):
        row(2*w,"0895","ret")
    for start, words in ((0x18442,first),(0x19072,second)):
        for i,w in enumerate(words):
            row(start+2*i,w.to_bytes(2,"little").hex(),".word")
    row(0x19082,"f0c9","rjmp","0x18464")
    if bad_word:
        row(0x19082,(0x18464//2).to_bytes(2,"little").hex(),".word")
    if external:
        row(0x180d0,"0c943bc8","jmp","0x19076")
    for i,raw in enumerate(("ee0f","ff1f","881f","8bbf","0790","f691","e02d","1994")):
        row(0xc212+2*i,raw,".word",name="__tablejump2__")
    return sorted(rows.values())


assert tables(scan_pair()) == [(0x18442,0x1846c),(0x19072,0x19086)]
for fault in (dict(second_count=11),dict(bad_word=True),dict(external=True)):
    try:
        tables(scan_pair(**fault))
    except AssertionError:
        pass
    else:
        raise AssertionError(("unproved 10-entry scan table accepted",fault))
print("RF2000 recorded 21+10 switch tables and three rejection controls passed")
