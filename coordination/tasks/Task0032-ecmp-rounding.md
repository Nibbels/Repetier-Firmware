# Task0032: complete positive-normal ECMP arithmetic proof

## Result and scope

For the valid automatic bed-fade domain below, the reviewed linked AVR
instructions publish an integer Q23 ECMP ratio in **[0, 419430]**, inclusive.
The upper value is attained, for example, by ordinary rise 1 and fade span 20.
This is a full-input arithmetic argument. The 701 conversion inputs and 637
geometric pairs per image are additional linked regressions, not its proof.

The proof closes the previously conditional **actual AVR helper rounding**
premise in `Task0032-ecmp-fade-S3.103.md`. It does not prove E arrival,
service, lag, combined interrupt response, sustainable rate/group policy,
whole-firmware safety, stack bounds, or release readiness. It depends on
the separately established [actual mesh/calibration owner invariants](Task0032-mesh-ownership.md).
No firmware change or new runtime clamp is required.

The independent read-only audit used canonical #1825's archived images.
The sole production worker separately establishes byte identity when
carrying this result to a newer host-only checkpoint. Re-run the helper
fingerprint check on any newly qualified image. A compiler/helper change
requires fresh review even if the finite regressions pass.

## 1. Precise admitted domain

Let `U = 2^23 = 8388608`, `R = meshMax - meshMin`, `r = meshMax - depth`,
and `F = fadeEnd - fadeStart` as mathematical integers.

The premises are:

1. Mesh extrema and interpolated depth are signed16 values, ordered and
   convex: `0 <= r <= R <= 65535`.
2. The selected automatic fade is exactly `F = 20 R`. The valid
   near-bed fade-start and this addition are representable in signed32.
3. Ordered layer endpoints are signed32. Their mathematical span `L`
   satisfies `1 <= L <= 2^32 - 1`. An actual first/final crossing satisfies
   `0 < O <= L` for its overlap `O`.
4. The mesh remains valid at use under the actual calibration, loading,
   invalidation and publication owners. This is a separate caller proof;
   raw setters divorced from their real callers are not a counterexample.
5. ABI zero register `r1` is zero on helper entry, as required by the
   linked AVR calling convention and checked by the linked regressions.

The source establishes the crossing order before unsigned subtraction:
first crossing has `previous < fadeStart < current`; final crossing has
`previous < fadeEnd <= current`. Therefore the unsigned32 differences
equal the mathematical differences, including spans between negative and
positive signed endpoints. No signed32 subtraction overflow is needed.

For `R = 0`, `r = 0`; the source guards return zero ECMP. Negative nominal
Z, zero/nonpositive rise and other source zero branches likewise publish
zero. The nonzero arithmetic paths have:

| Path | Numerator N | Denominator D |
| --- | ---: | ---: |
| Ordinary fade | r | 20 R |
| First/final crossing | r O | 20 R L |

In both cases `0 < 20 N <= D`. Products are formed exactly as unsigned64
before conversion. Their complete maxima are:

- `N <= 65535 (2^32 - 1) = 281470681677825 < 2^48`.
- `D <= 20*65535 (2^32 - 1) = 5629413633556500 < 2^53`.

Ordinary numerator is at most 65535, denominator at most 1310700; both
are below 2^24, so their positive 32-bit-to-binary32 conversions are exact.
Crossing conversions require the full rounding proof below.

This domain does **not** apply to a fabricated `Geometry` with unrelated
fade span/extrema, `rise > relief`, `overlap > layerSpan`, a stale invalid
mesh, or arbitrary direct helper arguments. General
`ExtrusionCompensation::prepareRatio` deliberately also supports larger
ratios up to 1.0, including retained 100% synthetic stress cases. The
automatic-fade theorem does not change or remove those cases.

## 2. Image identity and reproducible companion

Archive `reference-canonical-1825.zip` SHA256:
`220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`.

