"""Static AVR cycles for selected interior XY branches in Task0032.

Use the Canonical #2912 archive first and the #290 candidate archive second.
Count from the return of updateAdvanceSteps to the first queuedRate store,
or to the first scale store / brake call of a re-arm on a miss. Endpoints
are exclusive. Nonzero completed rate, no stop, direct owner, pause or
nested interrupt. No complete-slot cost or general timing bound.
"""
import json
import re
import sys
from hashlib import sha256
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Run with assertions enabled")

BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
# Bind the linked .text and reviewed instructions, ignoring debug paths.
PINS = (
    ("6b230423bafb50874135fc073fb040a4b8208aa31242126c6d826633a7716f77",
     "49564c13448d73b34ca508036d8e8d781543e6db3f9d7266f511e3e64e4248cb",
     "864da37befdce41e613827cc795ff80a4d8c2de615b43bff320c509da957c4ee",
     "d71a1004e0826dd77c94eee749688b928f769e4eaeecf6007fa7fd3281fe2c1a"),
    ("8cb60afe6f17d73ad2e54f217db3b69adb625cd6e77e36659ba6236512be02e0",
     "898d7a4eed7dafdb772d357da79334d6813135a232956bb1a819f718af4c83ed",
     "43bfd6fa05fbec354f4d7299d91ef8f0d6f6df6e77530c89fe75ecae025f8612",
     "1821fa5087c70d2217f81b370add57a2a1ffc4e7d9e253d0260bee2f0c60e146"),
)
CYCLES = dict(call=5, ret=5, push=2, pop=2, rjmp=2, lds=2, sts=2, ldd=2, mul=2)
LABELS = ("long StepExecutor::performMove<(unsigned char)1>",
          "StepExecutor::armQueuedEnergy(", "PrintJob::stopBraking() const",
          "queuedBrakeRequested(", "__umulhisi3")
INSTRUCTION = re.compile(r"^ *([0-9a-f]+):\t((?:[0-9a-f]{2} )+) *\t([.a-z][a-z0-9.]*)\b(.*)$", re.M)


def decode(archive, target, board):
    elf = archive.read(board + "/build/Repetier.ino.elf")
    image = archive.read(board + "/recovery-text.bin")
    assert sha256(elf).hexdigest() == target["elf_sha256"] and image in elf
    dump = archive.read(board + "/disassembly.txt").decode()
    labels = re.findall(r"^([0-9a-f]+) <(.*)>:$", dump, re.M)
    digest = sha256(image)
    code, addresses = {}, []
    for label in LABELS:
        (addr, name), = [(addr, name) for addr, name in labels if name.startswith(label)]
        addresses.append(int(addr, 16))
        head = f"{addr} <{name}>:"
        start = dump.index(head)
        end = start + re.search(r"^[0-9a-f]+ <.*>:$", dump[start+len(head):], re.M).start() + len(head)
        digest.update(head.encode())
        for row in INSTRUCTION.finditer(dump, start, end):
            pc, raw = int(row[1], 16), bytes.fromhex(row[2])
            assert pc not in code and raw == image[pc:pc+len(raw)]
            digest.update(row[0].encode())
            code[pc] = (len(raw), row[3], row[4])
    return digest.hexdigest(), code, addresses


def trace(code, pc, end, branches):
    cycles = reads = stores = 0
    stack, calls = [], []
    while pc != end:
        assert cycles < 500
        width, op, arg = code[pc]
        after = pc + width
        reads += op == "lds" and "stepIntervalTicks" in arg
        stores += op == "sts" and "queuedPhase" in arg
        if op in ("rjmp", "call") or op.startswith("br"):
            dst = int(re.search(r";\s*0x([0-9a-f]+)", arg)[1], 16)
            if op == "call":
                stack.append(after)
                calls.append(arg.split("<")[1].split("(")[0].split(">")[0])
            if op.startswith("br"):
                taken = branches.pop(pc)
                cycles += 1 + taken
                pc = dst if taken else after
                continue
            after = dst
        elif op == "ret":
            after = stack.pop()
        elif op == "cpse":
            # All healthy brake checks skip one single-word jump.
            assert code[after][1] == "rjmp"
            if branches.pop(pc, True):
                cycles += 1
                after += 2
        else:
            assert op in CYCLES or op in "movw cp cpc subi ldi cpi add adc eor".split()
        cycles += CYCLES.get(op, 1)
        pc = after
    assert not branches
    return cycles, reads, stores, len(stack), calls


