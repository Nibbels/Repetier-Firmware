# Z-scan contact-point mathematics and mechanical interpretation

**Selected method (2026-12-05):** one all-point, continuous-knot hinge fit
followed by the existing physical-clearance and quality guards. Do not equate
an idealized numerical intersection with a direct measurement of metal-on-bed
contact. The executable definition is
[`ProbeTrace`](../../Repetier/PressureMeasurement.h), called from
[`ScanProbe`](../../Repetier/ScanProbe.cpp). The
[decision and experiments](contact-fit-evaluation-2026-12-05.md)
document why alternative estimators were not selected.

## 1. Signs, coordinates and what is being estimated

During the selected scan the nozzle is first compressed into the bed and then
**withdrawn monotonically** while successive, settled DMS windows are
captured. The signal falls under compression. The trace's C++ representation
reverses capture order so its regression coordinate increases **into** contact:

$$
x_i = Z_{\mathrm{last}} - Z_{\mathrm{reverse}(i)}, \qquad
y_i = D_{\mathrm{last}} - D_{\mathrm{reverse}(i)}.
$$

Here Z is in **physical Z motor steps**, D is the corrected DMS code in
**digits**, and last refers to the final, confirmed-free capture. Thus x
increases in the loaded direction and positive y indicates compression relative
to the final sample. The local point baseline, ADC window means and fitted
free-plateau offset are related but **not interchangeable**. Actual motor
position and the calculated contact mark remain separate.

The selected idealized model is the *hinge*:

$$
\widehat y_i = b+k(x_i-c)_+,\qquad
(u)_+ = \max(0,u),\qquad k>0.
$$

- b: value of the nominal unloaded plateau relative to the final sample,
  in digits. It need not be exactly zero.
