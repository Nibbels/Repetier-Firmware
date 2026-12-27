"""Timer0 windows with three verified Timer1 entry opportunities, Solo only.

The observer checkout supplies the original, source-pinned lemmas. Each
whole capacity retry now consumes at least four nested returns while a
lower priority flag remains pending. Keep the legacy RX phase calculation
as a separate, deliberately conservative upper envelope.
"""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

import adc_phase
import intervals
import joint_dated
import replay
import timing

BOARD = "RF2000-X44"
SHA = "92c853c816a87ebafe1fb12def40e025cdf3eb31"
OBSERVER = {
    "timer-waits": "a479e4c3ddfbbff2f4928ec0b72b20a5bf17fe6f4d9d43984c4f74480495a81f",
    "wait-edges": "77c8c185a1d29ee6766cf18259ca3bc56f7b2e39b33481c4573d1306b682b41b",
}


def observer(path, name):
    """Update only the predicted number of openings and E-tail own cost.

    All counts below are recomputed by the observer from the linked
    graph. A declaration of a different opening count must fail.
    """
    assert hashlib.sha256(path.read_bytes()).hexdigest() == OBSERVER[name]
    source = path.read_text()
    if name == "timer-waits":
        checks = [("t[3][:2] == [None, None] and t[3][2]", "t[3][:4] == [None]*4 and t[3][4]")]
        for tag in ("front", "empty"):
            checks.append((f"{tag}[3][:8] == [None]*8 and {tag}[3][8]",
                           f"{tag}[3][:10] == [None]*10 and {tag}[3][10]"))
    else:
        checks = [("body == 473 and opens == {1000: 1, 1280: 26}[poll]",
                   "body == 475 and opens == 28 and poll == 1280")]
    for before, after in checks:
        assert source.count(before) == 1
        source = source.replace(before, after)
    scope = dict(__file__=str(path), __name__="timer_observer")
    exec(compile(source, str(path), "exec"), scope)
    return scope


def conservative(pre, resume, tail, quiet):
    """Bound each k-th opportunity for the older conditional RX curves.

    Compare entry and FIRST-resume prefixes pointwise. Only charge MORE
    time at the same ordinal. Do not ignore a nested service or assume
    that a later arrival experiences the same sequence of RX choices.
    Never subtract two prefixes to bound arbitrary internal pieces. The
    active third-to-fourth spacing is now 175 clocks, previously two.
    """
    def upper(actual, ceiling):
        assert all(x <= y for x, y in zip(actual, ceiling, strict=True))
        return ceiling

    def both(pair, before):
        return upper(pair[0], before), upper(pair[1], [t - before[0] for t in before])

    assert pre == [172, 173, 174, 349, 432, 434, 436] and tail[1:] == (215, 501)
    print("MEASURED_GATES", pre, resume, quiet, flush=True)
    return (*both((pre[:6], resume[:6]), [172, 347, 430, 432, 434, 436]), tail,
            (both(quiet[0], [145, 208, 210, 370, 372, 373, 374]),
             both(quiet[1], [172, 235, 237, 397, 399, 400, 401]),
             both(quiet[2], [172, 235, 237, 857, 859, 860, 861])))


def relocated(shift=0):
    # The complete graph and both CPSE arms are checked by adc_phase.
    # These are the reviewed addresses from the actual Solo binary.
    sites = dict(X44_EXCLUDED=(35282, 35858, 35876, 35888, 35910, 36000, 36082, 36184,
                              36620, 36632, 36646, 36656, 36670, 36684, 36698, 36708,
                              36728, 36740, 36752, 36764, 36782, 36842, 36848, 37024, 37036),
                X44_OFF_EDGE=(36134, 36152))
    return {k: tuple(pc + shift for pc in values) for k, values in sites.items()}


def verify(current, harness, archive, digest, *, sha=SHA, elf=joint_dated.ELF,
           hex_sha=joint_dated.PINS["build/Repetier.ino.hex"], shift=0, price=timing.price):
    for path, expected in ((current, sha), (harness, replay.INSTRUMENTS)):
        assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip() == expected
        assert not subprocess.check_output(["git", "status", "--porcelain", "--",
                                            "tools", "Repetier", "research"], cwd=path)
    with archive.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == digest
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        info = json.loads(z.read("summary.json"))
        assert info["sha"] == sha and not info["failures"]
        assert info["build_profile"] == "standard-recovery"
        assert hashlib.sha256(z.read(BOARD+"/build/Repetier.ino.elf")).hexdigest() == elf
        assert hashlib.sha256(z.read(BOARD+"/build/Repetier.ino.hex")).hexdigest() == hex_sha
        assert json.loads(z.read("task0032/irq-cpu.json"))["testedMerge"] == sha
        cfg = current / "tools/task0034"
        for path in (cfg, current / "tools/task0032", harness / "tools/task0032-point5",
                     harness / "tools/task0032-planner"):
            sys.path.insert(0, str(path))
        import advance_service as advance

        def tool(name):
            return runpy.run_path(str(cfg / (name + ".py")))

        irq = tool("irq-mask-cfg")
        with patch.multiple(adc_phase, **relocated(shift)):
            verify_board(z, harness, irq, tool("contextual-stack-diagnostic"),
                         tool("foreground-irq-masks"), advance, shift, price)


def verify_board(z, harness, irq, ctx, mask, advance, shift=0, price=timing.price):
    assert (advance.DIRECTION_DELAY, advance.CHUNK, advance.PRESCALE) == (40, 254, 64)
    assert advance.phase_replay()["earliestFlagAfterCounterReadCycles"] == 129
    windows = {}
    q, m, response = price(z, BOARD, irq, ctx, mask, advance, windows=windows)
    assert response == 4225
    assert q["17"]["pendingAdvanceGate"]["gateEntry"] == hex(0x955c + shift)
    bounds = intervals.verify(z, harness / "tools", BOARD, irq, q, m, advance, response,
                              windows, triple=True)
    print("INTERVALS", BOARD, "18..254", bounds[0], "255..max", bounds[1],
          "releaseProof=False", flush=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit("Supply firmware, observer, archive, SHA-256")
    verify(*(Path(p).resolve() for p in sys.argv[1:4]), sys.argv[4])
