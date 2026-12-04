# Exact queue-junction cost on the RF2000

`d0110003d92a298bbbdb5f8224eb3ed8267e145c` is the source baseline. The comparison uses actual linked recovery builds and the 96-part subdivision described in `../rf2000-transport/transport-profile-s137.tar.xz`. All variants retire 96 moves, exactly three net E steps and zero residual debt with no internal stops. `result.json` records exact ELF identities, workload identity and separate planner, ACK and physical measures. `bothInlineQuantizer` allows the compiler to inline the shared quantizer. The reference reuse experiment keeps that function out of line.

The energy test uses two rounded binary32 products. Once clipping is necessary, floor(sqrt(energy)) is strictly below the requested integer rate and vMax. For all candidate speeds between admitted and rejected endpoints, truncation of the resulting nonnegative finite float gives a rate at most the root exactly when that float is below the exactly representable integer root+1. Checking this threshold removes a conversion and a square per probe. The bounded neighbouring probes only refine a known bracket. The retained binary search finds the same last admitted float if the initial estimate is inaccurate. The two bounds move monotonically and a probe is incremented or decremented only strictly inside the bracket.

For each stationary-tail junction the already prepared previous entry rate and the two new quantized endpoint rates suffice. A zero on either side still forces a common stationary junction. Direct and guarded moves keep their own rate preparation. Public artifacts retain source diffs and the exact profile comparison. The combined patch names the two retained primary rates `exitRate` and `entryRate`; those local variable names changed after the measurement.

The 46 clipped inputs in the existing linked AVR cap oracle fall from a mean of 6,167 clocks to 3,819 clocks. The measured stack high-water mark inside that call falls from 71 bytes to 59. In the central 48-ACK interval, exclusive planner clocks fall from 1,739,889 to 1,526,793 with both changes. End-to-end accepted wire rate on all 96 commands rises from 5,645 to 5,951 B/s. Free inlining gains another 37 B/s but costs 312 additional flash bytes on the RF2000. Flash and SRAM results for the recovery builds appear in the JSON.

`fallback.cpp` independently checks 279,552 inputs, including 13,954 clipped cases where the initial hint lies outside the open interval. `compare_profiles.py` compares the complete seeded output for 40,000 slots on two checkouts. Both the output and its next larger representable speed must respect the exact boundary where clipping occurs. These are simulated workloads and sampled costs.

```sh
g++ -std=c++11 -O2 -I /path/to/checkout/Repetier fallback.cpp -o /tmp/rfx-fallback
/tmp/rfx-fallback
python compare_profiles.py /path/to/before /path/to/after
python linked_caps.py /path/to/after before.zip after.zip
```