def measure(code, addresses, board, candidate, inside, flat, eligible=True, miss=None):
    p, arm, stop, _, _ = addresses
    # The RF1000 has two extra runs of instructions before these sites.
    t = p + (8 if board == "RF1000" else 0)
    r = p + (0x32 if board == "RF1000" else 0)
    start, end = t + 0x7b2, t + (0x846 if candidate else 0x7c8)
    assert "updateAdvanceSteps" in code[start-4][2] and "queuedRate" in code[end][2]
    assert not (flat and (not eligible or miss == "rate")) and (eligible or not inside)
    branch = {t+0x7b6: candidate}  # completed rate is nonzero
    if candidate:
        branch[t+0x7c0] = flat
        if not flat:
            branch.update({r+0xae2: False, r+0xaf0: miss == "rate"})
            if miss != "rate":
                branch.update({r+0xafe: False, r+0xb20: inside})
                if inside:
                    branch[r+0xb4c] = False  # exact energy <= exit
        if miss != "rate":
            branch.update({t+0x7c8: True, t+0x7e0: miss != "scale"})
            if not miss:
                branch[t+0x7f0] = flat
                if not flat:
                    branch.update({t+0x812: True, t+0x82e: not eligible})
    else:
        branch[r+0xaf2] = miss != "rate"
        if miss != "rate":
            branch.update({r+0xb02: True, r+0xb26: not inside,
                           r+0xb58: True, r+0xb70: miss != "scale"})
            if inside:
                branch[r+0xb50] = True
            if not miss:
                branch[r+0xb9c] = True
    if miss:
        branch.update({arm+0x2e: True, arm+0x5c: False, arm+0x72: miss == "rate"})
        end = arm + (0x74 if miss == "scale" else 0xac)
        assert ("queuedCadenceScale" if miss == "scale" else "queuedBrakeRequested") in code[end][2]
    else:
        branch.update({stop+12: False, stop+20: False})
    cycles, reads, stores, depth, calls = trace(code, start, end, branch)
    if miss:
        assert depth == 1 and not reads and not stores and calls == ["StepExecutor::armQueuedEnergy"]
    else:
        assert depth == 0 and reads == 4 and stores == int(candidate and not flat and eligible)
        expected = ["queuedBrakeRequested", "PrintJob::stopBraking"]
        if not (candidate and flat):
            expected.append("__umulhisi3")
        assert calls == expected
    return cycles


def check(path, candidate):
    with ZipFile(path) as archive:
        summary = json.loads(archive.read("summary.json"))
        assert set(summary["targets"]) == set(BOARDS) and not summary["failures"]
        for board, pin in zip(BOARDS, PINS[candidate]):
            digest, code, addresses = decode(archive, summary["targets"][board], board)
            assert digest == pin, (board, digest)

            def cost(inside=False, flat=False, **kwargs):
                return measure(code, addresses, board, candidate, inside, flat, **kwargs)

            values = (
                cost(True, True), cost(False, True), cost(True), cost(), cost(eligible=False),
                cost(miss="rate"), cost(True, True, miss="scale"), cost(False, True, miss="scale"),
                cost(True, miss="scale"), cost(miss="scale"),
            )
            expected = ((84, 84, 206, 184, 182, 88, 93, 93, 156, 134) if candidate else
                        (181, 160, 181, 160, 160, 81, 148, 127, 148, 127))
            assert values == expected, (board, values)
            print(summary["sha"], board, *values)


if __name__ == "__main__":
    baseline, candidate = sys.argv[1:]
    print("sha board steadyIn steadyOut firstIn firstOut aboveExitOut missRate "
          "scaleSteadyIn scaleSteadyOut scaleFirstIn scaleFirstOut")
    check(baseline, False)
    check(candidate, True)
