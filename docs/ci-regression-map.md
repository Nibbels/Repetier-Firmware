# Firmware CI and regression references

| Workflow | Role |
| --- | --- |
| [Canonical](../.github/workflows/firmware-check.yml) | Host replays, four AVR recovery builds, A73 diagnostic, independent IRQ analysis, actual-source and linked production replays |
| [Native](../.github/workflows/task0039-native.yml) | Native and CMake builds for the same four configurations, exact merge binding and Arduino/native comparison |
| [Supplemental](../.github/workflows/task0032-simulation.yml) | Active models and phase-clock replay, plus source-pinned historical candidate jobs |

The [dated CI inventory](../coordination/audits/task0032-ci-inventory-20261201.md) maps all 48 Supplemental jobs to their assertions, sources, current consumers and evidence. The inventory includes candidates for later consolidation. Preserve used fixtures and regressions before removing their old launch points. Current linked tests still import the AVR interpreter below `research/task0032-step-output/`. Workflow filters affect which input changes trigger which gates. [Task0032 checkpoint](../coordination/tasks/Task0032.md) ties the current runs, artifacts and open timing obligations to the tested merge.

The former archive index (`README.md`) and historical manifest (`task0032/2026-12-01/manifest.json`) are in the exported Nextcloud tree. They describe Planner #440, canonical/native #1680/#116 and historical reproduction inputs. Old links to archive-only commits may no longer resolve on GitHub; obtain the exact named file through the private bridge, verify its hash and use the offline Git backup if an archive-only source commit is necessary.

## Retaining CI evidence

**Owner directive — 2026-12-10: keep Git lean; selective external archive.** The [mandatory AGENTS.md policy](../AGENTS.md) applies to all workers, managers, task/research branches and detached commits. The old `archive/ci-evidence` branch is retired and must never be recreated, merged or restored. The previous mass-retention instructions are superseded.

Keep source, maintained tests/reproducers, compact results and decisions, exact source/tested SHAs, run/job/artifact IDs, relevant hashes, resource deltas and open obligations in Git. Generated/downloaded CI payloads (ZIP, ELF/HEX/BIN, map/disassembly, copied source trees, bulk logs/traces/reports and any split/compressed/delta variant) must stay out of both Git repositories. Existing approved historical physical experiment inputs remain tracked. Normal CI uploads, downloads and qualification gates remain unchanged.

### Select what to keep

Retain external raw bytes only when a specific future dependency justifies them: important qualified reference images, exact inputs for a pending acceptance/linked comparison, nonreproducible measurements, and relevant unresolved or decision-changing negative evidence. Prefer independent maintained tests, pinned source and compact result records when sufficient. Do not archive every CI result, repeated attempt, superseded image, compiler error or already tracked source snapshot. Being byte-distinct is not sufficient justification. Reuse an existing verified file rather than upload a duplicate. Missing or expired evidence is not qualification; retain the obligation and identify the precise missing dependency.

### Approved Nextcloud bridge

- The [standing owner authorization](../AGENTS.md#1-mandatory-startup-and-execution-contract) covers creating missing task directories, storing selected RFx000 evidence and retrieving it for project work. Proceed without per-transfer confirmation. Record the reason and the verified result in the task file.
- Retry transient access failures such as HTTP 503 after a short delay. If a write may have succeeded, check the exact request and destination first. Reuse an existing file after verifying its size and SHA-256. Retry a create only if the destination is missing. If access remains unavailable or verification fails, tell the owner which file is affected, what failed and what remains unverified.
- Use the **private** [Nibbels/RFx000-Evidence-Access](https://github.com/Nibbels/RFx000-Evidence-Access) repository and its [current usage/security documentation](https://github.com/Nibbels/RFx000-Evidence-Access/blob/main/README.md). The dedicated account and password are configured there; never request, print or commit credentials, or add secrets or archive-transfer workflows to the public firmware repository.
- The Nextcloud root folder is `Repetier-Firmware-Archive/`. For a historical link, use the same path under that root. List only the relevant directory. An unavailable archive-only Git commit must be requested from the owner's offline backup; do not graft its history back into Git.
- For new retained files use a separate `Repetier-Firmware-Archive/new-evidence/<task>/` directory, with filenames identifying the source run/artifact (or content hash). Create missing directories explicitly if needed. Do not overwrite or delete historical or other workers' data.
- The bridge has a **single request slot** (`request.json` on its `main`). Coordinate with other workers; inspect the latest request and its exact workflow run before submitting. Use a fresh request_id and guarded file update with the current blob SHA. Do not queue competing requests, overwrite another worker's pending operation, or modify the bridge implementation without coordination. A push of the request triggers the private workflow; no new firmware CI.
- To retain an Actions ZIP, set operation `put`, source_repository `Nibbels/Repetier-Firmware`, exact artifact_id, exact expected_sha256 from its published digest (64 hex digits, without the sha256: prefix), and unique target path. The default source is the private access repository; only these two repositories are allowlisted. Inspect the completed run and require upload/readback hash equality. For other supported operations and an individually selected ZIP member, see the bridge README. Files are currently limited to 512 MiB; no automatic bulk splitting or repacking. Report access/size failures.
- To retrieve a retained file, submit `get` with its exact Nextcloud path and recorded expected_sha256 whenever known. Download the private result artifact with the GitHub connector, inspect result.json and the requested file under payload/, and independently verify the actual member SHA-256/CRC where applicable. These private transport artifacts expire after three days; they are not the durable archive. Do not commit the downloaded wrapper or its contents.
- Record in the compact task checkpoint: reason for retention, source repository/run/artifact ID, tested SHA and source identity, actual byte count/SHA-256, Nextcloud path, and the successful transfer/verification run. Normal source/ownership/evidence/dependency checks are still required before deleting a worker branch.

### Verified transfer path (2026-12-10)

Existing private artifact 16375786699: [upload/readback PASS](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48510656984), 2,389 bytes. Public firmware artifact 16385361854: [upload/readback PASS](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48510888671), 10,549 bytes, SHA-256 `66ddbb39618686540040924ba1ad2b05846e35f7d8876429ebd93784d71669d4`. [Return transfer](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48511050253), private artifact 16386240761: actual downloaded wrapper and embedded original ZIP passed CRC; embedded bytes/hash exactly matched the original published digest. This proves the tested bridge operations, not general firmware/release qualification or all file sizes.

No automatic history rewrite, deletion, bulk archival or release authorization follows from this policy.
