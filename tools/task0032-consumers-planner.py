"""Task0032 H4. Find reasons to retain candidate fixtures on the chosen firmware tree.

Use git-tracked inputs only. Never import or execute the candidates. A hit can
be a comment or a pinned copy from another tree. A miss cannot exclude a
generated name, an external ref or an independent assertion worth preserving.
"""
import ast
from collections import defaultdict
from hashlib import sha1, sha256
from zipfile import ZipFile
from pathlib import Path
import re
import subprocess
import sys

MAIN = '6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880'
TASK = 'tools/task0032/'
WORK = '.github/workflows/'
SIM = WORK+'task0032-simulation.yml'
CAN = WORK+'firmware-check.yml'
NATIVE = WORK+'task0039-native.yml'
BASE = 'tools/task0003-baseline.py'
STEP = 'research/task0032-step-output/'
PUSH = {'archived-linked-costs', 'current-compare-phase-clock'}


def jobs(source):
    split = re.split(r'^  ([\w-]+):\s*$', source.split('\njobs:\n', 1)[1], flags=re.M)
    blocks = dict(zip(split[1::2], split[2::2]))
    assert len(blocks) == 48 and PUSH <= blocks.keys()
    def trigger(job, block):
        guard = re.findall(r'^    if: (.+)$', block, re.M)
        if job in PUSH:
            assert not guard or "github.event_name == 'push'" in guard[0]
            return 'push'
        cond, = guard
        if 'inputs.historical' in cond:
            assert "github.ref_name == 'task/Task0032-resend-preflight'" in cond
            return 'old-ref'
        if 'github.head_ref' in cond:
            return 'dispatch/PR' if 'workflow_dispatch' in cond else 'PR'
        assert cond == "github.event_name == 'workflow_dispatch'"
        return 'dispatch'
    groups = defaultdict(list)
    for job, block in blocks.items():
        groups[trigger(job, block)].append(block)
    counts = {key: len(rows) for key, rows in groups.items()}
    assert counts == {'push': 2, 'old-ref': 37, 'dispatch': 2, 'PR': 5, 'dispatch/PR': 2}
    print('Supplemental guards', counts)
    return {k: '\n'.join(v) for k, v in groups.items()}


def references(names, source, python=False):
    # Literal loads include runpy, importlib, fixture reads, C/C++ includes,
    # JS require and workflow command lines. Keep all ambiguous matches.
    tokens = set(re.findall(r'[\w.-]+\.(?:py|h|inc|cpp|cjs|js)\b', source))
    for base, tails in re.findall(r'([\w-]+)\{([\w.,-]+)\}', source):
        tokens.update(base + suffix for suffix in tails.split(','))
    if python:
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = [v.name for v in node.names]
                if isinstance(node, ast.ImportFrom) and node.module:
                    mods.append(node.module)
                tokens.update(t.rsplit('.', 1)[-1]+'.py' for t in mods)
    return {p for key in tokens for p in names.get(key, ())}


def reach(edges, roots):
    found, stack = set(), list(roots)
    while stack:
        p = stack.pop()
        if p not in found:
            found.add(p)
            stack.extend(edges.get(p, ()))
    return found


def controls():
    index = {'a.py': {'a.py'}, 'b.py': {'b.py'}, 'c.cpp': {'c.cpp'}, 'd.h': {'1/d.h', '2/d.h'}}
    assert references(index, 'from x.a import f\nrunpy.run_path("b.py")', True) == {'a.py', 'b.py'}
    assert references(index, 'non-a.py c{.cpp,.gif} "d.h"') == {'c.cpp', '1/d.h', '2/d.h'}
    assert reach({'a': ['b'], 'b': ['a']}, ['b']) == {'a','b'}


def build_inputs(root, canonical, native):
    # The canonical build copies the project headers into the sketch and
    # prepends a #line. The native compiler uses the project tree directly.
    aliases = ('PreparedDirectProfile.h', 'StopTailEnergy.h')
    for count, archive, digest in [
        (77, canonical, 'a7d6488d5dd2bdac00bffd73adefd21d5c228613525b31022f20a1b4dd65d400'),
        (51, native, 'f883b12283c7a83d2e4e6a93d20972f39a61fa66dd83712382adb342f207e184'),
    ]:
        assert sha256(Path(archive).read_bytes()).hexdigest() == digest
        with ZipFile(archive) as z:
            for board in ('RF1000','RF2000','RF2000v2','RF2000-X44'):
                deps = [f for f in z.namelist() if f.startswith(board+'/') and f.endswith('.d')]
                assert len(deps) == count
                rows = [r for f in deps for r in z.read(f).decode().splitlines()]
                assert not any(token in r for token in (TASK, 'research/task0032-', 'tools/task0033/', '/tests/') for r in rows)
                for name in aliases:
                    hits = [r for r in rows if name in r]
                    local = board+'/build/sketch/'+name
                    source = 'Repetier/'+name
                    expected = local if archive == canonical else source
                    assert len(hits) == 42 and all('/'+expected in r for r in hits)
                    if archive == canonical:
                        line, copy = z.read(local).split(b'\n', 1)
                        assert line.startswith(b'#line 1 ') and line.endswith(('/'+source+'"').encode())
                        assert copy == (root/source).read_bytes()
                print('project headers', archive, board, len(deps), 'dependency files')


