# RFx000 CI evidence archive

This branch contains versioned CI evidence for Nibbels/Repetier-Firmware.

## Task0032 and Task0039 · 2026-12-01

The Planner replay needs the original ZIP byte for byte. Its folder includes a verified restore script for the binary parts. The canonical and native bundles retain the exact four linked images, maps, disassembly, verification reports and replay results from the same tested merge. The historical bundles retain candidate sources and patches, provenance, build summaries and replay reports. Full historical runner ZIPs are also retained separately.

The [manifest](task0032/2026-12-01/manifest.json) records the source run, original ZIP digest, tested revision, archive digest and selected member hashes. Original paths are retained inside each evidence ZIP. Historical patches at the ZIP root are stored beside the bundle under their original names.

These files record test executions. Their scope and the remaining system-level proof obligations are described in the [CI inventory](https://github.com/Nibbels/Repetier-Firmware/blob/dd10b188d3b16ab8515ba8cd5bebb69cc10a135b/coordination/audits/task0032-ci-inventory-20261201.md).

| Run | Artifact | Versioned evidence |
| --- | --- | --- |
| [Canonical #1436 · Planner #440 input](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46273324926) | `15314817971` | [Archive](task0032/2026-12-01/planner-440/) |
| [Native #116](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46673011750) | `15501513986` | [Archive](task0032/2026-12-01/native-116/evidence.zip) |
| [Canonical #1680](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46673011690) | `15502667700` | [Archive](task0032/2026-12-01/canonical-1680/) |
| [46154086451](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46154086451) | `15267261674` | [Archive](task0032/2026-12-01/historical/15267261674/evidence.zip) |
| [46162946647](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46162946647) | `15270354235` | [Archive](task0032/2026-12-01/historical/15270354235/evidence.zip) |
| [46164958583](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46164958583) | `15271341482` | [Archive](task0032/2026-12-01/historical/15271341482/evidence.zip) |
| [46166854550](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46166854550) | `15272351690` | [Archive](task0032/2026-12-01/historical/15272351690/evidence.zip) |
| [46169622834](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46169622834) | `15272873894` | [Archive](task0032/2026-12-01/historical/15272873894/evidence.zip) |
| [46171578435](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46171578435) | `15273159434` | [Archive](task0032/2026-12-01/historical/15273159434/evidence.zip) |
| [46170438722](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46170438722) | `15273289358` | [Archive](task0032/2026-12-01/historical/15273289358/evidence.zip) |
| [46172073412](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46172073412) | `15273853676` | [Archive](task0032/2026-12-01/historical/15273853676/evidence.zip) |
| [46172742678](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46172742678) | `15274397773` | [Archive](task0032/2026-12-01/historical/15274397773/evidence.zip) |
| [46173302272](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46173302272) | `15274902440` | [Archive](task0032/2026-12-01/historical/15274902440/evidence.zip) |
| [46175184447](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46175184447) | `15275397874` | [Archive](task0032/2026-12-01/historical/15275397874/evidence.zip) |
| [46176908222](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46176908222) | `15276077187` | [Archive](task0032/2026-12-01/historical/15276077187/evidence.zip) |
| [46178315681](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46178315681) | `15276658474` | [Archive](task0032/2026-12-01/historical/15276658474/evidence.zip) |
| [46181148955](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46181148955) | `15277267987` | [Archive](task0032/2026-12-01/historical/15277267987/evidence.zip) |
| [46184678978](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46184678978) | `15279575803` | [Archive](task0032/2026-12-01/historical/15279575803/evidence.zip) |
| [46212326110](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46212326110) | `15290262995` | [Archive](task0032/2026-12-01/historical/15290262995/evidence.zip) |

## Push checkpoints #1691–1693 / Native #127–129

Exact tested integration SHAs, original artifact digests and retained member hashes: [push evidence manifest](task0032/2026-12-01/push-evidence/manifest.json). Latest #1693/#129 and Supplemental artifacts retained byte-for-byte; earlier canonical/native ZIPs are explicitly selected-member bundles, not original uploads. All original uploads, CRCs, image/ELF/map hashes and exact pair bindings verified before retention. Development evidence only; FLASH FORBIDDEN.

## Push #1694 / Native #130 / Supplemental #650

[Manifest](task0032/2026-12-01/push-evidence-1694/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1695 and #1699 / Native #131 and #135

[Manifest](task0032/2026-12-01/push-evidence-1695-1699/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Native #135 archive 15544114840 selected because it includes the exact successful build-comparison.json; 15545463820 does not. Development evidence; FLASH FORBIDDEN.

## Push #1700 / Native #136 / Supplemental #656

[Manifest](task0032/2026-12-01/push-evidence-1700/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1701 / Native #137 / Supplemental #657

[Manifest](task0032/2026-12-01/push-evidence-1701/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1702 / Native #138 / Supplemental #658

[Manifest](task0032/2026-12-01/push-evidence-1702/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1703 / Native #139 / Supplemental #659

[Manifest](task0032/2026-12-01/push-evidence-1703/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1705–1706 / Native #141–142 / Supplemental #661–662

[Manifest](task0032/2026-12-01/push-evidence-1705-1706/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1710 / Native #146 / Supplemental #666

[Manifest](task0032/2026-12-01/push-evidence-1710/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1713 / Native #149 / Supplemental #669

[Manifest](task0032/2026-12-01/push-evidence-1713/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1714 / Native #150 / Supplemental #670

[Manifest](task0032/2026-12-01/push-evidence-1714/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1715 / Native #151 / Supplemental #671

[Manifest](task0032/2026-12-01/push-evidence-1715/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1716 / Native #152 / Supplemental #672

[Manifest](task0032/2026-12-01/push-evidence-1716/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1719 / Native #155 / Supplemental #675

[Manifest](task0032/2026-12-01/push-evidence-1719/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1728 / Native #164 / Supplemental #684

[Manifest](task0032/2026-12-01/push-evidence-1728/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1734 / Native #170 / Supplemental #690

[Manifest](task0032/2026-12-01/push-evidence-1734/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1735 / Native #171 / Supplemental #691

[Manifest](task0032/2026-12-01/push-evidence-1735/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1737 / Native #173 / Supplemental #693

[Manifest](task0032/2026-12-01/push-evidence-1737/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1741 / Native #177 / Supplemental #697

[Manifest](task0032/2026-12-01/push-evidence-1741/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1742 / Native #178 / Supplemental #698

[Manifest](task0032/2026-12-01/push-evidence-1742/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1754 / Native #190 / Supplemental #710

[Manifest](task0032/2026-12-01/push-evidence-1754/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1760 / Native #196 / Supplemental #716

[Manifest](task0032/2026-12-01/push-evidence-1760/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1772 / Native #208 / Supplemental #728

[Manifest](task0032/2026-12-01/push-evidence-1772/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1790 / Native #226 / Supplemental #746

[Manifest](task0032/2026-12-01/push-evidence-1790/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1797 / Native #233 / Supplemental #753

[Manifest](task0032/2026-12-01/push-evidence-1797/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1805 / Native #241 / Supplemental #761

[Manifest](task0032/2026-12-01/push-evidence-1805/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1809 / Native #245 / Supplemental #765

[Manifest](task0032/2026-12-01/push-evidence-1809/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1817 / Native #253 / Supplemental #773

[Manifest](task0032/2026-12-03/push-evidence-1817/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## PR #1821–1822 / Native #257–258 / Supplemental #777–778

[Manifest](task0032/2026-12-03/pr-evidence-1821-1822/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.

## Push #1825 / Native #261 / Supplemental #781

[Manifest](task0032/2026-12-03/push-evidence-1825/manifest.json): selected canonical/native members and original Supplemental uploads. Original SHA256, exact checkout and four-board pair checks verified. Development evidence; FLASH FORBIDDEN.
