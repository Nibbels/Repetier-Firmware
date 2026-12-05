# S3.140 integration — prepared second step

The exact 85-byte integration candidate is a45c762a47da2c1e3fba87102286cc45fd65ebc0, on the green 2d3b1643 baseline. Canonical #1921, native #357 and supplemental #877 are its exact push checks.

step2.patch is the archived 85→69-byte candidate adapted to a45c762a. All original production and fixture hunks apply exactly except the source-pin hunk, which preserves the later Printer.cpp, Motion.cpp and StepExecutor.cpp pins and updates only Motion.h and MotionPlanner.cpp. It is not integrated or qualified. Apply only after the three step-1 push gates are green, rechecking live HEAD, ownership and patch applicability. Then qualify the exact new SHA separately. Original research: task0032/2026-12-04/s3-140/queue. Old resource measurements are not new measurements.

DecimalDigits.h already implements the shared decimal-output candidate on the integration base. Do not duplicate it. Checked coordinate projection remains a separate candidate after the layout gates. Continue E-service, transport, grouping, and Timer0 overflow obligations in the active task record; previous proofs remain conditional on their exact images. No releaseProof, hardware experiment or flashing.
