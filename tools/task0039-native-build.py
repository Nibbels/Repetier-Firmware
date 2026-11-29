#!/usr/bin/env python3
"""Build RFx000 with pinned AVR GCC, no Arduino source, headers or archives.

The optional environment used to provision the compiler is not a build input.
A separately supplied, hash-pinned bootloader HEX is replay data only: it is
never compiled or linked into the application.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
FIRMWARE = ROOT / "Repetier"
BOOT_SHA = "081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b"
CORE_PATH = re.compile(r"(?:[/\\](?:cores[/\\]arduino|variants[/\\][^/\\\s]+)[/\\]|core\.a\b|(?:^|[/\\])libraries[/\\])", re.I)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


baseline = load("rf_native_baseline", TOOLS / "task0003-baseline.py")
recovery = load("rf_native_recovery", TOOLS / "task0034/recovery-link.py")
timing = load("rf_native_renew_bound", TOOLS / "task0034/renew-bound.py")
verified = load("rf_native_verified", TOOLS / "task0034/verified-build.py")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def under(path, parent):
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def source_inventory():
    tracked = baseline.git("ls-files", "Repetier").splitlines()
    sources = [ROOT / p for p in tracked if Path(p).suffix in (".cpp", ".c", ".S")]
    assert sources and all(p.parent == FIRMWARE for p in sources), sources
    # The Arduino-generated translation unit is deliberately empty. Do not
    # silently omit future application code added there in a native build.
    sketch = (FIRMWARE / "Repetier.ino").read_text()
    assert not re.sub(r"/\*.*?\*/|//[^\n]*", "", sketch, flags=re.S).strip(), "Nonempty Arduino sketch"
    return sorted(sources)


def environment(tmp):
    env = dict(os.environ)
    for name in ("CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "LIBRARY_PATH",
                 "COMPILER_PATH", "GCC_EXEC_PREFIX", "DEPENDENCIES_OUTPUT",
                 "SUNPRO_DEPENDENCIES"):
        env.pop(name, None)
    env["TMPDIR"] = str(tmp)
    env["LC_ALL"] = "C"
    return env


def permitted_load(record, bin_dir, directory, known_objects):
    if record.strip() == "linker stubs":
        return True
    p = Path(record.strip()).resolve()
    if p in known_objects:
        return True
    # Toolchain trust is explicit, not a blanket allowance for any
    # arbitrary archive or object placed below its installation directory.
    gcc_lib = bin_dir.parent / "lib/gcc/avr/7.3.0/avr6"
    avr_lib = bin_dir.parent / "avr/lib/avr6"
    allowed = {gcc_lib / "libgcc.a", *(avr_lib / n for n in
               ("libm.a", "libc.a", "libatmega2560.a", "crtatmega2560.o"))}
    if p in allowed:
        return p.is_file()
    # LTO transient objects are emitted by the compiler during this
    # invocation; ld removes them after linking. Reject other temp inputs.
    return p.parent == (directory / "tmp").resolve() and bool(
        re.fullmatch(r"cc[A-Za-z0-9]+\.ltrans[0-9]+\.ltrans\.o", p.name))


def permitted_dependency(p, bin_dir):
    if under(p, FIRMWARE):
        return True
    roots = (bin_dir.parent / "avr/include",
             bin_dir.parent / "lib/gcc/avr/7.3.0/include",
             bin_dir.parent / "lib/gcc/avr/7.3.0/include-fixed")
    return any(under(p, root) for root in roots)


def audit_inputs(directory, bin_dir, objects):
    build = directory / "build"
    deps = sorted(build.rglob("*.d"))
    assert len(deps) == len(objects), (len(deps), len(objects))
    dependency_hashes = {}
    seen_objects = set()
    known_objects = {p.resolve() for p in objects}
    for dep in deps:
        raw = dep.read_text()
        assert not CORE_PATH.search(raw), dep
        words = shlex.split(raw.replace("\\\n", " "))
        assert words and words[0].endswith(":"), dep
        obj = Path(words[0][:-1]).resolve()
        assert obj in known_objects and obj not in seen_objects, (dep, obj)
        seen_objects.add(obj)
        for word in words[1:]:
            p = Path(word)
            if not p.is_absolute():
                p = ROOT / p
            assert p.is_file() and permitted_dependency(p, bin_dir), p
            dependency_hashes[str(p)] = digest(p)
    assert seen_objects == known_objects
    map_path = build / "firmware.map"
    map_text = map_path.read_text()
    assert not CORE_PATH.search(map_text), "Unexpected Arduino/library path in native map"
    loads = re.findall(r"^LOAD\s+([^\n]+)$", map_text, re.M)
    assert loads, "No linker input records"
    for record in loads:
        assert permitted_load(record, bin_dir, directory, known_objects), ("unexpected link input", record)
    actual_objects = {Path(x.strip()).resolve() for x in loads if x.strip() != "linker stubs"}
    assert known_objects <= actual_objects, ("missing application inputs", known_objects - actual_objects)
    library_paths = {Path(x.strip()).resolve() for x in loads
                     if x.strip().endswith((".a", "crtatmega2560.o"))}
    library_hashes = {str(p): digest(p) for p in sorted(library_paths)}
    assert any("crtatmega2560.o" in x for x in loads), "Missing device CRT"
    assert any("libgcc.a" in x for x in loads), "Missing libgcc"
    assert any("libc.a" in x for x in loads), "Missing AVR-libc"
    report = {
        "compiler_bin": str(bin_dir), "link_inputs": loads,
        "objects": {str(p.relative_to(directory)): digest(p) for p in objects},
        "dependencies": dependency_hashes,
        "librariesAndCrt": library_hashes,
        "map_sha256": digest(map_path),
        "arduino_core_input": False,
    }
    (directory / "native-input-audit.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


class Native:
    @staticmethod
    def build_target(out, config, name, definitions, experiment=None,
                     linker_script_factory=None, recovery_lto_partitions=None):
        assert experiment is None and linker_script_factory is not None
        directory = out / name
        directory.mkdir()
        build = directory / "build"
        sketch = build / "sketch"
        sketch.mkdir(parents=True)
        tmp = directory / "tmp"
        tmp.mkdir()
        env = environment(tmp)
        bin_dir = config.bin
        tool = lambda name: bin_dir / name
        def run(label, command):
            return baseline.run(directory, label, command, env=env)

        for name_ in ("avr-gcc", "avr-g++", "avr-size", "avr-nm", "avr-objdump"):
            version = run(name_ + "-version", [tool(name_), "--version"])
            if name_ in ("avr-gcc", "avr-g++"):
                assert re.search(r"\b7\.3\.0\b", version.splitlines()[0]), version
        script = linker_script_factory(bin_dir, directory)
        # Existing recovery verifier reads the explicit compiler and staged
        # bootloader data from these properties. No Arduino platform code.
        props = f"compiler.path={bin_dir}/\nruntime.platform.path={config.fixture}\n"
        (directory / "properties-with-linker.txt").write_text(props)
        flags = ["-mmcu=atmega2560", "-DF_CPU=16000000L", "-DMOTHERBOARD=" + definitions[0]]
        flags += ["-D" + d for d in definitions[1:]]
        common = ["-c", "-g", "-Os", "-w", "-flto", "-ffunction-sections",
                  "-fdata-sections", "-MD", *flags, "-I" + str(FIRMWARE)]
        objects = []
        commands = []
        for source in source_inventory():
            obj = sketch / (source.name + ".o")
            dep = sketch / (source.name + ".d")
            if source.suffix == ".cpp":
                compiler = tool("avr-g++")
                extra = ["-std=gnu++11", "-fpermissive", "-fno-exceptions",
                         "-fno-threadsafe-statics", "-Wno-error=narrowing"]
            elif source.suffix == ".c":
                compiler = tool("avr-gcc")
                extra = ["-std=gnu11", "-fno-fat-lto-objects"]
            else:
                compiler = tool("avr-gcc")
                extra = ["-x", "assembler-with-cpp"]
            cmd = [compiler, *common, *extra, "-MF", dep, source, "-o", obj]
            run("compile-" + source.name, cmd)
            commands.append({"directory": str(ROOT), "arguments": list(map(str, cmd)),
                             "file": str(source)})
            objects.append(obj)
        (build / "compile_commands.json").write_text(json.dumps(commands, indent=2) + "\n")
        elf = build / "Repetier.ino.elf"
        map_path = build / "firmware.map"
        link_flags = ["-w", "-Os", "-g", "-flto", "-fuse-linker-plugin",
                      "-Wl,--gc-sections", "-mmcu=atmega2560",
                      "-Xlinker", "-Map", "-Xlinker", map_path,
                      "-Wl,--cref", "-Xlinker", "-T", "-Xlinker", script]
        if recovery_lto_partitions is not None:
            assert recovery_lto_partitions in (8, 16)
            link_flags += ["-flto-partition=balanced",
                           f"--param=lto-partitions={recovery_lto_partitions}",
                           "--param=lto-min-partition=100"]
        run("compile", [tool("avr-gcc"), *link_flags, "-o", elf, *objects, "-lm"])
        stats = baseline.section_sizes(run("sections", [tool("avr-size"), "-A", elf]))
        # Match the existing bounded layout search contract. Never publish an
        # oversized image; sizing probes are diagnostic only.
        if stats["flash_bytes"] > recovery.BOOT_START:
            with (directory / "compile.txt").open("a") as log:
                log.write("text section exceeds available space in board\n")
            raise subprocess.CalledProcessError(1, ["native-size-guard"])
        assert stats["global_sram_bytes"] <= 8192
        run("symbols", [tool("avr-nm"), "-a", "-S", "-C", elf])
        run("disassembly", [tool("avr-objdump"), "-h", "-d", "-S", "-C", "-z", elf])
        run("hex", [tool("avr-objcopy"), "-O", "ihex", "-R", ".eeprom",
                    elf, build / "Repetier.ino.hex"])
        run("eep", [tool("avr-objcopy"), "-O", "ihex", "-j", ".eeprom",
                    "--set-section-flags=.eeprom=alloc,load", "--no-change-warnings",
                    "--change-section-lma", ".eeprom=0", elf, build / "Repetier.ino.eep"])
        audit_inputs(directory, bin_dir, objects)
        stats.update(elf_sha256=digest(elf), map_sha256=digest(map_path),
                     image_sha256={p.name: digest(p) for p in build.glob("*.hex")},
                     native_input_audit_sha256=digest(directory / "native-input-audit.json"))
        stats["image_sha256"]["Repetier.ino.eep"] = digest(build / "Repetier.ino.eep")
        return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--avr-bin", type=Path, required=True)
    parser.add_argument("--bootloader", type=Path, required=True,
                        help="separate pinned STK500v2 HEX for recovery replay only")
    parser.add_argument("--board", choices=baseline.TARGETS, action="append")
    args = parser.parse_args()
    out, bin_dir, boot = args.output.resolve(), args.avr_bin.resolve(), args.bootloader.resolve()
    if out.exists() or out == ROOT or ROOT in out.parents:
        parser.error("output must be a new directory outside the checkout")
    if baseline.git("status", "--porcelain", "--untracked-files=all"):
        parser.error("native evidence requires a clean checkout")
    if digest(boot) != BOOT_SHA:
        parser.error("bootloader fixture hash differs from the qualified reference")
    out.mkdir(parents=True)
    fixture = out / "replay-fixture"
    dest = fixture / "bootloaders/stk500v2/stk500boot_v2_mega2560.hex"
    dest.parent.mkdir(parents=True)
    shutil.copyfile(boot, dest)
    config = SimpleNamespace(bin=bin_dir, fixture=fixture)
    report = {"sha": baseline.git("rev-parse", "HEAD"), "profile": "native-avr-recovery",
              "toolchain_sha256": {p.name: digest(p) for p in sorted(bin_dir.glob("avr-*")) if p.is_file()},
              "bootloader_fixture_sha256": BOOT_SHA, "targets": {}, "failures": []}
    # Record distribution notices that are actually present, without
    # inferring a license from an archive filename or copying vendor code.
    toolchain_root = bin_dir.parent
    notice_prefixes = ("COPYING", "LICENSE", "NOTICE", "COPYRIGHT")
    notices = {str(p.relative_to(toolchain_root)): digest(p)
               for p in sorted(toolchain_root.rglob("*"))
               if p.is_file() and p.name.upper().startswith(notice_prefixes)}
    report["toolchain_license_notice_sha256"] = notices
    report["toolchain_license_notice_scope"] = (
        "present distribution notice files only; source package/per-file licenses "
        "and distribution obligations must be reviewed independently")
    for name in args.board or list(baseline.TARGETS):
        try:
            # Use exactly the existing recovery partition search and actual
            # linked vector, startup, bootloader and renewal-bound verifier.
            with tempfile.TemporaryDirectory(prefix="rfx-native-") as work:
                stats, directory = verified.build_verified(
                    Native, recovery, timing, config, Path(work), name,
                    baseline.TARGETS[name], True, out / "layout-evidence",
                    "native", archive_final=False)
                shutil.copytree(directory, out / name)
            report["targets"][name] = stats
        except (OSError, ValueError, AssertionError, subprocess.CalledProcessError) as error:
            report["failures"].append(f"{name}: {error}")
    if baseline.git("status", "--porcelain", "--untracked-files=all") or baseline.git("rev-parse", "HEAD") != report["sha"]:
        report["failures"].append("Checkout changed during native build")
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)
    return bool(report["failures"])


if __name__ == "__main__":
    sys.exit(main())
