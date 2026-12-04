"""Bound the minimum linked work around a normal queued pure-E Timer1 period."""
import argparse
import bisect
import hashlib
import heapq
import itertools
import json
import re
import runpy
import sys
from pathlib import Path
from zipfile import ZipFile


def address(instruction):
    _, op, args = instruction
    if op not in ("lds", "sts"):
        return None
    fields = args.split(";")[0].split(",")
    return int(fields[1 if op == "lds" else 0].strip(), 0)


def minimum_cost(instruction):
    # Classic ATmega2560: charge only one even for unknown indirect targets,
    # and only two for these instructions even when the linked part needs more.
    op = instruction[1]
    if op in ("lds", "sts"):
        return 2 if address(instruction) >= 0x0200 else 1
    return 2 if op in ("push", "pop", "rjmp", "adiw", "sbiw", "call", "ret",
                       "rcall", "jmp", "mul", "muls") else 1


def shortest(graph, instructions, starts, target, weighted):
    serial = itertools.count()
    lengths = dict.fromkeys(starts, 0)
    queue = [(0, next(serial), state) for state in lengths]
    heapq.heapify(queue)
    while queue:
        clocks, _, state = heapq.heappop(queue)
        if clocks != lengths[state]:
            continue
        if target(state[0]):
            return clocks
        distance = clocks + (minimum_cost(instructions[state[0]]) if weighted else 1)
        for successor in graph.successors(state):
            if successor not in lengths or distance < lengths[successor]:
                lengths[successor] = distance
                heapq.heappush(queue, (distance, next(serial), successor))
    raise ValueError("no linked endpoint")


def analyze(source, archive, board, irq_file):
    sys.path.insert(0, str(source / "tools/task0034"))
    inventory = runpy.run_path(str(source / "tools/task0034/irq-mask-cfg.py"))["inventory"]
    scope = inventory.__globals__
    exclusion = scope["timer1_exclusion"]
    with ZipFile(archive) as images:
        irq = json.loads(irq_file.read_bytes() if irq_file else images.read("task0032/irq-cpu.json"))
        meta = json.loads(images.read("summary.json"))
        elf = hashlib.sha256(images.read(board + "/build/Repetier.ino.elf")).hexdigest()
        assert irq["testedMerge"] == meta["sha"] and elf == meta["targets"][board]["elf_sha256"]
        reference = irq["boards"][board]["17"]["pendingAdvanceGate"]
        listing = images.read(board + "/disassembly.txt").decode()
        functions = sorted((int(pc, 16), name) for pc, name in
                           re.findall(r"^([0-9a-f]+) <(.*)>:$", listing, re.M))
        positions = [pc for pc, _ in functions]
        result = {}

        def owner(pc):
            return functions[bisect.bisect_right(positions, pc) - 1][1]

        def inspect(graph, root, instructions):
            gate = scope["pending_advance_gate"](images, board + "/", graph, root, instructions)
            assert all(gate[key] == val for key, val in reference.items())
            after = int(gate["normalDispatchSuccessor"], 16)
            flag = int(gate["gateInstructions"][3], 16)
            linked_pcs = {state[0] for state in graph}
            queued = {pc for pc in linked_pcs
                      if instructions[pc][1] == "sts" and "<Printer::extrusionOutput>" in instructions[pc][2]
                      and owner(pc).startswith("long StepExecutor::performMove<(unsigned char)1>(PrintLine*)")}
            enables = {s[0] for s in graph if instructions[s[0]][1] == "sts"
                       and address(instructions[s[0]]) == 0x6e and owner(s[0]).startswith("ExtrusionOutput::startTimer(")}
            assert len(queued) == 2 and len(enables) == 1
            queued_states = [s for s in graph if s[0] in queued]
            post_gate = [s for s in graph if s[0] == after]
            post_arm = [n for s in graph if s[0] in enables for n in graph.successors(s)]

            def sample(pc):
                return instructions[pc][1] == "lds" and address(instructions[pc]) == 0x84

            def limits(weighted):
                def path(starts, predicate):
                    return shortest(graph, instructions, starts, predicate, weighted)
                return dict(prefix=path([root], lambda pc: pc == flag),
                            postToStore=path(post_gate, queued.__contains__),
                            storeToCounter=path(queued_states, sample),
                            armToCounter=path(post_arm, sample))

            result.update(clocksAtUnitCost=limits(False), clocksAtConservativeCost=limits(True),
                          queuedStorePcs=[hex(pc) for pc in sorted(queued)], armLowPc=hex(next(iter(enables))),
                          gateFlagRead=hex(flag), postGate=hex(after))
            return exclusion(graph, root, instructions)

        scope["timer1_exclusion"] = inspect
        inventory(images, board)
        assert "postGate" in result
        return dict(testedSha=meta["sha"], board=board, elf=elf, **result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("board")
    parser.add_argument("out", type=Path)
    parser.add_argument("--irq", type=Path, help="external exact-image IRQ report for a native recovery ZIP")
    args = parser.parse_args()
    args.out.write_text(json.dumps(analyze(args.source, args.archive, args.board, args.irq), indent=2) + "\n")