| Board | ELF SHA256 |
| --- | --- |
| RF1000 | 205e7340d29d1e7bfdff86b42e318eab5ca6925ab73784243c0f8cd98b5f53c4 |
| RF2000 | bcecd5231fdde814fe315b7d4a98b7b8cbb98e226637e57ee243097b21fc4949 |
| RF2000v2 | ef8fc1559732db4a4660d448ffd672b9003bcc0204bb62f23d29790824829374 |
| RF2000-X44 | 95347be10a5d13b78c11004f5015ce9c9372a304bb8fdc0ab8b361fa1dbbb4e1 |

`tools/task0032/ecmp_rounding_proof.py`, invoked by the canonical linked
Advance report as `ecmpRoundingProof`, checks the disassembly instruction bytes against
the same archive's HEX image, checks the seven complete reviewed blocks
against fixed SHA256 fingerprints, and compares all four normalized
instruction streams. Only absolute CALL/JMP destinations are normalized
to their exact target symbols; instruction offsets, lengths, mnemonics,
relative branches and all other operands remain in the fingerprint.
The gate additionally binds internal entries to their reviewed relative
offsets: `__floatsisf` at unsigned32+0x04, `__divsf3x` at division+0x28,
`__mulsf3x` at multiplication+0x26, `__fp_splitA` at split+0x10,
`__fp_zero` at split+0x44 and `__fp_szero` at split+0x46. A changed label
position cannot silently retain a symbol-normalized proof identity.
The multi-entry blocks use explicit semantic start/end symbols, not potentially
overlapping assembler `.size` metadata. The standalone `lround` block is
bounded by its independently reviewed 102-byte length, with an additional
exact ELF symbol-size assertion. This retains the original full instruction
fingerprint when an unrelated helper (such as `round`) is linked after it.
The regression `tests/task0032-ecmp-rounding-boundary.py` preserves the actual
RF1000 #2450 boundary and mutation controls.

The canonical report retains the separate existing integer/rational linked
helper oracle as `ecmpFloatHelperCases`; it is not replaced or weakened.
The added proof field records the raw helper hashes, block addresses, fixed
review fingerprints and complete finite abstractions. Original independent
review inputs, `check_rounding_proof.py`, `result.json` and `reviewed-*.txt`
are retained with the checkpoint evidence. No local AVR compiler is involved.

| Block | RF1000 start | RF2000 start | RF2000v2 start | X44 start | Bytes |
| --- | --- | --- | --- | --- | ---: |
| unsigned64 conversion | 0x3affe | 0x3c87c | 0x3c880 | 0x3b908 | 124 |
| signed/unsigned32 conversions | 0x3ab12 | 0x3c390 | 0x3c394 | 0x3b41c | 122 |
| division including dispatch | 0x3aea2 | 0x3c720 | 0x3c724 | 0x3b7ac | 228 |
| multiplication including dispatch | 0x3abd4 | 0x3c452 | 0x3c456 | 0x3b4de | 218 |
| final binary32 rounding | 0x3ace2 | 0x3c560 | 0x3c564 | 0x3b5ec | 34 |
| operand split and zero return | 0x3ad04 | 0x3c582 | 0x3c586 | 0x3b60e | 82 |
| lround | 0x3b122 | 0x3c9a0 | 0x3c9a4 | 0x3ba2c | 102 |

| Block | Normalized instruction SHA256 |
| --- | --- |
| unsigned64 conversion | a46540e02d3242c2bcd0625be91d2a5181420546f835226821d6455da0108dd0 |
| signed/unsigned32 conversions | cae6d8f35d99e2f677e1cd21f8ec0ac94bb8ef42feb9ef8547806dd72bf13245 |
| division | a582bde4b5860ba82afb4ce0d8b667b8fd9845496aed5b08a2059d193b783648 |
| multiplication | cacaf8c66ccdcf0f329334e36a1045d2fe74f778d527011dd95b53a582c2ca99 |
| final binary32 rounding | ac8d12b3bdb7357fa454a7ffcd2e30612ef09e80ad694842eb6b69df4bcff55a |
| operand split and zero return | 1754d653fca5d043d16f4e42c239b732b3c43cbb4336e9d1d0db4ac6ab3565ba |
| lround | 84e40a31f262bd570c5112752eedf3b8804ba9ecfab9806008e894f0f8f9e789 |

