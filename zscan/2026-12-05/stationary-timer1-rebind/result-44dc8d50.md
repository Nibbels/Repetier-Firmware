# Stationary fit: exact Timer1 result and next binding

Canonical 44dc8d50: workflow 47465386201 / job 145500760414 completed successfully.
Artifact 15909701031, SHA256 93472b157f18bbeec20fae22d5511d47c06a19715a8f3beede12a7d6cbe6bcc6.
Exact DWARF field offsets match the assumed stationary state, including
scanInProgress_=40 (false outside guarded direct moves). The earlier conditional
walker had explored both values; it did not assume true. All 108 disjoint
healthy Timer3 flag/mask combinations per board yield 729 own body cycles.
RF1000/RF2000/RF2000v2/X44: T1 response 2105/2356/2356/2205;
COMPB flag-to-return 3714/3969/3969/3809, all below 4032.
No moving-to-idle transition, entire foreground or release proof.

Next: bind latest green 2d3b1643 (canonical #1920, native #356, supplemental #876);
archive exact full JSON via compressed log. Test stronger conditional response
lemma and export exact ADC endpoints/cost information. Preserve fail-closed
numerical equivalence check. Do not treat the additional analysis as accepted
until execution and review. Production branch unchanged.
