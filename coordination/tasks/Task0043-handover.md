# Task0043 — current handover, 2026-12-12

1. Standard SenseOffset is installed in Main through [PR #259](https://github.com/Nibbels/Repetier-Firmware/pull/259), merge `4f169e38`. The controller replaces the old regulator/M3909/AutoStart and duplicate pause authority. Digit CMP stays installed with factory-Off and unchanged valid saved settings.
2. Candidate `b4437c31`, actual tested merge `0b9b059b`, is completely accepted; [final archives, source/image/pair review, resources and retained references](Task0043-main-integration.md). Exact Main #2825/#1261 is still running; #1781 is SUCCESS. Do not equate candidate acceptance with that pending Main round.
3. Resume from [Task0043.md](Task0043.md) and the [approved common work order](../TASKS.md#owner-approved-work-order--2026-12-12). 0032 alone integrates Main. 0044 must include actual executed-minimum, fresh-DMS, physical E/Z and common Flash/SRAM constraints before joint final qualification.
4. Optional automatic M3912 force-reference selection remains later; no automatic Digit CMP removal, new recovery/reset policy, hardware experiment, flash or release.

The original 11 December branch-transfer record and its then-current research-only state remain [immutable history](https://github.com/Nibbels/Repetier-Firmware/blob/b4437c31ebc37355e4111cd8f09b1ca9408c1753/coordination/tasks/Task0043-handover.md). They no longer describe the installed runtime. Consult the current task and real live refs before any further branch or production action.
