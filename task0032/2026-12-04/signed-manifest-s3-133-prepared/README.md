# Prepared Task0032 signed manifest service-deficit lemma (2026-12-04)

**PREPARED / independently controlled host arithmetic, not integrated and not release-qualified.** Source reference `236a7e21a66b5ec96d0d29c254c1f22268b6a93b` (S3.133). Its exact canonical #1868 audit has reported a failed step; its job is still running at preparation time and the complete failed-job log is not yet available. Repair and qualify the exact integration image first. This package is independent off-device mathematics; no S3.133 service or binary transfer is claimed.

Owner clarification: Z remains fixed at 16 microsteps. Keep separate ZCMP/scan/UI/microstep work outside the Task0032 production write scope. The step-domain proof below does not depend on the selected Z resolution.

## Why this step matters

The existing dense signed epoch contract in `tools/task0032/e-service-admission.py` combines a uniform minimum first-store gap with an absolute ratio cap. It can reject a sparse E stream merely because its faster XY primary slots could hypothetically all produce E. It also cannot distinguish finite transient E bursts from a sustained overload. The delayed-refill nominal-chain lemma already preserves an ordered, complete immutable geometry manifest and a compressed lower E chronology. Reuse that chronology; do not build a second timing model or infer the missing independent E service from the desired backlog.

## Lemma: signed excursion minus independently bounded service

Use integer CPU cycles, half-open windows and normalized Q23 residue, U = 8388608. At any first-store window the nominal events are consecutive indices i..j of the full manifest (or its executed terminal prefix). Actual first-store separation dominates the existing compressed lower timeline T. Arbitrary nonnegative publication and starvation delays preserve that inequality. Preserve the existing queue-anchor, slot completion and no-early-compare premises.

For a chosen sign s and dynamic ratio 0 <= r <= R <= U, assign each matching nominal event weight 1+R/U, and each opposite event weight -1. The signed sum of base plus ECMP over complete transactions is at most ceil(sum of these rational weights). This follows by telescoping the normalized residue; unfavorable ratio terms cannot increase the signed sum. Charge at most two extra atomic stores for split transaction cuts at the window ends, and no such charge when R=0. A window containing no first store can contain only the boundary extra charge. This concerns SIGNED net, not absolute additions, compare invocation demand or direction mutation demand.

For a nonnegative service slope m, define D(m) as the maximum of zero and the weighted contiguous sum minus m*(T[j]-T[i]). Every actual window containing those events has length t >= T[j]-T[i], even with delayed refill. If the independently justified integer pulse service S satisfies S >= max(0,m*(t-H)) in the eligible epoch, then net-S is at most min(ceil(D(0)),ceil(D(m)+m*H)) plus the split-store charge. The zero-rate bound uses S>=0. For the other bound, ceil(a)-ceil(b)<=ceil(a-b) and S is an integer; use the actual length t and the lower span. This is safe even if a finite burst exceeds the service slope. It does not prove that infinitely repeating that manifest is admissible.

The exact maximum on the LOWER chronology uses an ending-at-event recurrence x'=max(w,x+w-m*gap). Within a constant-weight and constant-gap run, x after k additional events is max(w,x+k*(w-m*gap)), since x>=w. The sequence is monotone, so its maximum is at an endpoint. Query the existing NominalChainEnvelope.prefix for join/inner gaps; no enumeration or storage of physical steps is necessary. Work is O(number of manifest segments * log(number of segments)) and memory is O(number of segments), including the existing compressed chain. All arithmetic is exact rational/integer.

## Application to Q and P, with explicit admission premises

P is signed physical pending debt; L is the nonnegative Advance lead, bounded independently by Lmax; Q=P-L. Consider each maximal constant-sign high-debt interval with |P|>=2. Immediately before its crossing publication the pending projection in that sign is <=1 (possibly very negative on a large reversal), or at initial entry bounded by the independent initial carry. Service cannot create such a crossing. Let C=max(1,initial carry). At every prefix before exit, all completed physical pulses have that sign, and lead variation telescopes. With the sign-specific deficit bounds Dplus/Dminus derived above, Q<=C+Dplus and Q>=-C-Lmax-Dminus. At |P|<=1 the same inequalities hold directly. Hence P lies in [-C-Lmax-Dminus,C+Lmax+Dplus]. These statements include cuts between nominal and extra stores; do not omit a known initial split outside the declared manifest. Resets, inhibition, tool/calibration changes or other base publications are outside the epoch contract.