- k: local loaded DMS slope in **digits per motor step**, not force in N/mm.
- c: fitted onset coordinate in the reversed, compression-increasing frame.
- The reported physical machine-Z contact is
  \`Z_contact = Z_last - c\`, rounded to the closest motor step by the
  selected implementation.

On a locally linear loaded branch, a loaded sample at x_r with force-like
reading y_r gives:

$$
c=x_r+\frac{b-y_r}{k},
\qquad
Z_{\rm contact}=Z_{\rm loaded}
  +\frac{L_{\rm loaded}-b}{k}
$$

where L uses the corresponding signed compressive reference and the same
coordinate units. These are **equivalent ways of describing the line/plateau
intersection**, not a requirement to observe a physically zero-force ADC
conversion. A reading at a fixed force threshold is *not* an independent
geometric height: in a simple line, its displacement from first contact
depends on the **local** slope, approximately \`load/k\`.

For example, 1000 digits of compression would correspond to 8 µm at
125 digits/µm but 20 µm at 50 digits/µm; treating either measured position
itself as the contact point would imprint differences in surface compliance
onto the mesh.

## 2. How the actual C++ fit searches for the intersection

The captured points are ordered in the reversed coordinate
\`x(0)=0 < x(1) < ...\`. The fitted curve is not an arbitrary pair of lines
with an unconstrained gap.

### Interior candidates

For each candidate split s between the free prefix and loaded suffix, compute
the free-plateau mean and a centered regression on the *loaded* suffix:

$$
b_s=\frac{1}{s}\sum_{i<s}y_i,
\quad
k_s=\frac{\sum_{i\ge s}(x_i-\bar x_s)(y_i-\bar y_s)}
            {\sum_{i\ge s}(x_i-\bar x_s)^2},
\quad
a_s=\bar y_s-k_s\bar x_s.
$$

The intersection of the free constant and loaded line
\`y=a_s+k_s x\` is:

$$
c_s=\frac{b_s-a_s}{k_s}
  =\bar x_s+\frac{b_s-\bar y_s}{k_s}.
$$

An interior candidate requires positive slope and an intersection inside
the split's intervening interval. This limits a candidate to a geometrically
consistent free-to-loaded transition.

### Constrained boundary candidates

The source also tests knots exactly at captured X coordinates. For a fixed
candidate c, put \`h_i=(x_i-c)_+\` and solve the centered full-trace least
squares:

$$
k_c = \frac{\sum_i(h_i-\bar h)(y_i-\bar y)}
            {\sum_i(h_i-\bar h)^2},
\qquad
b_c = \bar y-k_c\bar h .
$$

All candidates are compared by their **full-trace** squared residual:

$$
\mathrm{SSE}(b,k,c)
 = \sum_i [y_i-b-k(x_i-c)_+]^2 .
$$

The best hinge must outperform a constant model and a full affine/no-kink
line by the source's floating-point tolerance. Ambiguous equally good
spatially distinct knots, nonpositive slopes, insufficient support and
out-of-range heights are refused. At least **two strictly free and three
strictly loaded coordinates** are required. The source also preserves
specific candidate enumeration and tie-handling order. The calculations
are advanced cooperatively by the foreground dispatcher, not run as an
uninterruptible global nonlinear optimizer.

**Important distinction:** a lower SSE computed *after discarding selected
samples* is not evidence that the final geometric Z is more accurate.
The correct comparison uses an independent geometric truth and retains
the original full-trace, constant/affine and safety checks.

## 3. Why weak loaded points can help or hurt

A shallow first-contact reading might contain filament-residue stick/slip,
surface texture, compressible coating, electrical noise or a transient baseline
change. Its **statistical error** may be larger than that of deeper points.
However it also constrains the position of the change in slope.

For independent constant-variance noise with standard deviation σ on the
*loaded branch only*, the approximate ordinary-least-squares slope variance is:

$$
\operatorname{Var}(\hat k)
 \simeq\frac{\sigma^2}
 {\sum_{i\in\mathrm{loaded}}(x_i-\bar x)^2}.
$$

This formula **does not apply directly** to correlated ADC windows,
position-dependent contamination, geometric nonlinearity or fit-selected
loaded/free memberships. It nevertheless explains why **loaded coordinate
span**, not just the number of loaded samples, matters. Three tightly
clustered loaded coordinates can be substantially less informative than a
longer, well-spaced line.

For a centered loaded reference \`(x_r,y_r)\`, linearizing
\`c=x_r+(b-y_r)/k\` gives:

$$
\delta c \approx
 \frac{\delta b-\delta y_r}{k}
 +\frac{x_r-c}{k}\,\delta k .
$$

The covariance of these terms also matters. As the reference point moves
farther from the transition, a given relative slope error \`δk/k\` creates
a larger *height extrapolation* error. For an illustrative 30 µm
lever arm, 5% systematic slope error can contribute about **1.5 µm**
to the inferred contact coordinate, before baseline and other errors.

This creates a real trade-off: excluding transition points can improve
loaded-line purity, yet degrade contact-location observability. Neither
"always include weak points" nor "always discard them" follows from
linear regression theory alone.

## 4. Why deeper, straighter points need not locate the first touch

Consider a deliberately nonlinear *synthetic* onset law with geometric
metal contact c and penetration \`d=(x-c)_+\`:

$$
L(d)=K\{d-w[1-\exp(-d/w)]\},
\qquad w>0.
$$

At d=0 the load and initial tangent are zero. At d much larger than w,

$$
L(d)\approx K(d-w).
$$

A regression of **only the strongly loaded, apparently straight points**
therefore extrapolates the load-zero intersection to approximately
\`x=c+w\`, *not* the true contact \`x=c\`. A fit including the curved
transition may have a better chance of constraining c, even if its loaded
slope is slightly less steep or its full-trace residual is larger. The
shape parameter w is **not a measured RFx000 property**; it is a
counterexample to the idea that an excellent deep-contact line always
intersects at the physical metal-touch position.

Conversely, an isolated contaminated early point may bias the original
hinge; dropping exactly that point can help. A filament smear can also
produce a coherent *new* early contact branch, in which case every
simple linear fit might produce a repeatable, wrong contact height.

## 5. The proposed two-pass crosspoint refit and its risks

The owner's hypothesis is specific:

1. Fit plateau and loaded line against **all** initial observations to
   obtain \`(b0,k0,c0)\`.
2. Locate observations closest to the **fitted** initial crosspoint c0.
3. Remove one or two of those *from the second regression only*.
4. Recalculate both the free plateau \`b1\` and loaded line
   \`y=a1+k1 x\`, then intersect them again:
   \`c1=(b1-a1)/k1\`. **Do not freeze c0** while changing only k.
5. Check loaded/free support, span and full-trace consistency; do not
   erase the omitted raw evidence or bypass independent protections.

This is materially different from preemptively deleting the first
weak-force coordinate or physically taking fewer measurements. The
selection is nevertheless *endogenous*: noisy c0 controls which points
are dropped, and the same noise affects the second fit. The removal
itself can increase variance or leave a line fit with inadequate spatial
support. A second fit is not mathematically guaranteed to improve the
intersection; it can undo some of the first fit's geometric constraints.

A residual-based robust fit is a different hypothesis: it would test
whether a reading is **inconsistent with the curve**, rather than simply
near the crosspoint. An estimator cannot tell a coherent filament-contact
curve from the real metal surface based on force alone. Neither
alternative is a shipping mode.

## 6. Mechanical compliance, relaxation and peak-force caution

For two ideal linear physical springs in series under the same contact force,
a mount with stiffness K_m and bed/surface with K_b gives

$$
\Delta Z=\frac{F}{K_m}+\frac{F}{K_b},
\qquad
K_\mathrm{eff}
 = \left(\frac{1}{K_m}+\frac{1}{K_b}\right)^{-1}.
$$

If the effective force-to-digit conversion is G digits/N then the
approximately linear **DMS** slope is
\`S_digits_per_um ≈ G * K_eff_N_per_um\`.
A more compliant bed therefore tends to lower the observed force
increase per commanded step and may reduce a modeled peak load. It can
also deform locally or permanently. Different surface compliance can
change the slope **within one curve**; no universal stiffness coefficient
can convert a fixed-force trigger directly into a reliable mesh height.

A simple *research-only* standard-linear-solid (SLS) model with memory q
can be written as

$$
L=K\max(0,d-\alpha q),
\qquad
\dot q = (d-q)/\tau,\qquad
\alpha=1-f.
$$

For a fixed penetration d and initial q=0,
\`q(t)=d(1-exp(-t/τ))\`, so the transient force-free boundary shifts
by \`α q(t)\`. For d=40 µm, α=0.5 and 100 ms hold, the modeled
shift is approximately **14.9 µm** for τ=73 ms or **7.55 µm**
for τ=211 ms. This is a shift of the model's zero-force boundary,
**not an observed output error** of the whole fitted scan. It shows
why static geometry, force-free coordinate and dynamic unloading
must remain distinct.

The owner's three downward 1-kg load trials imply only a *conditional*
gain of roughly 147–173 digits/N if it transfers to upward nozzle
loading. Even with plausible DMS symmetry, upward-load and
force-versus-displacement calibration are open. At the hypothetical
8000-digit relative load this maps to about 46–55 N, not a certified
safe nozzle force. A nominal Volcano 0.4-mm nozzle flat (1.0-mm outer
tip, 0.4-mm bore) has an ideal annular area of about 0.66 mm², giving
roughly 70–83 MPa **if fully and uniformly engaged**. Actual first
contact, hot Pertinax and coatings may experience much greater
local pressure and lower indentation strength.

The current approach budget uses
\`min(relative_headroom_8000, absolute_headroom_10000) - 512\`
digits and a historical **131072 digits/mm** displacement model.
At 8000 Z steps/mm it may admit 457 steps ≈57.125 µm from an
unloaded reading; *if the entire move were engaged* at 150
digits/µm, that is about **8569 digits** before a new ADC reading.
This is a conditional calculation about the design ratio, not
evidence that a real bed is this stiff or that an actual scan exceeds
the guards. Existing sensor and motion protection must stay intact;
neither a nominal 12000-digit gauge anecdote nor the simplified
bed-spring model licenses deeper/higher-force scanning.

## 7. Numerical and experimental scope

The archived [2026-12-05 evaluation](contact-fit-evaluation-2026-12-05.md)
contains the A–F decision including the special case where option F
improves the error tail. All quoted estimator results there use an
**independent Python/double-precision approximation**, not a source-linked
AVR fitting/ADC replay. The synthetic 24-point grids contain
**7 free, 1 exact contact, 16 loaded points** *by construction*;
they are not the real firmware's occupancy. The implemented fit's
minimum is only 3 loaded / 2 free, and its maximum capture is 24 total.

Real, temperature-dependent **upward nozzle** force-versus-Z curves,
nozzle residue history, actual fit support distributions and physical
contact truth remain unmeasured. Neither this model nor the offline
estimator selection closes first-layer accuracy or physical indentation
safety. Do not change the selected firmware solely on this analysis.

Related: [actual scan/capture](scans-and-persistence.md),
[DMS load observations](empirical-load-observations.md),
[filament coupling and drift](filament-coupling-and-drift.md),
[finite synthetic dynamics](beta-community-comparison.md) and
[archived mechanical stress witness](https://github.com/Nibbels/Repetier-Firmware/blob/752a91492b15f71bfcea8480b1bc3348c59f80da/zscan/2026-12-05/mechanics-approach-envelope/NOZZLE_AND_CONTACT_FIT.md).
