# Fit-point selection: exclude transitional load from slope, retain full-trace validity

2026-12-05 discussion following mechanics review. This is a **candidate experiment**, not an implemented firmware change or an improvement claim.

## Live selected algorithm

`Repetier/PressureMeasurement.h` `ProbeTrace::advanceFit` evaluates independent free-plateau / loaded-suffix intersections, then refitted constrained hinge knots; `regression(split,0,...)` uses **every point in the candidate's loaded suffix**. The baseline competitor and full-curve SSE use the whole trace. The publisher requires at least two strictly free and three strictly loaded positions and refuses no-kink and tied ambiguous minima. There is no deliberate exclusion of marginally loaded points when estimating the slope.

## Hypothesis

Some beds have a curved transition near first contact (surface microtopography, local polymer compression, viscous or viscoelastic settling) and a more linear loaded regime. Early weakly loaded samples can bias the fitted loaded slope and hence the extrapolated zero-force intercept. The owner suggests fitting slope from sufficiently loaded points only, while retaining physically meaningful free measurements and refusing under-supported traces.

## Controlled alternative

For each candidate transition independently, fit a free plateau from actual free points and a loaded slope from stronger loaded points (for example exclude 0,1,2 marginally loaded coordinates or select points by a *dimensionless* fraction of observed excursion). Recompute candidate intercept by extrapolating the strong-loaded line to the free plateau. Evaluate **full-trace** residuals and no-kink/affine competitors, not the trimmed subset alone, so discarding an inconvenient transition cannot manufacture a valid fit. Require at least three remaining distinct loaded coordinates with adequate coordinate span and retain two free positions; mark otherwise unsupported, not successful. Avoid a raw-digit threshold that implicitly assumes same stiffness across different beds. Compare candidate-knot ambiguity under full trace and avoid a second permanent production algorithm.

Because the candidate's loaded suffix and free plateau vary with the knot, trimmed-slope selection should be checked for self-consistency. Any deviation from the existing global least-squares estimator loses a general guarantee of minimum full-trace SSE; judge on holdout **geometric truth, accepted-vs-rejected outcome, force peak, and repeatability**, not only a selected fit loss.

## Recommended experiment

1. Preserve exact baseline outputs and safety cases from tests/scan-beta-dynamics.py and existing 10x10 HBS caller harness in archive `zscan/2026-12-05/noise-availability-253946ca`.
2. Run an offline, non-shipping alternative on exactly the same timestamped (z, mean-digits) traces with varying stiffness (including compliant bed in series), varied nonlinear transition widths, relaxation and low-force noise.
3. Sweep no exclusion versus one/two marginal points and fraction-of-load trims; ensure the point-span and 3-loaded/2-free requirements are met. Do not select on test cases later used for validation.
4. Use held-out repeated meshes with spatially variable stiffness and nonlinear deformation. Record absolute geometric bias, between-scan mesh shape and tilt, PTV, false accepts, retries, peak compression and time.
5. Adopt a change only if actual benefit exceeds implementation, linked Flash/SRAM/stack, and CI proof costs while preserving current safety and rendering. Task0032 owns combined integration and exact linked qualification.

Key risk: most compliant or heavily relaxing traces may have only a handful of strong loaded samples. Discarding transition points can *reduce* success rate, even when it improves slope on idealized accepted points.

No production modifications were made.
