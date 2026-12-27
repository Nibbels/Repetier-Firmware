"""Run the repository's existing image comparison on RF2000-X44 only.

Usage: python3 solo_compare.py CHECKOUT CI2994_ZIP NATIVE1430_ZIP
Pass a checkout containing tools/task0039-compare-builds.py and tools/task0034.
The original comparison module and its functions are not edited.
This exercises the positive comparison for a single board.
"""
from hashlib import file_digest
from pathlib import Path
from zipfile import ZipFile
import json
import runpy
import sys

BOARD = "RF2000-X44"
COMMIT = "92c853c816a87ebafe1fb12def40e025cdf3eb31"
CI_SHA = "3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4"
NATIVE_SHA = "21964319c51ef9482e7f3f02cbb6d28065b67327661bfd292b7f51f5a7ad7487"
TOOL_SHA = "2ced7896daac337e1e7c48954be2092968daf8e05bea0e9f39e1c8ac5ad3d664"


def verify(path, expected):
    with path.open("rb") as fp:
        assert file_digest(fp, "sha256").hexdigest() == expected, path


def main(checkout, arduino, native):
    compare(checkout, arduino, native, COMMIT, CI_SHA, NATIVE_SHA, 247952, 556)


def compare(checkout, arduino, native, commit, ci_sha, native_sha, flash, changes):
    tool = checkout / "tools/task0039-compare-builds.py"
    verify(tool, TOOL_SHA)
    verify(arduino, ci_sha)
    verify(native, native_sha)
    module = runpy.run_path(str(tool))
    with ZipFile(arduino) as left, ZipFile(native) as right:
        for archive in (left, right):
            assert len(archive.namelist()) == len(set(archive.namelist()))
        a, b = [json.loads(z.read("summary.json")) for z in (left, right)]
        assert a["sha"] == b["sha"] == commit
        assert not a["failures"] and not b["failures"]
        x, y = [s["targets"][BOARD] for s in (a, b)]
        assert x["flash_bytes"] == y["flash_bytes"] == flash
        assert x["global_sram_bytes"] == y["global_sram_bytes"] == 5594
        one = module["board_image"](left, BOARD, x, False)
        two = module["board_image"](right, BOARD, y, True)
        assert one["deps"] == two["deps"] + 1
        result = module["compare"](one, two)
        changed = {pos for pos, byte in one["image"].items() if byte != two["image"][pos]}
        trampolines = set(range(one["lo"], one["hi"]))
        constructors = set(range(*one["ctor"]))
        tables = set()
        for row in one["tables"]:
            address = int(row["dispatch"], 16)
            start = address + one["ins"][address][0]
            tables.update(range(start, start + 2 * row["count"]))
        assert not (trampolines & constructors or trampolines & tables or constructors & tables)
        assert not changed - (trampolines | constructors | tables)
        counts = {"trampolines": len(changed & trampolines), "constructors": len(changed & constructors),
                  "tables": len(changed & tables)}
        assert sum(counts.values()) == result["changedBytes"] == changes
        assert result["allDifferencesResolved"]
        report = {"scope": BOARD, "commit": commit, "arduinoZip": ci_sha,
                  "nativeZip": native_sha, "toolSha256": TOOL_SHA, "boardComparison": result,
                  "changedBytesByType": counts, "releaseProof": False}
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*(Path(x).resolve() for x in sys.argv[1:]))
