# Conditional zero-correction X/E chain: remaining Timer1 work

Scope: fixed ready ordinary X/E queue, no foreground CMP publication,
zero correction target/applied position, no Z slot, no direct/control
owner, no suspend/reset/refill/abort, no temporary TOP wrap or stale
pending compare. Not a general print admission certificate.

The remaining disjoint class consists of long continuation, empty-tail
idle and E admission/retirement wait (the latter may include the final
nominal slot). In the absence of CMP splitting or a stale compare,
stepperWait implies the preceding TOP was at least 32768. Every such
release follows a long chunk, so successive long releases are spaced
>=32769 clocks. Empty-tail idle returns TOP >=3000; E wait returns
TOP >=512 (or 1000 for retirement). Successive releases of each of those
classes are spaced >=3001 and >=513 respectively. With no overlapping
Timer1 vectors and no compare before previous RETI, at most one
intersecting carry-in plus ceil(window/minGap) arrivals per class.
Classify actual linked vectors by entry state and linked class tags;
assert the applicable TOP and zero correction ledger, and compare
half-open window counts with independent bounds. Classifications
themselves are not arrival assumptions.

Advance signed q=pending-lead. Lead publications leave q unchanged;
each physical E pulse moves q one toward -lead, and base/ECMP
publications change q by signed one. From reset, with complete prepared
chain positive/negative base totals bounded by twice corresponding
nominal E counts (no ECMP production bound assumed), q always lies
[-negativeBase-maxLead, positiveBase]. If positiveBase<=16382 and
negativeBase+maxLead<=32765, even a two-step reservation cannot be
rejected, independently of E service. Advance also has no nominal E
retirement wait. These are sufficient conditions for this fixture, not
a new chain-length or speed restriction. Otherwise retain all E wait
arrivals. Non-Advance always retains E wait arrivals.

Compute same-image upper costs for remaining linked classes: exclude
directExecutor/directEnergyPlan (no direct owner), motorWake/directionUpdate
(no activation or rearm), advanceLead (retry before lead update, suffix
wait before finish, no lead on idle tail). Exclude queueExecutor only
for long continuation and idle dispatch. All fixture tags are checked
against these source predicates. No pruning of data-dependent paths or
inference from observed cost maxima. Add the independently charged remaining work to the prior
refined plan/transition cost. All global workload fields remain
unknown and releaseProof false. Idle tail overcharged across active
windows; phase-specific charge and no-CMP state-specific CFG remain
optimization opportunities. Nonzero correction targets, interruption
and general refill require separate arrival proof. E mechanical tracking,
foreground and real all-IRQ response remain open.

Local arithmetic regression, using delayed entries and variable vector
lengths with release spacing and no overlap: 8400 half-open windows and
59593 signed debt transactions passed. Full canonical linked regression
and native pair qualification are still required.
