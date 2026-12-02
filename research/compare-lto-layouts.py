#!/usr/bin/env python3
"""Task-private, exact-source LTO layout research. Never a shipping build."""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, TOOLS / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


baseline = load("research_baseline", "task0003-baseline.py")
recovery = load("research_recovery", "task0034/recovery-link.py")
timing = load("research_timing", "task0034/renew-bound.py")
verified = load("research_verified", "task0034/verified-build.py")


def metrics(stats):
    flash = stats["flash_bytes"]
    padding = stats["recovery_verification"]["padding_bytes"]
    return {
        "flash": flash,
        "program_flash": flash - padding,
        "padding": padding,
        "boot_margin": recovery.BOOT_START - flash,
        "sram": stats["global_sram_bytes"],
        "elf_sha256": stats["elf_sha256"],
        "map_sha256": stats["map_sha256"],
        "partitions_requested": stats.get("recovery_layout_retry", {}).get("lto_partitions_requested"),
    }


def copy_evidence(src, dest, image=False):
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("commands.txt", "compile.txt", "avr-gcc-version.txt",
                 "properties-with-linker.txt", "avr6-recovery.x",
                 "sections.txt", "symbols.txt", "disassembly.txt",
                 "verification.json"):
        if (src / name).is_file():
            shutil.copy2(src / name, dest / name)
    build = src / "build"
    if (build / "firmware.map").is_file():
        shutil.copy2(build / "firmware.map", dest / "firmware.map")
    if image:
        (dest / "build").mkdir()
        for pattern in ("*.elf", "*.ino.hex", "firmware.map"):
            matches = list(build.glob(pattern))
            if len(matches) != 1:
                raise ValueError(f"{pattern}: expected exactly one verified output")
            shutil.copy2(matches[0], dest / "build" / matches[0].name)


def experiment(cli, board, count, out):
    label = "default-optimized" if count is None else str(count)
    directory = out / label
    directory.mkdir()
    result = {"partition_count_requested": count}
    definitions = baseline.TARGETS[board]
    with tempfile.TemporaryDirectory(prefix="rfx-lto-research-") as temp:
        probe = Path(temp) / "probe"
        final = Path(temp) / "final"
        probe.mkdir()
        final.mkdir()
        try:
            stats = baseline.build_target(
                probe, cli, board, definitions,
                linker_script_factory=lambda bin_dir, dest: recovery.make_script(
                    bin_dir, dest, probe=True),
                recovery_lto_partitions=count)
            probe_map = (probe / board / "build/firmware.map").read_text()
            try:
                layout = recovery.select_probe_layout(probe_map, stats["flash_bytes"])
            except recovery.NoProbeLayout as exc:
                result.update(status="no-layout", reason=str(exc),
                              probe_program_flash=stats["flash_bytes"])
                return result
            layout["lto_partitions_requested"] = count
            result["probe"] = layout

            def exact_build(out_dir, cli_, name, defs, experiment,
                            linker_script_factory):
                # build_verified catches CalledProcessError to run its
                # fallback search. This experiment must measure exactly
                # the requested flags and selected layout, never fallback.
                try:
                    return baseline.build_target(
                        out_dir, cli_, name, defs, experiment,
                        linker_script_factory=lambda bin_dir, dest: recovery.make_script(
                            bin_dir, dest,
                            fill_named_text=layout["fill_named_text"],
                            partitions=tuple(layout["partitions"])),
                        recovery_lto_partitions=count)
                except subprocess.CalledProcessError as exc:
                    raise ValueError("Exact candidate link failed") from exc

            stats, linked = verified.build_verified(
                SimpleNamespace(build_target=exact_build), recovery, timing,
                cli, final, board, definitions, True)
            stats["recovery_layout_retry"] = layout
            measured = metrics(stats)
            if measured["padding"] < 256 or measured["boot_margin"] < 256:
                raise ValueError(f"Recovery margin below 256 bytes: {measured}")
            # A change in live code size between sizing and final links
            # invalidates the probe attribution, even if the image fits.
            if measured["program_flash"] != layout["probe_used"]:
                raise ValueError(f"Sizing/final program size changed: {measured}")
            copy_evidence(linked, directory / "verified", image=True)
            result.update(status="recovery-verified", measure=measured,
                          recovery=stats["recovery_verification"],
                          renewal_bound=stats["renewal_bound"])
        except (OSError, ValueError, AssertionError, subprocess.CalledProcessError) as exc:
            result.update(status="failed", reason=str(exc))
        finally:
            copy_evidence(probe / board, directory / "probe")
            if result.get("status") == "failed":
                copy_evidence(final / board, directory / "failed-final")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--board", choices=baseline.TARGETS, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--reference-sha", required=True)
    parser.add_argument("--cli", default="arduino-cli")
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists() or out == ROOT or ROOT in out.parents:
        parser.error("output must be new and outside checkout")
    head = baseline.git("rev-parse", "HEAD")
    if baseline.git("status", "--porcelain", "--untracked-files=all"):
        parser.error("research requires clean checkout")
    # Refuse comparison across changed production inputs.
    if baseline.git("diff", "--name-only", args.reference_sha, head, "--",
                    "Repetier", "tools", "tests",
                    ".github/workflows/firmware-check.yml",
                    ".github/workflows/task0039-native.yml"):
        parser.error("reference build inputs differ from research checkout")
    reference = json.loads(args.reference.read_text())
    if (reference["sha"] != args.reference_sha or reference["failures"]
            or reference["build_profile"] != "standard-recovery"):
        parser.error("reference is not an exact successful standard build")
    standard = metrics(reference["targets"][args.board])
    out.mkdir(parents=True)
    report = {
        "sha": head,
        "reference_sha": args.reference_sha,
        "board": args.board,
        "standard": standard,
        "experiments": [],
        "scope": "Recovery/layout diagnosis only; not release or motion/IRQ/stack qualification",
    }
    for count in (None, 8, 16):
        result = experiment(args.cli, args.board, count, out)
        if "measure" in result:
            result["delta_from_standard"] = {
                k: result["measure"][k] - standard[k]
                for k in ("flash", "program_flash", "padding", "boot_margin", "sram")
            }
        report["experiments"].append(result)
        (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(result), flush=True)
    assert baseline.git("rev-parse", "HEAD") == head
    assert not baseline.git("status", "--porcelain", "--untracked-files=all")
    return any(r["status"] == "failed" for r in report["experiments"])


if __name__ == "__main__":
    sys.exit(main())
