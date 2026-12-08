#!/usr/bin/env python3
"""Bind ECMP lround to its reviewed body, not the next unrelated helper."""
from pathlib import Path
from types import SimpleNamespace
import runpy

proof = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                           "tools/task0032/ecmp_rounding_proof.py"))
review = proof["reviewed_block"]
# Exact #2450 RF1000 disassembly/HEX bytes, tested merge ce43d5aef201f16d3057e7b4c6d6af2c13ea0058.
# Artifact 16081601211, SHA256 24d0accd2ba6945e6228cc700d31328a566b08b6e594b9ca3a0dc6eb98a5df47.
# The additional 72-byte round function starts immediately after lround.
ROWS = """000 0f9466b4 call 0x368cc
004 58f1 brcs .+86
006 9e57 subi r25,0x7E
008 60f1 brcs .+88
00a 9851 subi r25,0x18
00c a0f0 brcs .+40
00e e9f0 breq .+58
010 9830 cpi r25,0x08
012 20f5 brcc .+72
014 092e mov r0,r25
016 9927 eor r25,r25
018 660f add r22,r22
01a 771f adc r23,r23
01c 881f adc r24,r24
01e 991f adc r25,r25
020 0a94 dec r0
022 d1f7 brne .-12
024 12c0 rjmp .+36
026 062e mov r0,r22
028 672f mov r22,r23
02a 782f mov r23,r24
02c 8827 eor r24,r24
02e 985f subi r25,0xF8
030 11f4 brne .+4
032 000c add r0,r0
034 07c0 rjmp .+14
036 993f cpi r25,0xF9
038 b4f3 brlt .-20
03a 8695 lsr r24
03c 7795 ror r23
03e 6795 ror r22
040 9395 inc r25
042 d9f7 brne .-10
044 611d adc r22,r1
046 711d adc r23,r1
048 811d adc r24,r1
04a 3ef4 brtc .+14
04c 9095 com r25
04e 8095 com r24
050 7095 com r23
052 6195 neg r22
054 7f4f sbci r23,0xFF
056 8f4f sbci r24,0xFF
058 9f4f sbci r25,0xFF
05a 0895 ret
05c 6894 set
05e 0d9481b4 jmp 0x36902
062 0d9480b4 jmp 0x36900
066 0f9466b4 call 0x368cc
06a e8f0 brcs .+58
06c 9e37 cpi r25,0x7E
06e e8f0 brcs .+58
070 9639 cpi r25,0x96
072 b8f4 brcc .+46
074 9e38 cpi r25,0x8E
076 48f4 brcc .+18
078 672f mov r22,r23
07a 782f mov r23,r24
07c 8827 eor r24,r24
07e 985f subi r25,0xF8
080 f9cf rjmp .-14
082 8695 lsr r24
084 7795 ror r23
086 6795 ror r22
088 9395 inc r25
08a 9539 cpi r25,0x95
08c d0f3 brcs .-12
08e b62f mov r27,r22
090 b170 andi r27,0x01
092 6b0f add r22,r27
094 711d adc r23,r1
096 811d adc r24,r1
098 20f4 brcc .+8
09a 8795 ror r24
09c 7795 ror r23
09e 6795 ror r22
0a0 9395 inc r25
0a2 0d9417b7 jmp 0x36e2e
0a6 0d9432b7 jmp 0x36e64
0aa 0d9481b4 jmp 0x36902"""

def fixture(with_round, mutation=None):
    begin = 0x36cda
    symbols = {"lround": begin, "sin": begin + (174 if with_round else 102),
               "__fp_splitA": 0x368cc, "__fp_zero": 0x36900,
               "__fp_szero": 0x36902, "__fp_mintl": 0x36e2e,
               "__fp_mpack": 0x36e64}
    if with_round:
        symbols["round"] = begin + 102
    sizes = {"lround": 102, "round": 72}
    flash = bytearray(0x40000)
    code, lines = {}, []
    for row in ROWS.splitlines():
        offset, raw, op, *rest = row.split()
        offset = int(offset, 16)
        if not with_round and offset >= 102:
            break
        if mutation == "body" and offset == 0x5a:
            raw, op = "0000", "nop"
        pc = begin + offset
        raw = bytes.fromhex(raw)
        args = tuple(rest[0].split(",")) if rest else ()
        code[pc] = (len(raw), op, args, "")
        flash[pc:pc+len(raw)] = raw
        lines.append(f"{pc:x}: {raw.hex(' ')}  {op} {','.join(args)}")
    if mutation == "size":
        sizes["lround"] = 100
    if mutation == "raw":
        flash[begin + 4] ^= 1
    if mutation == "destination":
        # A distinct symbol at the same address must not preserve the hash.
        symbols["unexpected_helper"] = symbols["__fp_splitA"]
    return SimpleNamespace(board="RF1000", symbols=symbols, sizes=sizes,
                           labels={v:k for k,v in symbols.items()},
                           code=code, flash=flash), "\n".join(lines)

def rejected(fn, expected):
    try:
        fn()
    except AssertionError as error:
        assert error.args and expected in str(error.args[0]), error
    else:
        raise AssertionError("unreviewed helper accepted")

first, after = proof["BLOCKS"]["lround"]
assert first == "lround" and after == 102
for with_round in (False, True):
    img, dis = fixture(with_round)
    result, canonical = review(img, dis, "lround", first, after)
    assert result["bytes"] == 102
    assert result["normalizedSha256"] == "84e40a31f262bd570c5112752eedf3b8804ba9ecfab9806008e894f0f8f9e789"
    if with_round:
        rejected(lambda: review(img, dis, "lround", first, "sin"), "reviewed helper changed")
    else:
        assert review(img, dis, "lround", first, "sin")[1] == canonical
for mutation, expected in (("size", "reviewed helper size changed"),
                           ("body", "reviewed helper changed"),
                           ("raw", "lround"),
                           ("destination", "reviewed helper changed")):
    img, dis = fixture(True, mutation)
    rejected(lambda: review(img, dis, "lround", first, after), expected)
print("ECMP lround: recorded adjacent round regression, original boundary and four negative controls PASS")
