# Microstep full-live-block counterexample before repair

Original 28 finite component controls on source `46db48fa8dfacd26385158a315ecdb6a93f34361`, retained without modification. `manifest.json` binds all component excerpts, C++ reproducer, four executables and original result bytes. Complete exact source dependencies are retained in the sibling S3.129 tool-motion package. These controls demonstrate the old live-versus-stored behavior; they are not passing claims for the subsequent repair. The post-UI microstep state is seeded. This archive does not execute the full real UI prefix, physical driver, AVR timing or joint scheduler. The later repair's actual-UI and fault regressions are separate.

The original report has 28 successful reproducer assertions across four configured profiles. `releaseProof=false`. See `microstep-live-repro.zip` and its SHA256/byte size in `package.json`.