Addresses in the following proof are RF1000 byte addresses. The matching
normalized blocks transfer the same argument to the other three images.

## 3. Unsigned64 conversion: complete guard/sticky proof

The nonzero argument `x < 2^53` arrives little-endian in `r18:r25`.
`__floatundisf` at 0x3affe clears the sign T bit. At 0x3b000 the original
highest byte is copied to `r31`, then `r25` becomes 182 = 127+55.
Because `x < 2^53 < 2^56`, original `r25` is zero. Consequently the
right-normalization branch at 0x3b008–0x3b022 is unreachable for this
domain. This is a proven domain exclusion, not an untested branch.

### Byte normalization

0x3b028–0x3b03e repeatedly shifts the seven argument bytes left by one
byte until `r24 != 0`, subtracting 8 from the exponent each time. The
apparent `or r24,r23` is a move because `r24` was zero. MOV/LDI preserve
the zero flag used by the repeat branch. No nonzero byte is discarded.

For nonzero `x`, the loop needs at most six shifts: even a value in the
lowest byte reaches `r24` while the exponent is 134. Only an all-zero
argument can reach the subsequent exponent-126 zero-return branch.

After `k` whole-byte shifts, write the normalized integer as
`x 2^(8k) = H 2^24 + L`, where `H` occupies `r24:r21` and `0 <= L < 2^24`
occupies `r20:r18`. The top byte of H is nonzero.

### Sticky compression and remaining normalization

0x3b040–0x3b046 performs a full three-byte comparison of zero with L.
The final borrow is 1 exactly when `L != 0`; `sbc r20,r20` sets `r20`
to 0xff in that case, otherwise zero. Let this byte be S.

0x3b048–0x3b058 left-shifts `r24:r20` until the high bit of `r24` is set,
decrementing the exponent per shift. The number `t` of shifts is 0–7.
Because `t <= 7`, bits introduced by S never reach the retained 24-bit
significand `r24:r22`. Thus the retained significand M is the exact
truncation of the normalized input; compression cannot alter M or t.

For completeness, write the original guard byte as G (`r21`). The exact
guard after t shifts is

`G_exact = ((G 2^t) mod 256) | floor(L / 2^(24-t))`.

Its exact lower sticky is whether `L mod 2^(24-t)` is nonzero. The
compressed guard is

`G_compressed = ((G 2^t) mod 256) | (S >> (8-t))`.

The high bit of the remaining compressed sticky byte `(S 2^t) mod 256`
is set exactly when `L != 0`. Compression can change only the lowest t
guard bits, below the rounding bit. If L is nonzero, those altered bits
or the sticky bit still classify the discarded tail as strictly positive;
if L is zero they are all exactly zero. Hence the three possibilities
discarded tail below half / exactly half / above half are preserved.

The companion exhausts **261120 equivalence classes**: all t=0–7,
all 256 G bytes, all top-t-bit values of L, zero/nonzero remaining L,
and both significand parities. This is complete for the rounding decision:
all lower 24-bit values map into these classes, and the discarded
remaining field has at least 17 bits, so both representatives exist.
The class check corroborates the compression argument; it is not random
input sampling.

### Rounding and carry

0x3b05a tests the guard's sign bit. A clear bit returns the truncation.
If set, 0x3b05e–0x3b062 doubles the sticky and guard bytes. The guard
result is zero exactly for guard 0x80 with no sticky; otherwise it is
nonzero. Therefore:

- discarded tail below half: retain M;
- tail above half: increment M;
- exact half: 0x3b064 tests `r22` bit 0, incrementing exactly when M is odd.

This is round-to-nearest, ties-to-even. The addition at 0x3b068–0x3b06e
propagates through all three mantissa bytes and the exponent. If
`M + 1 = 2^24`, the three bytes become zero and the exponent increments,
which is exactly normalization into the next binade. The pack at
0x3b070–0x3b076 discards the hidden bit, interleaves the exponent and
restores positive sign. For the admitted integer range the unbiased
exponent is 0–52; neither subnormal nor overflow packing is reachable.

