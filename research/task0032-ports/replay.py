"""Finite RF2000 single-tool diagnostics for the shared 9e6e2d97 image.

Run one case per process. Only file copies of the old observers are specialized.
The AVR program, firmware state transitions and CPU clock stay under test.
"""

import argparse
import ack_phase
import packet_phase
import low_supply
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

D = Path(__file__).resolve().parent
TOOLS = D.parents[1] / "tools"
FIRMWARE = "9e6e2d97873ee6af36b05377f2df4c624b55a80f"
QUALIFICATION = "ce532c78757fd675aa8905cb166600bee2ee52e3"
INSTRUMENTS = "0e71ea8a15103c89ce9c47b9260db9541e0947a2"
BOARD = "RF2000-X44"
ELF = "4d9df1aa1ee7299bbb3ae03a7d720a0e7e2b521ce3cb51d8ba35f0f36a251cdb"
HEX = "019d8209c40f0d118cc66a8f6a85e8781f331b3efb776eb8a3e89dbe84df7205"
LISTING_BODY = "1d1a51dbe4e9dc1c1b12edd7af6a83874c4bec476c708b8ae2b1172a2679a1d3"
SPEEDS = {
    "100": ("v2-100", 6000),
    "99": ("v2-100", 5940),
    "98": ("v2-100", 5880),
    "90": ("v2-100", 5400),
    "45": ("v2-75", 2700),
}
# First byte after 32 complete warm commands. Times are CPU clocks.
# Values come from the exhaustive first-read frontier, never a firmware hook.
CRITICAL = {
    "X19": {100: (5373629, 44), 99: (2883371, 109), 98: (4587485, 199)},
    "X44": {100: (5373628, 44), 99: (2883350, 109), 98: (4587491, 199)},
}


def inventory(current, harness, archive, want, output, source):
    for path, commit in ((current, source), (harness, INSTRUMENTS)):
        assert (
            subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip()
            == commit
        )
        assert not subprocess.check_output(
            ["git", "status", "--porcelain", "--", "tools", "Repetier", "research"], cwd=path
        )
    with archive.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == want
    with ZipFile(archive) as z:
        info = json.loads(z.read("summary.json"))
        assert info["sha"] == source and not info["failures"]
        assert len(set(z.namelist())) == len(z.namelist())
        for member, digest in [
            ("build/Repetier.ino.elf", ELF),
            ("build/Repetier.ino.hex", HEX),
        ]:
            assert hashlib.sha256(z.read(BOARD + "/" + member)).hexdigest() == digest
        listing = z.read(BOARD + "/disassembly.txt")
        blank, location, body = listing.split(b"\n", 2)
        assert not blank and re.fullmatch(
            rb"/tmp/rfx000-p0-[a-z0-9_]{8}/RF2000-X44/build/Repetier\.ino\.elf:     file format elf32-avr",
            location,
        )
        assert hashlib.sha256(body).hexdigest() == LISTING_BODY
        for member in z.namelist():
            if member in (
                "summary.json",
                "task0032/irq-cpu.json",
                "task0032/linked-transport.json",
            ) or member.startswith(("RF1000/", "RF2000/", "RF2000v2/", BOARD + "/")):
                assert not Path(member).is_absolute() and ".." not in Path(member).parts
                z.extract(member, output)
        irq = json.loads(z.read("task0032/irq-cpu.json"))
        tr = json.loads(z.read("task0032/linked-transport.json"))
        assert tr["boards"][BOARD]["disassembly_sha256"] == hashlib.sha256(listing).hexdigest()
        assert irq["testedMerge"] == tr["candidate_sha"] == source
        assert (
            tr["boards"][BOARD]["elf_sha256"]
            == irq["boards"][BOARD]["17"]["conditionalOwnCpuBudget"]["elfSha256"]
            == ELF
        )
    output.with_suffix(".zip").symlink_to(archive)


