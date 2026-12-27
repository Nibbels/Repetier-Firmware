"""Measure runtime module edges in selected host replays of the pinned tree.

This test uses trusted sources, Python 3.11+, Linux and the ordinary test
dependencies. It tracks Python code execution from this checkout. C++ inputs,
dynamic strings, data files and unexecuted branches are outside the scope.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

sys.dont_write_bytecode = True

HOOK = '''import json, os, sys

base = os.environ["TREE"] + os.sep
seen = set()

def project(filename):
    if filename.startswith(base) and filename.endswith(".py"):
        return filename[len(base):]
    return None

def note(event, args):
    if event != "exec":
        return
    target = project(args[0].co_filename)
    if not target:
        return
    frame = sys._getframe().f_back
    caller = None
    while frame and caller is None:
        caller = project(frame.f_code.co_filename)
        frame = frame.f_back
    edge = (caller or "", target)
    if edge not in seen:
        seen.add(edge)
        with open(os.environ["RECORD"], "a") as out:
            out.write(json.dumps(edge) + chr(10))

sys.addaudithook(note)
'''


def source_pins(root):
    import solo_consumer_scope as scope
    paths, _ = scope.sources(root)
    assert len(paths) == 694

    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", *args], cwd=root, text=True).strip()

    assert git("rev-parse", "HEAD") == scope.base.SHA
    assert not git("status", "--porcelain")
    names = git("ls-files", "--", "tests", "research/task0043/first-model-command.py",
                "tools/task0034/renew-bound.py", "tools/task0034/recovery-link.py",
                "tools/task0034/verified-build.py").splitlines()
    extra = {p: (root/p).read_bytes() for p in sorted(set(names)-paths.keys())}
    digest = "".join(p+" "+sha256(data).hexdigest()+"\n" for p, data in extra.items())
    assert len(extra) == 158
    assert sha256(digest.encode()).hexdigest() == "697ea1788cd7afc9f19e9f86b5fc75f3f0a5c8a2fb9c30543d03197145d06555"
    return paths | extra


EXTRA = {"task0027-timer-wait", "communication-format", "task0039-input-gate",
         "task0039-arduino-inventory", "task0044-grid-publication"}
MATRIX = "e34a51e22226b655e8113152a4511b3a3e3573f2f4ea5559e395972b5ddce17c"


def stable(name, body):
    if name == "task0032-foreground":
        body, count = re.subn(rb'^  "elapsedSeconds": [0-9]+(?:\.[0-9]+)?,$',
                              b'  "elapsedSeconds": 0,', body, flags=re.MULTILINE)
        assert count == 1
    return body


def run(root, work, names, z):
    (work / "sitecustomize.py").write_text(HOOK)
    python = os.pathsep.join(filter(None, (str(work), os.environ.get("PYTHONPATH"))))
    env = dict(os.environ, PYTHONPATH=python, PYTHONDONTWRITEBYTECODE="1",
               TREE=str(root), TMPDIR=str(work), GIT_OPTIONAL_LOCKS="0")
    result = {}
    for name in sorted(names):
        entry = "tests/"+name+".py"
        record = work/(name+".jsonl")
        env["RECORD"] = str(record)
        text = subprocess.check_output([sys.executable, "-B", str(root/entry)], cwd=root, env=env)
        reference = z.read("host/"+name+".txt")
        assert text and stable(name, text) == stable(name, reference), name
        edges = sorted({tuple(json.loads(x)) for x in record.read_text().splitlines()})
        assert ("", entry) in edges
        result[entry] = edges
        print(name, len(edges), file=sys.stderr, flush=True)
    return result


def view(matrix):
    projects = {y for edges in matrix.values() for _, y in edges if y.startswith(("tools/", "research/"))}
    parents = {(x, y) for edges in matrix.values() for x, y in edges if x}
    other = [(entry, y) for entry, edges in matrix.items() for x, y in edges if not x and entry != y]
    return projects, parents, sorted(other)


def proof(matrix, files, modules):
    for entry, edges in matrix.items():
        assert entry in files and ("", entry) in edges
        assert all(y in files and (not x or x in files) for x, y in edges)
    test = "tests/task0032-"
    tool = "tools/task0032/"
    research = "research/task0032-step-output/linked_timer1.py"
    chains = [
        [test+"parallel-replays.py", tool+"advance-debt-linked.py",
         tool+"current-direct-energy-linked.py", tool+"current-stop-tail-linked.py", research],
        [test+"foreground.py", research],
        [test+"g1-multistep-timer.py", test+"g1-timer-commit.py", test+"g1-energy-witness.py"],
        [test+"g1-multistep-timer.py", test+"g1-timer-commit.py", test+"g1-queue-witness.py"],
        [test+"mesh-calibration.py", "tests/bed-mesh.py"],
    ]
    for chain in chains:
        assert set(zip(chain, chain[1:])) <= set(matrix[chain[0]])
    sub = {name: edges for name, edges in matrix.items() if name.startswith(test)}
    tools, pairs, other = view(sub)
    all_tools, all_pairs, all_other = view(matrix)
    assert (len(sub), len(tools), len(pairs), len(other)) == (35, 48, 133, 3)
    assert (len(matrix), len(all_tools), len(all_pairs), len(all_other)) == (40, 53, 140, 4)
    baseline = {("tools/avr-motion-diagnostics/" if module == "linked_motion" else tool)+module+".py"
                for module in modules}
    assert len(baseline) == 31 and baseline <= tools
    encoded = json.dumps(matrix, sort_keys=True, separators=(",", ":")).encode()
    assert sha256(encoded).hexdigest() == MATRIX
    return dict(matrixSha256=MATRIX, hostTests=len(matrix), toolAndResearchFiles=len(all_tools),
                callerPairs=len(all_pairs), directTask0032Tests=len(sub),
                beyondImportSyntax=sorted(tools-baseline), furtherTools=sorted(all_tools-tools),
                codeChains=chains, otherEntries=all_other)


def controls(matrix, files, modules):
    # Independently remove every observed edge from these indirect paths.
    chains = proof(matrix, files, modules)["codeChains"]
    remove = {(c[0], e) for c in chains for e in zip(c, c[1:])}
    remove.add(("tests/task0027-timer-wait.py", ("", "tests/task0032-long-wait.py")))
    for name, edge in remove:
        assert edge in matrix[name]
        bad = {**matrix, name: [e for e in matrix[name] if e != edge]}
        try:
            proof(bad, files, modules)
        except AssertionError:
            continue
        raise AssertionError(("missing edge accepted", name, edge))
    return len(remove)


def main(root, archive):
    import solo_consumers as base
    files = source_pins(root)
    base.archive(archive, base.CI)
    names = {Path(p).stem for p in files if p.startswith("tests/task0032-") and p.endswith(".py")}
    assert len(names) == 35
    with ZipFile(archive) as z, tempfile.TemporaryDirectory() as work:
        imports = base.host(z, base.selected(root))["projectImportSyntax"]
        modules = set().union(*imports.values())
        matrix = run(root, Path(work).resolve(), names | EXTRA, z)
    result = proof(matrix, files, modules)
    result["rejectedEdges"] = controls(matrix, files, modules)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("Require the original 1b16d032 checkout and #2995 ZIP with assertions enabled")
    main(*[Path(arg).resolve() for arg in sys.argv[1:]])