Thus `__floatundisf(x)` is the correctly rounded binary32 value for every
integer `0 < x <= 5629413633556500`. Zero separately returns zero.

## 4. Positive32 conversions are exact in the ordinary path

Ordinary rise is at most 65535 and ordinary span at most 1310700.
Both are positive integers below 2^24. At 0x3ab12 unsigned entry clears
T; signed entry 0x3ab16 records a zero sign bit for these positive values.
`r25` is zero, so neither the sign-negation path nor the nonzero-high-byte
right-shift/rounding path executes.

The branches at 0x3ab56–0x3ab80 select the highest nonzero byte and
left-normalize the at-most-24-bit integer. No nonzero bit is discarded.
The exponent initialization and decrement count describe the exact
position of the highest bit. 0x3ab82–0x3ab88 packs that significand and
positive exponent exactly. A zero argument returns zero. This proves
all ordinary conversion inputs without needing to prove the unused
positive32 rounding path for values above 2^24.

## 5. Operand splitting and normal ranges

Every nonzero converted integer is finite, positive and normal. The
rounded denominator remains below 2^53; the numerator is at least 1.
All exact converted-operand quotients are therefore above 2^-53. Using
only the already proved conversion rounding, their upper bound is
`(1/20)(1+2^-24)/(1-2^-24) < 1/16`. The exact quotient's unbiased
exponent lies in [-53, -5]. Even a final significand carry could raise
that by only one, which still excludes both underflow and overflow.
After the division proof, its nearest-rounding error bound gives the
section-9 envelope and excludes that upper binade crossing as well.
Thus the rounded quotient also has exponents [-53,-5], and scaling by
2^23 produces exponents [-30,18]. This order of premises does not assume
division correctness in order to exclude its special-value paths.

`__fp_split3` at 0x3ad04 splits each normal operand into its biased
exponent and explicit 24-bit significand. The shift takes the encoded
exponent bit from the mantissa byte; the comparison with 0xff supplies
the carry that restores the hidden 1. Normal exponents are neither zero
nor 0xff; positive signs leave T clear. Therefore special-value dispatch,
subnormal normalization, NaN and infinity paths are not entered.

These range facts precede and justify use of the normal-path algorithms.
There is no assumption that a float exception happens to round benignly.

## 6. Division: exact Euclidean invariant and final rounding

After splitting, let A=`r24:r22` and B=`r20:r18` be the significands,
both in `[2^23, 2^24)`. Let `eA,eB` be their unbiased exponents. The
signed16 register pair `r21:r25` receives `eA-eB` at 0x3aed8–0x3aeda.
The exponent difference cannot overflow this pair.

### Initial normalization

0x3aee0–0x3aef4 chooses

- `D = B`, `k = 0` when A < B;
- `D = 2B`, `k = 1` when A >= B, incrementing the exponent difference.

In the second case the high divisor byte `r26` becomes 1, so the apparent
repeat branch cannot take another iteration. In either case the initial
remainder R=A obeys `D/2 <= R < D`, and `D < 2^25`.

### One quotient bit

The subroutine 0x3af62–0x3af84 has the exact repeated operation:

1. Double the 32-bit remainder `r27:r24:r23:r22`.
2. Compare it with the 32-bit divisor `r26:r20:r19:r18`.
3. If at least D, subtract D; otherwise retain it.
4. Append the comparison's complement bit to the quotient accumulator.

With `0 <= R < D`, doubled R is below 2D and below 2^26, so the four-byte
shift/subtraction cannot overflow. Define `b = 1` if `2R >= D`, else 0.
The new remainder is exactly `R' = 2R - bD`, again in `[0,D)`.
This proves the restoring-division step for every remainder and divisor,
independently of their particular bit patterns.

If q is the already generated quotient prefix after j bits, the invariant
is `A 2^j = qD + R`. The step changes it to
`A 2^(j+1) = (2q+b)D + R'`. Induction establishes the exact quotient
prefix and exact remainder after any number of steps.

