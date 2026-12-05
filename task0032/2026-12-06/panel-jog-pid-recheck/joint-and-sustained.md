# Task0032 — #1994 archived-image joint replay and #139 transfer

Date: 2026-12-06. Diagnostic, not canonical or release qualification.

Inputs: Canonical #1994 artifact 15958527386, SHA256 2d15c26097dc90a658e8bddbb8145cf33051afd7ba8317f7c74c8663eb9cc452, tested merge 66c08497b9eb89eba44e7a355392a884e2a7934c. All four recovery images produced; original host temperature-control-replay failure retained. Exact source archive from diagnostic candidate 24b7f93db6b0c2f4e6912827df4db2066b726055, artifact 15958209453, inner source ZIP SHA256 02cc6650990591ebb0c9dd37beca5e940e8c570f15117e22d0733fad287fc0b9. All 174 matched production .cpp/.h/.c/.S files per board byte-identical after stripping only verified Arduino provenance prefix. Production tree c9fed7fc0024361e75b9c4b4f8ead06a9b454917 is unchanged in #138 head 29bf9c77. Python 3.13.5, networkx 3.6.1 (local diagnostics; hosted pinned checks remain authoritative).

Invoked unchanged board-local inventory, USART path and replay APIs; never cleared the failed build summary or claimed canonical qualification. Exact ELF hashes:
- RF1000 9bd0bd5faf4adffe441837e4fd7c0b61e8c3fa4e393fb9843bd37af396776c26
- RF2000 2201c195df1c2908f47150778e2635c2c78ce4ec7da1d9dc3a54604253844743
- RF2000v2 0d7a4f69ed31c460b6c14275a21666157610045d7e04e160276112192f3c8881
- RF2000-X44 44721fcbfd0a21c36f158d658e778dd070704390f190dec9d2310ba439371c8b

All four diagnostic processes exited 0. 26 peripheral, 32 foreground, 20 DMS, 8 TX, 8 checked command, 8 G1 planner, 16 G1/E planner cases = 118. Four RF2000v2 reset-start cases additionally pass with minimum physical E gap 593 >= 320 calibrated cycles. Min FIFO2 pair slack for original late burst 506/593/328/506 cycles; min across selected joint cases 506/350/264/442 cycles (board order above). No universal response claim.

The original #139 change from b1d0369a90d5b042ca02ed81666f92fa865804de transfers without changing its test assertions or production. Verified original patch against original parent and then applied to 29bf9c77:
- tools/task0032/advance-debt-linked.py -> f0557fa89870bba39043ef8176cd09727353b483
- tools/task0032/nested_e_linked.py -> ec263ab83439cdc8c4c5fed0a293292aaf5fcb7f
Local files verified to exactly these Git blobs before invoking replay_joint_sustained_rx. Reused the same-image IRQ and transport diagnostics. Each board's two old OCR equality policies: 1728/1728 offered/UDR/consumer bytes, observed max backlog 110, zero losses, both policies passed.
| Board | Min FIFO2 slack clocks | Max observed completion-to-consumer clocks |
|---|---:|---:|
| RF1000 | 415 | 232939 |
| RF2000 | 319 | 227656 |
| RF2000v2 | 300 | 229823 |
| RF2000-X44 | 430 | 224352 |

The offered 86.4-ms chronology is 1600 comment bytes plus the original real checked G1/E append and G21/ACK sequence, not a sustained G1 throughput or positive heater-load proof. Do not select automatic grouping or declare global service/deadline/lag closure from this test. Original #139 canonical #1956 was green on older acbca7e8; final canonical qualification on actual integrated production still necessary. Local diagnostic inputs and original exact source are pinned above; complete canonical raw reports will be required on actual combined revision. #138 #1997/#433/#953 and #141 actual push #1995/#431/#951 are still qualification gates. No active branch deletion.