def audit(root):
    def git(*args):
        return subprocess.check_output(['git', '-C', root, *args]).decode()
    assert git('rev-parse', 'HEAD').strip() == MAIN
    assert not git('status', '--porcelain', '--untracked-files=no')
    paths = set(git('ls-files', '-z').split('\0')) - {''}
    files = {p for p in paths if p.startswith(('tools/', 'tests/', 'research/', 'Repetier/'))
             and Path(p).suffix in {'.py','.cpp','.inc','.h','.cjs','.js','.ino','.c'}}
    files.update({CAN, NATIVE, SIM, 'Repetier/CMakeLists.txt', 'Repetier/configure'})
    sources = {p: (root/p).read_text(errors='replace') for p in files}
    tests = {p for p in files if re.fullmatch('tests/[^/]+[.]py', p)}
    task = {p for p in files if p.startswith(TASK)}
    wait = TASK+'queued_e_wait.py'
    assert len(task) == 213 and len(tests) == 253 and wait in task
    assert git('rev-parse', 'HEAD:'+wait).strip() == 'd8d10f66db317f9bd8b928c2f6d3ea04529ef69f'
    assert 'tests/task0032-axis-envelope.py' in tests
    assert '(ROOT / "tests").glob("*.py")' in sources[BASE]
    all_jobs = jobs(sources[SIM])
    idx = defaultdict(set)
    for p in files:
        idx[Path(p).name].add(p)
    edges = {}
    for p, s in sources.items():
        if p == SIM:
            continue
        try:
            edges[p] = references(idx, s, p.endswith('.py')) - {p}
        except SyntaxError as exc:
            print('unresolved import grammar, literal references only', p, exc)
            edges[p] = references(idx, s) - {p}
    edges[BASE].update(tests | {'tests/machine-inactivity.cpp','tests/z-offset.cpp'})
    edges.update({k: references(idx, body) for k, body in all_jobs.items()})
    chains = [
        [CAN, TASK+'advance-debt-linked.py', wait],
        [CAN, BASE, 'tests/task0032-long-wait.py'],
        [CAN, BASE, 'tests/task0032-axis-envelope.py'],
        [CAN, TASK+'current-ramp-linked.py', TASK+'current-direct-energy-linked.py',
         TASK+'current-stop-tail-linked.py', STEP+'linked_timer1.py', 'tools/avr-motion-diagnostics/linked_motion.py'],
        [CAN, TASK+'current-transport-linked.py', 'tools/task0033/isr-candidates.py'],
        [CAN, TASK+'linked-decimal32.py', 'tools/task0039-ascii-candidates.py'],
        [CAN, TASK+'current-direct-energy-replay.py', TASK+'current-stop-tail-replay.cpp'],
        [CAN, TASK+'current-direct-energy-replay.py', TASK+'current-direct-energy-cases.inc'],
        ['push', TASK+'compare-phase-clock-replay.cpp', TASK+'compare-phase-clock.h'],
        ['push', TASK+'linked-cost-sweep.cjs', TASK+'transport-handoff.cjs'],
    ]
    for chain in chains:
        for u, v in zip(chain, chain[1:]):
            assert v in edges[u], (u, v)
        print('retain', ' -> '.join(chain))
    for reader, fixture in [
        (STEP+'linked_timer1.py', 'tools/avr-motion-diagnostics/linked_motion.py'),
        (TASK+'linked-cost-sweep.cjs', 'research/task0032-planner-queue/REPORT.md'),
        (TASK+'linked-cost-sweep.cjs', STEP+'linked-baseline-summary.json'),
        (TASK+'transport-handoff.cjs', 'tools/task0033/transport-contract-results.json'),
    ]:
        data = (root/fixture).read_bytes()
        digest = sha1(('blob %d\0' % len(data)).encode() + data).hexdigest()
        assert fixture in paths and fixture in sources[reader] and digest in sources[reader]
        print('retain pinned', fixture, digest)
    # Bare firmware includes resolve to their local headers. Report aliases
    # separately so shared names cannot be mistaken for production linkage.
    aliases = sorted(p for p in task if 'Repetier/'+Path(p).name in paths)
    print('local firmware namesakes', aliases)
    production = {p for p in files if p.startswith('Repetier/')}
    assert not any(TASK in sources[p] for p in production)
    print('production sources and build scripts without literal task path', len(production))
    regular = reach(edges, {CAN, NATIVE, 'push'})
    gated = reach(edges, set(all_jobs)-{'push'})
    groups = defaultdict(list)
    for p in sorted(task):
        cls = ('both' if p in gated else 'regular') if p in regular else ('gated' if p in gated else 'unresolved')
        groups[cls].append(Path(p).name)
    print('static reach, not execution or removal authority', {k:len(v) for k,v in groups.items()})
    for k, group in sorted(groups.items()):
        print(k, ' '.join(group))
    assert 'tools/task0032/*.cjs' in all_jobs['push']
    print('also hashed by push, including scripts with no import', sum(p.endswith('.cjs') for p in task))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    controls()
    root = Path(sys.argv[1])
    audit(root)
    if len(sys.argv) > 2:
        build_inputs(root, *sys.argv[2:])