def add_fixture(loader, current, setting, source, policy=None, packet=None, delay=None, poll=None, stall=0, refill=None):
    edit = loader["edit"]

    def prepare(root, harness, archive):
        tools = root / "tools"
        shutil.copytree(harness / "tools", tools)
        (root / "research").symlink_to(harness / "research")
        (root / "Repetier").symlink_to(current / "Repetier")
        for part in ("", "task0032", "task0032-point5", "task0032-planner", "task0034"):
            sys.path.insert(0, str(tools / part))
        # Keep the older motion instrumentation and exact G1 oracle. Bring in
        # the reviewed foreground pin ownership from the shared image.
        per = tools / "task0032/peripheral_fixture.py"
        shutil.copyfile(current / "tools/task0032" / per.name, per)
        edit(
            per,
            "        self.accessory = accessory",
            f"        accessory = {setting!r} if powered_heater else None\n        self.accessory = accessory",
        )
        fg = tools / "task0032/foreground_fixture.py"
        edit(
            fg,
            """        if c.img.board == 'RF2000-X44':
            assert cooler_names == [ram_symbol(c.img,'hotend0CoolerDuty')]
        else:
            assert not cooler_names, cooler_names
        coolers=[c.symget(name) for name in cooler_names]
        assert all(duty == 255 for duty in coolers)""",
            """        assert not cooler_names, cooler_names
        coolers=[]""",
        )
        edit(
            tools / "task0032-wire-work.py",
            "8bbb55ed6b1e0de7de58c66327dcf148246fd87b327bb3be8fcc40c6950b9e5f",
            ELF,
        )
        feed = tools / "task0032-feed-margin.py"
        edit(feed, "59885aba669f4b4db54c445fd3282ee34936eda3", source)
        edit(
            feed,
            "603e8777ccf658782f001115544146e39b1a86b62dc7db5257ced113befa94e8",
            loader["digest"](archive),
        )
        edit(
            feed,
            "            assert bytes.fromhex(row['actualCommands']['inputHex'])==frames(mode,feed)",
            f"""            assert row['actualPeripherals']['accessory']['setting']=={setting!r}
            assert bytes.fromhex(row['actualCommands']['inputHex'])==frames(mode,feed)""",
        )
        if policy is not None:
            ack_phase.install(tools, edit, policy, poll)
        if packet is not None:
            packet_phase.install(tools, edit, packet, delay, stall)
        if refill:
            low_supply.install(loader, tools, edit, refill, setting.split()[0])
        return tools

    loader["PAIR"]["BASE"] = source
    loader["PAIR"]["EXPECTED"][BOARD] = HEX
    loader["specialize"] = prepare
    loader["replay"].__globals__["specialize"] = prepare


def resume(a, ev, setting):
    # Reuse the complete old checks for each burst including heat, credit,
    # publication, final drain, motion and both TX orders on a tie.
    src = TOOLS / "task0032-single-resume.py"
    s = src.read_text()

    def replace(first, after, new):
        nonlocal s
        start = s.index(first)
        s = s[:start] + new + s[s.index(after, start) :]

    replace(
        "    if at == 8388554:",
        "    with TemporaryDirectory()",
        """    assert count in (32,34) and not at and not restart
    at,reserve=critical
    if count==32: at=0
    burst=count==34
""",
    )
    replace(
        "                if feed10 != 100:\n                    assert (result",
        "                return result\n            return lf.replay_store_orders(prefix)",
        """                assert (result['complete'],result['slack'])==critical and result['slack']>0
                print('FIRST',feed10,result,flush=True)
""",
    )
    s = s.replace("resume_at=33 if at==8388554 or feed10!=100 else 34", "resume_at=33")
    replace(
        "                return (stats['fifoSlack']",
        "        observed=[]",
        """                assert rx[-36]['readComplete']==at+1280-reserve
                assert row['actualPeripherals']['accessory']['setting']==setting
                edges=[(v['cycle'], v['generation']) for v in p['physicalXYZEdges'] if v['value'] and v['axis']=='X' and v['generation']>0]
                profiles=[(x['generation'],x['deltaSigned'],x['maximumRate'],x['leadGain']) for x in p['activations'] if x['generation']>0]
                periods=[(x['generation'],x['period']) for x in row['armedPrimaryPeriods'] if x['generation']>0]
                debt=runpy.run_path(str(D/'task0032-single-debt.py'))
                # Same 4225-clock service bound, including the EEPROM allowance.
                assert debt['RESPONSE']['RF2000-Single']==4225
                d=debt['trace']('RF2000-Single',profiles,periods,edges,e)
                print('BURST',feed10,at,stats['fifoSlack'],stats['ovfAck'],stats['pwmRearm'],d,flush=True)
                return
""",
    )
    env = dict(
        __file__=str(src),
        __name__="resume",
        setting=setting,
        critical=CRITICAL[a.port][int(a.speed)],
    )
    exec(compile(s, str(src), "exec"), env)
    add_fixture(env["loader"], a.current, setting, a.source)
    env["run"](a.harness, ev, BOARD, 32 if a.case == "prefix" else 34, 0, 0, feed10=int(a.speed))