H MUST include the publication-to-effective-arm prefix, possible initial direction/cooldown and old-compare wake, endpoint convention, and all terms required by the independently proved service bound. A zero-rate fallback needs no service curve. Every eligible epoch needs the actual compatible lower service, not a measured average. The conditional two-step reservation test is Qupper<=16382 and Qlower>=-32765; a failing sufficient test is not evidence of actual overload. Retry delays can only lengthen the nominal lower chronology. Do not select a mechanical tolerance, rate, cadence or packing group from capacity alone. Q/steps-per-mm and P/steps-per-mm describe different tracking errors. A held opposite singleton still has no finite wall-age guarantee.

## Exact-source local controls

The adjacent `advance_arrival.py` is the verbatim class slice (lines 231–339) from the above reference, full Git blob f754aad41d6830f27e76d511eb01a35a087b6850. Its 4937-byte SHA256 is 49242bdc82aac955f8c596c2cc6e9547d7867299b556dc50f9417e8f2c009f20, independently checked against the GitHub-returned text. This is an archival source excerpt, not a second shipping analyzer. The prepared `signed_manifest.py` and `check.py` were executed with Python 3 and assertions enabled. Retained actual result:

- 9600 compressed objective comparisons against independent explicit contiguous enumeration.
- 2012714 atomic-window inequality comparisons with dynamic Q23 ratio, signs, sparse E, delayed publication and arbitrary half-open cuts.
- 1299337 synthetic eligible-prefix checks, with variable lead, initial carry and sign, using an abstract server that satisfies the selected integer lower service; no claim that AVR satisfies this synthetic service.
- 3 full-width or empty-manifest cases, including 2147483647 E events without materializing those events.

Reproduction: execute the adjacent check.py in its directory with Python 3 and assertions enabled. No dependencies beyond the standard library. The actual tests use seeds and source excerpt retained here. Before integration, review and add the lemma to the existing NominalChainEnvelope/analysis consumer; do not maintain parallel production calculations. Retain all old tests and existing demand fields.

## Diagnostic examples (not production limits)

Use the qualified S3.132 RF2000v2 conditional static pending-selection cost 5804 cycles and vector own allowance 283 cycles (archive: flag-to-rearm 6096 including the 9-cycle near enable prefix). With interval 40, B=D=8775 cycles under the prior service accounting. For illustration ONLY, assume a separate 1000-cycle arm bound and 1-cycle endpoint allowance: m=1/8775, H=36101, R=419430, Lmax=99, initial carry 0. No proof of the assumed arm bound or mechanical lead/tolerance follows here. All manifests below use primary period 3200 cycles. Tuple fields are (primary slots, E slots, sign); omitted period is 3200.

| Ordered manifest | Q lower | Q upper | abs(P) upper |
| --- | ---: | ---: | ---: |
| (10000,2000,+), (2000,0,+), (10000,2000,-) | -108 | 9 | 108 |
| (10000,2000,+), (200,200,+), (1000,0,+), (200,200,-), (10000,2000,-) | -245 | 145 | 245 |
| 1000 one-slot dense segments alternating + and - | -108 | 9 | 108 |
| (10000,10000,+) | -102 | 6861 | 6960 |

The same dense slope 1.05/3200 exceeds 1/8775 in all four examples if nominal geometry is ignored. The finite signed result instead separates sparse flow, short bursts and dense overload. The last row is a finite-manifest capacity implication, NOT a sustainable-rate approval; the debt increases with the length of dense demand. Absolute compare demand and lead mutation work remain independently charged.

## Resumption

Inspect exact S3.133 failure logs and repair the actual issue before any functional integration. The prepared result is not qualification of S3.133. Independently establish real planner/refill, all-epoch E service, physical lag, foreground progress, complete joint IRQ/stack/resource/P0 gates and smallest sustainable physical grouping. Only then select production admission and close combined Task0032/0039. Preserve `releaseProof=false`, no flashing or hardware experimentation.
