# Next obligation: UART and remaining masked paths

S3.154 staged blobs and independent archive are present. The local-evidence.tar.xz blob d1b8137297d40b6c3372249b55e6a311ebe9456d (SHA256 f5ec83076ba3d7c6b0eef267729b66630d5387449a611a73814775949449bc77) contains the full independent reconstructions and 16 material case results. S3.153 is still on ai-firmware-review at 0578ee568b9e703b6b61ca631d08ba12ba8b66aa. #898 green, #1942 and #378 in progress at last inspection (canonical linked motion and transport step). Do not move the production branch until exact predecessor qualification and artifact comparison.

## Independent #1941 additional research, not a new qualified graph restriction

The longest XY-only blocked path in the S3.154 graph includes failHeaterLease, mechanicalRetreatActive, suspendQueuedEnergy, idle CMP dispatch, ensureMotorsReady/millis, queue task retirement and PrintPause::request, then correctionDeadline and Timer1 return. It is an abstract connected CFG witness, not a feasible stable material vector. The forbidden-tag restriction intentionally retained this overapproximation. An additional candidate restriction: each normal, completed, unchanged queued slot in the established steady epoch must visit queueExecutor and queueEnergyPlan. For each required landmark in turn, take all ancestor/descendant states of the matching instruction contexts within the complete allowed graph. Retain all induced edges. Every actual complete path visiting the required landmark remains; this may admit paths which skip that landmark, so it remains conservative. This does not replace the independently justified requirement on the source epoch. The included witness-probe.py applies exactly these two optional passes to the independent reconstruction script extracted from local-evidence.tar.xz; preserve the full original graph and scoped comparison.

| Board | XY D(0) before / after mandatory-work probe | XY D(1) after | PWM unrestricted / sample-coherent own body | foreground largest closed local | RX read prefix |
|---|---:|---:|---:|---:|---:|
| RF1000 | 1366 / 923 | 1448 | 1518 / 1213 | 919 | 33 |
| RF2000 | 1386 / 943 | 1481 | 1799 / 1375 | 1192 | 33 |
| RF2000v2 | 1386 / 943 | 1481 | 1799 / 1375 | 1192 | 33 |
| X44 | 1361 / 918 | 1440 | 1608 / 1288 | 993 | 33 |

All values in clocks, same exact #1941 linked artifacts. Although the optional mandatory-work probe reduces contiguous D(0) below the strict 1279-cycle tagged RX read bound, D(1) remains >1279. PWM carry alone exceeds this limit on RF2000-family and X44 even with the sample-coherent diagnostic. No joint RX deadline proven; no measured missed deadline inferred. Do not equate contiguous blackout with total blocked work. Priority next: actual full-wire UART endpoint/receive-state proof, and a measurable reduction of blocking PWM/foreground work or independently justified correlated phasing. Prefer simple ownership-preserving production improvements if necessary; no change to ADC/thermal safety or ZScan without coordination. Keep mandatory-work variant as research only until a concrete joint benefit; do not expand S3.154 merely to improve an isolated scalar.
