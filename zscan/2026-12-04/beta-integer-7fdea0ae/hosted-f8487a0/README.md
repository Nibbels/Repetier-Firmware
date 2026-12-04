# Hosted scan integer-math round f8487a0

Candidate f8487a0b397c6981b037661c7bde835914862282; tested merge 9c5f23cd603193350962782979e24016fbfb18f2 into 46db48fa8dfacd26385158a315ecdb6a93f34361. Production tree 4d56d8d65a72a1adbca0da427ad006708711103b matches the preceding clean local integrated probes.

Canonical #1848 (47241788225) and Native #284 (47241787830) fail only the four Flash/recovery-layout budgets. Requested canonical host checks and source-cleanliness guard pass. Supplemental #804 (47241788133) succeeds: two jobs passed and 46 were skipped by their existing conditions. Post-build linked/CMake/pair gates were not run.

Original ZIPs are retained without recompression:

| File | Artifact ID | Bytes | SHA256 |
| --- | ---: | ---: | --- |
| canonical-1848.zip | 15791976533 | 486377 | 35c88faaa258ec1e235b5b3dd80c08da66147e6f79cc17990ae35a1f7aa35d77 |
| native-284.zip | 15790983652 | 320786 | b8c4fbf7c5ab9f9ed2d2124b653611beac57fb14ebeafcc23cdf8bbee94e8b7e |

ci-record.json pins run/source/resource results. canonical-members-sha256.json hashes every canonical artifact member. The decoded canonical job log is also retained with deterministic gzip; uncompressed SHA256 6dc192090c6dc39a583a384abf7f9ffc67dce7f310aa69818bdfc5bba5a3e912, compressed SHA256 538b923585083dceff79bf1495cd439aa97a1dc15421b8d3f254822c4e1777b2.

This supersedes only the earlier missing-run observation in hosted-request-state.json; that timestamped historical receipt stays unchanged. Delayed creation was observed, but no current GitHub-wide outage cause was established. PR130 parallelization is already included; its production linked step was skipped after the resource failure.

No qualified image, release, target merge, or hardware execution is claimed.
