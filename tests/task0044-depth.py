"""Host-only depth experiment. No production capacity selector or layout claim."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]


def substitute(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def depth(n):
    with tempfile.TemporaryDirectory(prefix="rfx-depth-") as directory:
        tmp = Path(directory)
        (tmp/"research").symlink_to(root/"research")
        overrides = {
            "Repetier/MoveQueue.h": ("uint8_t capacity = 24;", f"uint8_t capacity = {n};"),
            "tests/pause-sense-offset.cpp": ("fixtureQueueCapacity = 24;", f"fixtureQueueCapacity = {n};"),
            "tests/task0044-grid.cpp": ('segments==21,"expect two protected slots and one blocked sentinel in a 24-slot queue"',
                                        f'segments=={n-3},"keep two protected slots and one blocked sentinel"'),
        }
        for folder in ("Repetier", "tests"):
            (tmp/folder).mkdir()
            for src in (root/folder).iterdir():
                name = str(src.relative_to(root))
                dst = tmp/name
                if name in overrides:
                    dst.write_text(substitute(src.read_text(), *overrides[name]))
                elif name == "tests/pause-sense-offset.py":
                    # Retain actual extraction, compilation and the G1 fixture.
                    # Other scenarios have separate 24-slot layout contracts.
                    runner = src.read_text()
                    start = '        for scenario in (\n            "park",'
                    assert runner.count(start) == 1
                    runner = runner[:runner.index(start)] + (
                        '        subprocess.run([str(executable), "queue-grid"], check=True, timeout=30)\n\n'
                        'main()\n')
                    dst.write_text(runner)
                elif name == "tests/task0044-grid.py":
                    dst.write_bytes(src.read_bytes())
                else:
                    dst.symlink_to(src)
        for script in ("task0044-grid", "pause-sense-offset"):
            out = subprocess.check_output([sys.executable, "-B", str(tmp/"tests"/(script+".py"))],
                                          cwd=tmp, text=True, timeout=90)
            if script == "task0044-grid":
                assert out.count("PASS X") == 12
                print(f"{n} slots, {(n-3)*(16+32+32+8)*3} brake cuts passed", flush=True)
            else:
                assert out.count("metric ") == 14*(1+2*13*4)+5 and out.count("depth ") == 1
                for line in out.splitlines():
                    if line.startswith(("depth ", "G1 stream ")):
                        print(line, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    for count in (24,32,40,48):
        depth(count)
