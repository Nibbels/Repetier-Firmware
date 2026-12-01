"""One-shot retention of owner-selected exact push artifacts. No firmware changes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

ROOT = Path("task0032/2026-12-01/push-evidence")
REQUEST = json.loads(Path("requests/task0032-push-20261201.json").read_text())
BOARDS = {"RF1000", "RF2000", "RF2000v2", "RF2000-X44"}
REPO = os.environ["GITHUB_REPOSITORY"]
assert REPO == "Nibbels/Repetier-Firmware"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def gh(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"]))

def member_hashes(z):
    return {i.filename: sha(z.read(i)) for i in z.infolist() if not i.is_dir()}

def select(name):
    # Old sources are pinned in Git. Keep exact images/maps, linked dumps,
    # verification/provenance and all reports without duplicating build intermediates.
    return (name.endswith((".json", ".elf", ".map", ".hex", ".eep", ".bin"))
            or "/" not in name
            or name.rsplit("/", 1)[-1] in ("disassembly.txt", "symbols.txt", "symbols-by-size.txt",
                "sections.txt", "size.txt", "commands.txt", "properties.txt",
                "properties-with-linker.txt", "compile.txt", "dependency-files.txt",
                "avr6-recovery.x", "avr-g++-version.txt", "avr-gcc-version.txt",
                "avr-objdump-version.txt", "avr-nm-version.txt", "avr-size-version.txt"))

ROOT.mkdir(parents=True, exist_ok=False)
manifest = []
canonical = {}
pairs = {}
with tempfile.TemporaryDirectory() as tmp:
    for row in REQUEST:
        run = gh(f"actions/runs/{row['run']}")
        assert run["head_sha"] == row["sha"] and run["event"] == "push"
        assert run["conclusion"] == "success" and run["run_number"] == row["number"]
        a = gh(f"actions/artifacts/{row['artifact']}")
        assert a["workflow_run"]["id"] == row["run"] and not a["expired"]
        assert a["digest"] == "sha256:" + row["digest"]
        assert a["name"].endswith(row["sha"])
        original = Path(tmp) / "download.zip"
        with original.open("wb") as stream:
            subprocess.run(["gh", "api", f"repos/{REPO}/actions/artifacts/{row['artifact']}/zip"],
                           stdout=stream, check=True)
        assert sha(original.read_bytes()) == row["digest"]
        dst = ROOT / f"{row['kind']}-{row['number']}"
        dst.mkdir()
        with zipfile.ZipFile(original) as z:
            assert z.testzip() is None
            if row["kind"] in ("canonical", "native"):
                summary = json.loads(z.read("summary.json"))
                assert summary["sha"] == row["sha"] and not summary["failures"]
                assert set(summary["targets"]) == BOARDS
                for board, t in summary["targets"].items():
                    prefix = board + "/build/"
                    expected = {"Repetier.ino.elf":t["elf_sha256"],"firmware.map":t["map_sha256"],
                                **t["image_sha256"]}
                    for name, digest in expected.items():
                        assert sha(z.read(prefix + name)) == digest, (board,name)
                    assert json.loads(z.read(board + "/verification.json"))["status"] == "verified"
                if row["kind"] == "canonical":
                    canonical[row["sha"]] = row["digest"]
                else:
                    pair = json.loads(z.read("build-comparison.json"))
                    assert pair["testedMerge"] == row["sha"]
                    assert set(pair["boards"]) == BOARDS
                    assert all(b["allDifferencesResolved"] and b["arduinoCoreExtractedMembers"] == 0
                               for b in pair["boards"].values())
                    pairs[row["sha"]] = pair["arduinoSha256"]
            else:
                assert z.read("checkout-sha.txt").decode().strip() == row["sha"]
            names = [i.filename for i in z.infolist() if not i.is_dir()
                     and (row["original"] or select(i.filename))]
            hashes = {n:sha(z.read(n)) for n in names}
            if row["original"]:
                retained = dst / "original.zip"
                retained.write_bytes(original.read_bytes())
            else:
                retained = dst / "selected.zip"
                with zipfile.ZipFile(retained,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as out:
                    for n in names:
                        out.writestr(n,z.read(n))
        with zipfile.ZipFile(retained) as check:
            assert check.testzip() is None and member_hashes(check) == hashes
        if row["original"]:
            assert sha(retained.read_bytes()) == row["digest"]
        entry = dict(row, name=a["name"], retainedPath=str(retained),
                     retainedSha256=sha(retained.read_bytes()), memberSha256=hashes,
                     scope="development evidence; not release proof")
        manifest.append(entry)
        print(row["kind"],row["number"],entry["retainedSha256"],len(hashes),flush=True)
assert canonical == pairs
(ROOT/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
readme=Path("README.md")
with readme.open("a") as f:
    f.write("\n## Push checkpoints #1691–1693 / Native #127–129\n\n"
            "Exact tested integration SHAs, original artifact digests and retained member hashes: "
            "[push evidence manifest](task0032/2026-12-01/push-evidence/manifest.json). "
            "Latest #1693/#129 and Supplemental artifacts retained byte-for-byte; "
            "earlier canonical/native ZIPs are explicitly selected-member bundles, not original uploads. "
            "All original uploads, CRCs, image/ELF/map hashes and exact pair bindings verified before retention. "
            "Development evidence only; FLASH FORBIDDEN.\n")
