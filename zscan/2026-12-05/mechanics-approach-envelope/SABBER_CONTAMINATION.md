# Sabber/contact-onset contamination: paired measurement relocation control

2026-12-05. Follow-up to the owner's observation that nozzle filament residue particularly compromises weak-force first-contact readings. This **revises** the conclusion of [REPLACEMENT_SAMPLES.md](REPLACEMENT_SAMPLES.md) for some plausible but uncalibrated disturbance families. **Research-only Python/double-precision fit; no code modification, no source-identity or hardware calibration claims.**

Study: 4 disturbance groups × 2 effective stiffnesses (45/100 digits/µm) × 2 transition curvatures (0/4 µm) × 2 base noise levels (2/8 digits) × 24 independent seeds = **192 paired cases per group**. Original 24 spatial measurements at -17.5..+40 µm with 2.5 µm spacing. `replace1` removes weak +2.5 µm and adds stronger +26.25 µm; `replace2` removes +2.5/+5 µm and adds +26.25/+33.75 µm. `add1/add2` preserve weak points but exceed current 24-sample firmware capacity. All experiments use identical contact geometry and coordinate-keyed noise at shared locations, with **unchanged maximum commanded penetration** and modeled load below the 8000-digit relative limit.

The four intentionally different disturbance laws:
- quiet: constant Gaussian sensor noise at all positions, baseline control.
- transition_noise: additional large noise near +2.5 µm decaying with 4 µm Gaussian spatial width (15× base noise peak).
- residue_precontact: a small fictitious filament load begins before metal contact at -4 µm, collapses beyond the contact, plus additional transition noise (6× peak).
- transition_bias: transient early force bump centered +2 µm, plus 6× local noise.
These are **not measured filament mechanics**, no temporal adhesion/hysteresis/ADC integration; enough to challenge the assumption of homoscedastic signal noise. Geometric ground truth refers to **metal tip contact**, not first string contact.

| Disturbance | A mean absolute error µm | Replace1 mean | Replace1 better/worse/equal | Replace2 mean | Replace2 better/worse/equal |
|---|---:|---:|---:|---:|---:|
| quiet | 1.772 | 1.743 | 48 / 4 / 140 | 1.837 | 6 / 97 / 89 |
| transition_noise | 1.820 | **1.763** | 89 / 36 / 67 | 1.865 | 58 / 84 / 50 |
| residue_precontact | 1.939 | **1.835** | 126 / 5 / 61 | 1.961 | 64 / 88 / 40 |
| transition_bias | 1.920 | **1.804** | 141 / 9 / 42 | 1.936 | 78 / 91 / 23 |

Additional 25th/26th strong loaded point with all original weak measurements retained had nearly identical outcomes as A (for transition_noise: A=1.8203, add1=1.8203, add2=1.8210 mean µm). Thus more strong samples alone do **not** substitute for downweighting contaminated first-contact data in this particular simple least-squares estimator.

**Decision:** A hard global deletion still cannot be justified: quiet/other geometry may require transition points, and the original broad corpus favored A. But a **single selectively removed weak point** can help strongly when onset measurements are contaminated; deleting two in this follow-up did not. The plausible next step is a *quality-aware robust hinge* that retains the raw samples for contact safety and full-curve validation yet limits an identifiable outlier's influence in parameter fitting, without changing maximum load or adding samples above 24. Such an estimator must be proved on physical clean and dirty traces, actual timestamped ADC/firmware and complete HBS callers, with no silent acceptance of spurious filament contact and no weakening of 2-free/3-loaded support or guards. A raw force cutoff alone is not a robust contamination detector, and a clean apparent line can still infer the **filament** contact rather than true metal contact.

Reproduction: conversation artifact `/mnt/data/zscan-measurement-redistribution/sabber_followup.py` and `sabber_followup_records.csv` (when available in the active runtime). Full code and compact data summary committed in this archive alongside this note.
