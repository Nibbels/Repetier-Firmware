# Full 10×10 bed scan with a noisy sensor

The full HeatBedScan caller saved every original cell in all four tested noise sequences at amplitudes ±1, ±4, ±5 and ±6 digits. The cost of recovery increased sharply at ±6. At ±7 and ±8, all eight runs ended at the initial stability check with zero cells published or saved. The separately qualified point harness stops at the first retry request. In the complete caller, the retry can re-home, recheck stability, return to the point and finish the mesh.

| Model noise | Saved meshes | Original cells stored | Full point recoveries per scan | Elapsed model minutes per scan |
| --- | ---: | ---: | ---: | ---: |
| 0 (control) | 1/1 | 100 | 0 | 9.66 |
| ±1 | 4/4 | 400 | 0 | 9.66 |
| ±4 | 4/4 | 400 | 0–1 | 9.66–10.04 |
| ±5 | 4/4 | 400 | 3–6 | 11.19–12.23 |
| ±6 | 4/4 | 400 | 8–14 | 27.41–52.78 |
| ±7 | 0/4 | 0 | 0 | 10.04 to end |
| ±8 | 0/4 | 0 | 0 | 10.04 to end |

The host physically models one flat elastic surface at −499.609375 µm, halfway between two coordinates at 1280 Z steps/mm. Across the 17 stored meshes the maximum absolute original-node error was 0.390625 µm (half a step), and the largest within-mesh error range was 0.78125 µm. The harness checks positive modeled contact during acquisition and free clearance at publication. Every stored original cell matches its published working cell. Neither abort group delivered a working cell, reached contact, or attempted to save. No case marked a cell for a later revisit or reached the harness's four-hour observation limit.

## What the replay exercises

The existing HBS fixture supplies the actual scan dispatcher, retry paths, shared ScanProbe, pressure checks and mesh-recording code. The host adapter connects the existing noise/force plant and the production StrainGauge conversion sequencing, using the TWI stub and the time-integrating aperture from the point diagnostics. Compression stiffness is 65.536 model digits/µm. Noise is bounded about 500 digits, changes in 73 ms bins and is averaged over each 125 ms conversion. A nonzero amplitude uses each of seeds 7, 11, 23 and 47. The Z motion adapter advances the plant at 200 µs per step and services conversions during motion. The scheduler dispatches on pressure completion or a 10 ms tick. Counts of complete point recoveries use the Y-only homing stage in the production HBS retry sequence.

The fixture uses a 10×10 array of distinct locations at 20 mm spacing, the HBS release band, dual-extruder configuration with T0 selected and a 0.2 mm point clearance move. Slot I/O and final grid-format preparation follow the existing fixture's RAM stubs. It records the 100 original nodes independently of padding. Homing and XY traverse have idealized timing and geometry. The elapsed times quantify cost in this host model. Real drift, thermal geometry, nozzle residue, tilt, surface curvature, drive dynamics, scheduler load and hardware timing can affect a printer. These 25 fixed cases establish behavior only in the specified noise and flat-surface model.

A fresh run of the original HBS test suite passed. Two independent executions of all 25 cases at the pinned source reproduced every observation exactly. Rebuilding on the newer PR head `72ecd72a` produced identical results across all 25 cases, including the complete lists of stored cells and elapsed times. Of the 21 HBS inputs, only BedMesh.cpp changed, in the ordinary compensation coordinate reads. [Source comparison](source-comparison.json)

[Raw results](hbs.json) record the input hashes, model contact forces, working and saved cells, heights and stop reasons. [hbs.py](hbs.py) takes a firmware checkout directory and an output JSON path, with [hbs-main.inc](hbs-main.inc) alongside the script. The primary source is `253946cad3ac1bcfe1149e3fa0440342307dfd32`. [Point sweep and historical false contact](../README.md)
