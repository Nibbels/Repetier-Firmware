#!/usr/bin/env python3
"""Compare already-built exact same-firmware images; never rebuild or flash."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")
BASE = "a3d97e9288bb135379e21138494a646b9f0ca816"
CANDIDATE = "e880e5972b3d1643fc650caa7e95ae1691b59b9f"
SPECS = {
    "baseline": (BASE, 15555000873, "c0c37ff868416cae8b4900424eb05b4dd0f0ce92341a24508a6d1d5b058e3503",
                 15554931058, "9234cbe650eaa7208c930e46b529d415747e29b6b76aa4e5952c69b125ddb776"),
    "lto16": (CANDIDATE, 15557250249, "0fa96218508e9ce80afd9d5a4646f72f6af4a56048ee2e3d9684066f84ef8053",
              15556481944, "598d87b64291960a1efc5864fc7618fbc3bb327c673effca8c189f5cf6201e90"),
}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def verified_zip(path, sha, zip_digest):
    assert digest(path.read_bytes()) == zip_digest
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        summary = json.loads(z.read("summary.json"))
        assert summary["sha"] == sha and not summary["failures"]
        assert set(summary["targets"]) == set(BOARDS)
        for b, t in summary["targets"].items():
            files = {"Repetier.ino.elf":t["elf_sha256"], "firmware.map":t["map_sha256"],
                     **t["image_sha256"]}
            assert len(files) >= 3
            for name, value in files.items():
                assert digest(z.read(f"{b}/build/{name}")) == value, (b,name)
            assert json.loads(z.read(f"{b}/verification.json")) == {"status":"verified","recovery":True}
        return summary

def read_variant(root, label, spec):
    sha, aid, ahash, nid, nhash = spec
    canonical = root / (label + ".zip")
    native = root / (label + "-native.zip")
    s = verified_zip(canonical,sha,ahash)
    n = verified_zip(native,sha,nhash)
    with zipfile.ZipFile(native) as z:
        pair = json.loads(z.read("build-comparison.json"))
        assert pair["testedMerge"] == sha and pair["arduinoSha256"] == ahash
        assert set(pair["boards"]) == set(BOARDS)
        for b in BOARDS:
            t = s["targets"][b]
            assert pair["boards"][b]["arduinoCoreExtractedMembers"] == 0
            assert pair["boards"][b]["flashBytes"] == t["flash_bytes"] == n["targets"][b]["flash_bytes"]
            assert pair["boards"][b]["staticSramBytes"] == t["global_sram_bytes"] == n["targets"][b]["global_sram_bytes"]
    with zipfile.ZipFile(canonical) as z:
        def read(name):
            return json.loads(z.read(name))
        a73 = read("a73-linked.json")
        irq = read("task0032/irq-cpu.json")
        service = read("task0032/advance-service.json")
        debt = read("task0032/linked-advance-debt.json")
        joint = read("task0032/joint-chain-window.json")
        assert sha == a73["merge"] == irq["testedMerge"] == service["testedMerge"] == debt["candidate_sha"] == joint["testedMerge"]
        assert irq["sha256"] == a73["archiveSha256"] == service["sha256"] == joint["archiveSha256"]
        result = {}
        for b in BOARDS:
            t = s["targets"][b]
            a = a73["boards"][b]
            q = irq["boards"][b]
            e = service["boards"][b]
            d = debt["boards"][b]
            j = joint["boards"][b]
            elf = t["elf_sha256"]
            assert elf == a["hashes"]["build/Repetier.ino.elf"] == q["17"]["conditionalOwnCpuBudget"]["elfSha256"] == e["elfSha256"] == debt["metadata"][b]["elf_sha256"] == j["elfSha256"]
            assert len(d["nestedChainCases"]) == len(j["nestedCases"]) == 8
            result[b] = {
                "elf":elf, "flash":t["flash_bytes"], "padding":t["recovery_verification"]["padding_bytes"],
                "sram":t["global_sram_bytes"], "staticFree":a["staticFree"],
                "foregroundStackDiagnostic":a["foreground"]["diagnosticBytes"],
                "conditionalInterruptStack":a["conditionalInterruptBytes"],
                "conditionalFree":a["conditionalFreeBytes"],
                "reviewedConditionalFree":a["reviewedConditionalFreeBytes"],
                "foregroundMask":a["foregroundMask"]["continuousForegroundHeaterResponseCycles"],
                "heaterResponse":a["conditionalLeaseResponse"]["fromCompareEqualityCycles"],
                "timer1FullPath":j["timer1FullPathUpperIncludingEntry"],
                "timer0aOwn":j["timer0aOwnUpperIncludingEntry"],
                "ePendingResponse":j["conditionalECompareResponse"],
                "irq":{v:{k:row[k] for k in ("ownCpuBodyCycles","acyclicMaskedBodyCycles","unresolvedOwnCpuCycles")} for v,row in q.items()},
                "nested":d["nestedChainCases"],
                "serial":d["continuousChainCases"],
                "jointNested":j["nestedCases"],
            }
        return result

def main():
    root = Path(sys.argv[1])
    a,b = [read_variant(root,k,SPECS[k]) for k in SPECS]
    report = {"scope":"Same firmware sources, exact published artifacts; not hardware/release proof",
              "inputs":SPECS,"boards":{}}
    for board in BOARDS:
        x,y = a[board],b[board]
        scalar_keys = [k for k in x if k not in ("nested","serial","jointNested")]
        row = {k:{"baseline":x[k],"lto16":y[k]} for k in scalar_keys}
        row["nestedIdentical"] = x["nested"] == y["nested"]
        row["serialIdentical"] = x["serial"] == y["serial"]
        row["jointNestedIdentical"] = x["jointNested"] == y["jointNested"]
        fields = ("maximumCompareResponseCycles","maximumAtomicPending",
                  "maximumOutstandingAgeCycles","peakStackBytes","elapsedCycles","physicalRises","finalPending")
        row["nestedCases"] = [{k:[p[k],q[k]] for k in fields}
                              for p,q in zip(x["nested"],y["nested"])]
        report["boards"][board] = row
    print(json.dumps(report,indent=2))
    (root/"comparison.json").write_text(json.dumps(report,indent=2)+"\n")

if __name__ == "__main__":
    main()