The accumulator is initialized to 1 as a sentinel. Carry from compare
or subtraction is 1 exactly when b=0, so `adc r30,r30` appends `1-b`.
The sentinel overflows on exactly the eighth step; `com r30` restores
the eight actual quotient bits. The companion exhausts all 256 possible
byte strings and verifies both the exact eighth-step termination and
returned byte. Thus no special divisor/remainder can shorten this loop.

### Exactly 24 bits, then a remainder comparison

The first eight bits at 0x3aef6 have their leading bit set because
`A/D >= 1/2`. The normalization loop at 0x3aefc–0x3af08 is therefore
unreachable for these normal operands. Two further eight-bit calls at
0x3af0a and 0x3af0e produce a complete 24-bit significand q:

`A 2^24 = qD + R`, with `2^23 <= q < 2^24` and `0 <= R < D`.

0x3af10–0x3af24 doubles R exactly and compares D with 2R. It encodes
the discarded fraction in `r27` as:

| Exact comparison | r27 |
| --- | --- |
| 2R < D, below half | 0x00 |
| 2R = D, exact half | 0x80 |
| 2R > D, above half | 0xff |

The equality branch retains the loaded 0x80. Otherwise `sbc r27,r27`
produces 0xff exactly for carry (D<2R), zero for no carry. The exact
quotient bytes are moved into `r24:r22`; the additional sticky byte
`r31` is cleared.

### Exponent, packing, and __fp_round

The retained significand represents `2A/D`. Its unbiased exponent is
`eQ = eA-eB+k-1`. The adjustment at 0x3af2c–0x3af2e forms
`eA-eB+k+125 = eQ+126`; packing the leading one adds 1 and yields the
required biased exponent `eQ+127`.

For `eQ in [-53,-5]`, the pre-pack value is 73–121. Both the underflow
branch and the >=254 overflow branch are excluded. Packing is finite
and normal, with zero sign.

`__divsf3` then calls `__fp_round` at 0x3ace2. The normal exponent range
excludes its exceptional-value bypass. Doubling r27 yields:

- 0x00: carry clear, no increment;
- 0x80: carry set, remainder bytes zero, increment exactly for odd q;
- 0xff: carry set and nonzero remainder, increment unconditionally.

The increment propagates through the entire packed binary32 value,
including a possible significand carry into the next exponent. This is
exact round-to-nearest, ties-to-even, for every admitted operand pair.

## 7. Multiplication by U is exact on the linked instructions

The second operand U=2^23 has explicit significand 2^23 and biased
exponent 150. Its three significand bytes are `(0,0,0x80)`.

After `__fp_split3`, the schoolbook product at 0x3ac0a–0x3ac58 accumulates
the 48-bit product in, low to high,
`r30,r31,r27,r22,r23,r24`. With the fixed operand `(0,0,0x80)`, six of
the nine byte products are zero; the three surviving products are the
three A bytes multiplied by 128, placed at byte positions 2,3,4 with
their full carries. Consequently the register product is exactly
`P = A 2^23`, in `[2^46,2^47)`.

Its top byte has high bit zero and next bit one, so the normalization
loop at 0x3ac64–0x3ac78 takes exactly one left shift. The product becomes
`A 2^24`: the retained 24-bit significand is exactly A, and all lower
24 bits `r27:r31:r30` are zero. Clearing r1 at 0x3ac5a restores the ABI
zero register before rounding/return.

The exponent first forms `(eQ+127)+150-127 = eQ+150`, then decrements
once for normalization, and packing increments once for the hidden
bit. The final biased exponent is `eQ+150 = (eQ+23)+127`, as required.
The exponent range is 97–145 after packing, so overflow and underflow
branches are excluded. Final sticky merge is zero, and `__fp_round`
cannot change the result. Thus the multiplication by U adds **no**
rounding error, for every quotient in the admitted range.

The source's linked constant and operand use are also exercised by the
existing actual-helper oracle. This argument concerns the power-of-two
operation used here; it does not claim a new proof of all generic
floating multiplication inputs.

## 8. Positive lround is exactly floor(x+1/2)