def main():
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("current", type=lambda x: Path(x).resolve())
    p.add_argument("harness", type=lambda x: Path(x).resolve())
    p.add_argument("archive", type=lambda x: Path(x).resolve())
    p.add_argument("digest")
    p.add_argument(
        "case",
        choices=(
            "timing",
            "intervals",
            "domain",
            "stream",
            "prefix",
            "burst",
            "gap",
            "bad",
            "stale",
            "idle",
            "stop",
            "fe",
        ),
    )
    p.add_argument("--port", choices=("X19", "X44"), default="X19")
    p.add_argument("--speed", default="100")
    p.add_argument("--ack", choices=ack_phase.POLICIES)
    p.add_argument("--packet", type=int, choices=range(5, 256), metavar="INDEX")
    p.add_argument("--delay", type=int, choices=range(640), metavar="CLOCKS")
    p.add_argument("--poll", type=int, help="one extra host poll in the batch model")
    p.add_argument("--stall", type=int, default=0, help="additional clocks before the following packet")
    p.add_argument("--refill", choices=(*low_supply.CASES, "window", "guard", "uart"), help="fixed 98 mm/s replenishment case")
    p.add_argument("--single", action="store_true", help="limit intervals or domain to RF2000-X44")
    a = p.parse_args()
    if a.single and a.case not in ("intervals", "domain"):
        p.error("--single requires intervals or domain")
    if a.refill:
        if (a.case != "stream" or a.speed != "98" or a.ack or a.packet is not None
                or a.delay is not None or a.poll is not None or a.stall):
            p.error("--refill requires stream --speed 98 and sets all host options")
        a.packet, a.poll, _ = low_supply.PORTS[a.port]
        a.ack, a.delay = "batch", 316
    if a.stall and (a.stall < 0 or a.delay is None or a.packet is None or a.packet == 255):
        p.error("--stall requires a positive delay before a successor and a full packet run")
    if a.poll is not None and (a.ack != "batch" or a.poll < 1):
        p.error("--poll requires batch and a positive clock")
    if a.delay is not None and a.packet is None:
        p.error("--delay requires --packet")
    if a.packet is not None and (a.case != "stream" or not a.ack):
        p.error("--packet requires stream and --ack")
    if a.ack is not None and a.case != "stream":
        p.error("--ack requires stream")
    setting = "X19 On" if a.port == "X19" else "X44 Auto"
    with TemporaryDirectory() as work:
        ev = Path(work) / "evidence"
        a.source = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=a.current, text=True
        ).strip()
        assert a.source in (FIRMWARE, QUALIFICATION)
        inventory(a.current, a.harness, a.archive, a.digest, ev, a.source)
        print("INPUT", a.source, ELF, a.digest, a.case, setting, flush=True)
        if a.single:
            print("SCOPE RF2000-X44 only releaseProof=False", flush=True)
        if a.case in ("timing", "domain", "intervals"):
            if a.case != "timing" and a.source != QUALIFICATION:
                p.error(f"{a.case} requires the qualification checkout and ZIP")
            from timing import verify

            return verify(a, ev)
        if a.case in ("prefix", "burst"):
            return resume(a, ev, setting)
        loader = runpy.run_path(str(TOOLS / "task0032-single-replay.py"))
        add_fixture(loader, a.current, setting, a.source, a.ack, a.packet, a.delay, a.poll, a.stall, a.refill)
        if a.case == "stream":
            mode, feed = SPEEDS[a.speed]
            argv = ["replay", str(a.harness), str(ev), BOARD, mode, str(feed), "0"]
            with patch.object(sys, "argv", argv):
                try:
                    loader["replay"]()
                except packet_phase.Complete:
                    assert a.packet is not None and (a.delay is None or a.refill in ("window", "guard", "uart"))
                else:
                    assert a.packet is None or a.delay is not None
        else:
            from recovery import run

            run(a, ev, loader, setting)


if __name__ == "__main__":
    main()
