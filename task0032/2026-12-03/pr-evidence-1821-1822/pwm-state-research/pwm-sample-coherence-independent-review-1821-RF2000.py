#!/usr/bin/env python3
"""Reproducibly rerun the independent #1821 RF2000 PWM graph review.

This saves the previously executed temporary bit-pattern-set oracle,
breadth-first product construction and backwards-DP check with explicit
provenance. The original calculation core is unchanged; argument parsing,
input pins, the earlier 81-state arithmetic check and JSON output are added.

Only --output and a temporary analyzer report are written. No firmware,
repository, hardware or global response/safety qualification is changed.
Run with Python -B. The base graph and instruction costs remain shared with
the pinned analyzer; transfer-domain and path-aggregation checks are the
independent parts of this diagnostic.
"""
import argparse
from collections import deque
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
SOURCE = "9f70cb948a9325c1a8fd3a88b3b1ace3addc8a22"
IMAGE_SOURCE = "95e6c4f1a02da82ba81db09f2ee23fb4552f8d30"
ANALYSIS_SHA256 = "cef5db80a238e979415ed52f9dca09d4f18de070fcf188e9ec24864f9676223f"
ARCHIVE_SHA256 = "59e78f212215ac6f35e4c857135aada0a6ed32fadeb27763b961d194a491378f"
SOURCE_HASHES = {
    "tools/task0034/irq-mask-cfg.py": "7a3c135c575f06f292bad91e9a0c99f7e4f68e17489307be9d2f37615dc4583a",
    "tools/task0034/avr_constant.py": "f62563528d0f320eb9148850551315219a27b4dabc66c68e532361f0f66f7b19",
    "tools/task0034/timer1_exclusion.py": "d6cd9f4257bbe8b70e9a74eb76cf8d92278fb2c472e0a52b42c28b22c0dda292",
    "tools/task0034/system_register_sites.py": "a3c7a7696f2ca962a366f0849fa96efbf4b48f193bd21486aa1002e316ec502e",
    "tools/task0034/pwm_event_cost.py": "b7ca046f9a930a63edcf7bbe1e36fad210d1a120a58514337350f81828dbb445",
    "tools/task0032/finite-window-demand.py": "fe242bfa39fe06266a9f67b6797429c98ede63d4634c7cad4b936df6701581a4",
}
ARTIFACT_HASHES = {
    "summary.json": "5330a9ba528c5a3656878e7dff9782ba32428aced3c14407537273d81c0cd761",
    "RF2000/build/Repetier.ino.elf": "bcecd5231fdde814fe315b7d4a98b7b8cbb98e226637e57ee243097b21fc4949",
    "RF2000/build/Repetier.ino.hex": "8938d88a615301415fd88ac274656a5e058176f6fc14a19c0c7be8e5e0748ecc",
    "RF2000/build/sketch/HAL.cpp": "2c1621b2ae0c6b0f1dd2a541ae1cf439d20701a304a2eaf37230091139892f90",
    "RF2000/disassembly.txt": "c5d980f17fa55c65bc7ff4b088e1ab828a591612c455dd4a7e168da2772d4e2b",
    "RF2000/symbols.txt": "4c2d6e2897cc0dce3857e2b9e97e5e1036ff43be8dbd3220748805ed07a8400c",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def partial_domain_checks(module):
    mask = module.SAMPLE_MASK
    abstract = []
    for known in range(256):
        if known & ~mask:
            continue
        for value in range(256):
            if value & ~known:
                continue
            abstract.append(module.facts(known, value))
    assert len(set(abstract)) == 81
    patterns = [i for i in range(256) if not i & ~mask]

    def concretize(value):
        known, bits = value >> 8, value & 255
        return {x for x in patterns if x & known == bits}

    checks = 0
    for value in abstract:
        actual = concretize(value)
        assert actual
        for immediate in range(256):
            out = module.masked_and(value, immediate)
            assert concretize(out) == {x & immediate for x in actual}
            out = module.masked_or(value, immediate)
            assert concretize(out) == {(x | immediate) & mask for x in actual}
            checks += 2
        for bit in (1, 8, 32, 64):
            for required in (False, True):
                out = module.constrain(value, bit, required)
                accepted = {x for x in actual if bool(x & bit) == required}
                assert (None if out is None else concretize(out)) == (accepted if accepted else None)
                checks += 1
    assert checks == 42120
    return {"abstractStates": len(abstract), "abstractOperationChecks": checks,
            "allAndOrImmediates": 256, "status": "PASS"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--analysis-script", required=True, type=Path)
    parser.add_argument("--networkx-path", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    repo, archive, p = args.repo.resolve(), args.archive.resolve(), args.analysis_script.resolve()
    output = args.output.resolve()
    assert repo != output and repo not in output.parents, "write evidence outside repository"
    assert output not in (p, archive, Path(__file__).resolve())
    head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    assert sha256(p.read_bytes()) == ANALYSIS_SHA256
    assert sha256(archive.read_bytes()) == ARCHIVE_SHA256
    for relative, expected in SOURCE_HASHES.items():
        assert sha256((repo / relative).read_bytes()) == expected, relative
        committed = subprocess.check_output(["git", "-C", str(repo), "show", SOURCE + ":" + relative])
        assert sha256(committed) == expected, (relative, "source pin")
    assert re.search(r"^ENTRY = 10$", (repo / "tools/task0032/finite-window-demand.py").read_text(), re.M)
    with zipfile.ZipFile(archive) as z:
        for member, expected in ARTIFACT_HASHES.items():
            assert sha256(z.read(member)) == expected, member
        summary = json.loads(z.read("summary.json"))
        assert summary["sha"] == IMAGE_SOURCE and not summary["failures"]
        assert summary["targets"]["RF2000"]["elf_sha256"] == ARTIFACT_HASHES["RF2000/build/Repetier.ino.elf"]

    sys.path.insert(0, str(args.networkx_path.resolve()))
    spec = importlib.util.spec_from_file_location("independent_full_graph_review", p)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    arithmetic = partial_domain_checks(module)
    captured = {}

    def capture(frame, event, value):
        if event == "return" and frame.f_code is module.main.__code__:
            for name in ("graph", "root", "ins", "module", "weighted_edges", "order", "transfer",
                         "sample_addresses", "returns", "base_final", "refined_final"):
                captured[name] = frame.f_locals[name]

    old_argv = sys.argv[:]
    old_profile = sys.getprofile()
    with tempfile.TemporaryDirectory(prefix="rfx000-readonly-review-") as tmp:
        sys.argv = [str(p), "--repo", str(repo), "--archive", str(archive), "--board", "RF2000",
                    "--output", str(Path(tmp) / "result.json"),
                    "--networkx-path", str(args.networkx_path.resolve())]
        sys.setprofile(capture)
        try:
            module.main()
        finally:
            sys.setprofile(old_profile)
            sys.argv = old_argv
        result = json.loads((Path(tmp) / "result.json").read_text())

    # Original independent set-domain, BFS and backwards-DP core follows.
    graph = captured["graph"]
    root = captured["root"]
    ins = captured["ins"]
    cost = captured["module"].cost
    transfer = captured["transfer"]
    addresses = captured["sample_addresses"]
    returns = captured["returns"]
    mask = 0x69
    patterns = tuple(v for v in range(256) if not v & ~mask)

    def domain(value):
        if value == -1:
            return None
        known, bits = value >> 8, value & 255
        return frozenset(x for x in patterns if x & known == bits)

    def shadow_domain(shadow):
        return tuple(domain(value) for value in shadow)

    def inside(state):
        return any(r in state[1] for r in returns)

    def oracle(shadow, source, target):
        if not inside(source):
            return tuple([frozenset(patterns)] * len(addresses) + [None]) if inside(target) else ()
        values = list(shadow)
        active = values[-1]
        pc = source[0]
        width, op, arg = ins[pc]
        operands = tuple(a.strip().lower() for a in arg.split(";")[0].split(","))
        if op in ("sbrc", "sbrs") and operands[0] == "r24" and active is not None:
            required = (target[0] != pc + width) == (op == "sbrs")
            active = frozenset(v for v in active if bool(v & (1 << int(operands[1], 0))) == required)
            if not active:
                return None
        elif op == "lds" and operands[0] == "r24":
            address = int(operands[1], 0)
            active = values[addresses.index(address)] if address in addresses else None
        elif op in ("andi", "ori") and operands[0] == "r24" and active is not None:
            immediate = int(operands[1], 0)
            active = frozenset((v & immediate if op == "andi" else v | immediate) & mask for v in active)
        elif op == "sts" and int(operands[0], 0) in addresses:
            assert operands[1] == "r24" and active is not None
            values[addresses.index(int(operands[0], 0))] = active
        elif operands and operands[0] == "r24" and (op in captured["module"].WRITES or op in
                                                    ("mov", "movw", "pop", "adiw", "sbiw", "lpm", "elpm")):
            active = None
        values[-1] = active
        return tuple(values) if inside(target) else ()

    start = (root, ())
    todo = deque([start])
    seen = {start}
    adjacency = {}
    pruned = attempts = 0
    while todo:
        state, shadow = todo.popleft()
        edges = []
        for successor in graph.successors(state):
            attempts += 1
            got = transfer(shadow, state, successor)
            wanted = oracle(shadow_domain(shadow), state, successor)
            assert (None if got is None else shadow_domain(got)) == wanted, (
                hex(state[0]), shadow, successor[0], got, wanted)
            if got is None:
                pruned += 1
                continue
            next_node = (successor, got)
            edges.append((next_node, (cost(ins[state[0]][1]), captured["weighted_edges"][state, successor])))
            if next_node not in seen:
                seen.add(next_node)
                todo.append(next_node)
        adjacency[(state, shadow)] = edges
    positions = {state: i for i, state in enumerate(captured["order"])}
    distance = {}
    for node in sorted(seen, key=lambda n: positions[n[0]], reverse=True):
        edges = adjacency[node]
        if not edges:
            assert not graph.out_degree(node[0]) and ins[node[0][0]][1] == "reti"
            distance[node] = (5, 5)
        else:
            assert all(successor in distance for successor, charge in edges)
            distance[node] = tuple(max(charge[i] + distance[successor][i]
                                       for successor, charge in edges) for i in (0, 1))
    assert distance[start] == captured["refined_final"] == (1375, 1221)
    assert len(seen) == 84581 and attempts == 98494 and pruned == 2418
    assert captured["base_final"] == (1391, 1253)
    assert sha256(p.read_bytes()) == ANALYSIS_SHA256
    assert sha256(archive.read_bytes()) == ARCHIVE_SHA256
    for relative, expected in SOURCE_HASHES.items():
        assert sha256((repo / relative).read_bytes()) == expected, (relative, "changed during calculation")

    import networkx
    python_binary = Path(sys.executable).resolve()
    report = {
        "status": "PASS",
        "scope": "Independent sample-domain and path-aggregation review of one pinned conditional PWM body graph",
        "reproduction": "Newly saved and actually rerun reproduction of the preceding temporary review; wrappers and provenance added, calculation core retained",
        "workflowRunNumber": 1821,
        "board": "RF2000",
        "candidateSourceSha": SOURCE,
        "observedRepoHeadAtStart": head,
        "imageSourceSha": IMAGE_SOURCE,
        "repo": str(repo),
        "archive": str(archive),
        "archiveSha256": ARCHIVE_SHA256,
        "artifactMemberSha256": ARTIFACT_HASHES,
        "analysisScript": str(p),
        "analysisScriptSha256": ANALYSIS_SHA256,
        "sourceFileSha256": SOURCE_HASHES,
        "sourceFilesCheckedAgainstCandidateCommit": True,
        "driver": str(Path(__file__).resolve()),
        "driverSha256": sha256(Path(__file__).read_bytes()),
        "pythonInterpreter": {"version": platform.python_version(), "executable": str(python_binary),
                              "executableSha256": sha256(python_binary.read_bytes())},
        "networkx": {"version": networkx.__version__, "module": networkx.__file__,
                     "moduleSha256": sha256(Path(networkx.__file__).read_bytes())},
        "avrInstructionInterpreterExecuted": False,
        "partialBitDomainChecks": arithmetic,
        "results": {
            "concretizationOracleEdgesChecked": attempts,
            "inconsistentEdges": pruned,
            "independentBfsProductStates": len(seen),
            "admittedProductEdges": sum(len(v) for v in adjacency.values()),
            "originalGraphMaxima": {"upperCostBodyCycles": captured["base_final"][0],
                                    "edgeCostBodyCycles": captured["base_final"][1]},
            "backwardDpMaxima": {"upperCostBodyCycles": distance[start][0],
                                 "edgeCostBodyCycles": distance[start][1]},
            "forwardAndBackwardMaximaAgree": True,
        },
        "timer3WrapPrerequisite": result["timer3WrapPrerequisite"],
        "snapshotScope": result["scope"],
        "premises": result["premises"],
        "independenceAndLimits": [
            "The base control-flow graph, inherited register/stack/Timer3/private-scalar semantics and instruction costs come from the pinned analyzer and analysis script.",
            "The separate oracle represents sample facts as sets of concrete four-bit patterns, independently checking every attempted reachable product transition and every rejection.",
            "Product reachability uses a fresh breadth-first traversal. Maximum costs use a backwards dynamic program, independently of the checked script's forward max-merge.",
            "Scope entry resets facts to unknown; scope return forgets them. The unique snapshot return address, valid object/stack accesses and absence of an asynchronous writer remain explicit prerequisites.",
            "All 81 partial four-bit abstractions are checked for every 8-bit AND/OR immediate and every tracked-bit constraint. Untracked sample bits remain unconstrained.",
            "This is not an independent AVR decoder, hardware experiment, complete GPIO/ADC/timer chronology or global interrupt-service proof."
        ],
        "costAccounting": {
            "irqLedgerEntryAllowanceCycles": 10,
            "entrySource": "tools/task0032/finite-window-demand.py: ENTRY = 10",
            "correction": "For later composition use body/prefix + ENTRY10; +5 alone omits vector/ledger allowance.",
            "bodyIncludesTerminalReti": True,
            "bodyIncludesVectorEntryOrResumedForegroundInstruction": False,
        },
        "releaseProof": False,
        "globalPwmWcetProof": False,
        "uartNoLossProof": False,
        "overflowForegroundAdmissionProof": False,
        "heaterOrHardwareSafetyQualification": False,
        "repositoryWritesPerformed": False,
        "reproductionArgv": ["python3", "-B", str(Path(__file__).resolve()), "--repo", str(repo),
                             "--archive", str(archive), "--analysis-script", str(p),
                             "--networkx-path", str(args.networkx_path.resolve()), "--output", str(output)],
    }
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "output": str(output), "results": report["results"],
                      "partialBitDomainChecks": arithmetic, "driverSha256": report["driverSha256"],
                      "reportSha256": sha256(output.read_bytes())}, indent=2))


if __name__ == "__main__":
    main()