The scaled value x is finite, positive, normal, with unbiased exponent
e in [-30,18]. After `__fp_splitA`, 0x3b128 subtracts 126 from the biased
exponent. For `e < -1` the borrow branches to exact zero: these values
are strictly below 1/2.
The actual `__fp_zero` at 0x3ad48 is included in the expanded split block.
It clears T, r27, r22 and r23, copies the zero pair to r24:r25, then writes
the cleared T bit to r25 bit 7 and returns. Its 14 bytes therefore return
exact positive zero; this reachable path is fingerprinted as well.

For `-1 <= e <= 18`, the subsequent subtraction by 24 forms
`e-23 = -s`, with `5 <= s <= 24`. The left-shift and overflow paths are
unreachable. 0x3b148–0x3b164 shifts the significand right by exactly s,
using whole bytes then 1–7 bit shifts as necessary. If a whole-byte shift
finishes the operation, `add r0,r0` extracts the highest discarded bit
from the last removed byte. Otherwise the final bit shift leaves that
same highest discarded bit in carry.

The retained integer is exactly `floor(x)`. Carry is 1 exactly when the
fractional part is at least 1/2. 0x3b166–0x3b16a adds that carry with
full propagation. Since T is clear, the sign-negation branch is skipped.
Thus the result is exactly `floor(x+1/2)`, including the x=1/2 boundary.
The result is far below signed32 overflow.

## 9. Exact all-input bound

For a finite positive normal value, correctly rounded binary32 has
relative error at most `u = 2^-24`: half a binade's ulp divided by any
value in that binade is at most u. Crossing conversion and division
have now been proved to satisfy this premise on the actual instructions.
Ordinary conversions are exact and satisfy the same conservative bound.

Writing A=RN(N), B=RN(D), Q=RN(A/B), the exact positive inequalities are:

`A <= N(1+u)`, `B >= D(1-u)`,
`Q <= (A/B)(1+u) <= (1/20)(1+u)^2/(1-u)`.

The multiplication by U is exact. Therefore the exact rational upper
envelope of its output is

`U/20 * (1+u)^2/(1-u)`

`= (2^24+1)^2 / (40(2^24-1))`

`= 281475010265089 / 671088600`

`= 419430.475000005960... < 419430.5`.

The exact positive gap is
`419430.5 - envelope = 16777211 / 671088600`.
This strict rational comparison does not depend on host float rounding.
Because the value is itself binary32, the largest value below that
envelope in the relevant binade is in fact `13421775/32 = 419430.46875`;
the stronger discrete observation is unnecessary for the integer result.

Section 8 proves that positive lround returns floor(x+1/2), hence at most
419430. It is at least zero. The ordinary pair N=1,D=20 produces that
integer on all four actual images, so **419430 is the exact maximum
published integer**, not merely an unattained upper bound.

## 10. Companion outcome and handover

Independent local read-only execution completed successfully for all
four archived images:

- Seven complete helper blocks match the fixed reviewed fingerprints.
- Every inspected instruction's bytes match the archived HEX image.
- The four normalized helper streams are identical.
- 261120 complete conversion-rounding equivalence classes pass.
- All 256 division-byte encodings and sentinel terminations pass.
- Existing 701 integer conversion inputs and 637 geometric operand pairs
  per board execute the actual linked routines and match the rational
  oracle; witness `(1,20,ordinary)` publishes 419430.
- Helper calls retain `r1=0`, restore SP=0x21ff and return with an empty
  logical return stack in those linked regressions.

Those outcomes are recorded in `result.json`. The mathematical
register/induction argument above supplies all-input coverage, while the
finite linked executions corroborate implementation correspondence.
This is a reviewed mathematical proof with an executable identity and
abstraction check, not a claim of machine-checked formal verification.

The S3.125 host-only integration combines this arithmetic result with the
separate valid-mesh and full calibration-owner proof. Its exact pushed SHA
must pass canonical/native/CMake/pair/supplemental CI; the earlier image
audit alone does not qualify the new host tooling. **E service/lag and
release obligations remain open.**
