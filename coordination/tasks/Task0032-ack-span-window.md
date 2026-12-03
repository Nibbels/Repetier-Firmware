# Conditional healthy ACK-only UART window envelope

Retain the generic full-wire envelope for arbitrary output, faults, recovery,
reports and other commands. For a separately declared healthy numbered
Binary V2 G0/G1 stream with exclusively normal ACK output and no other
TX publication (including carry-in producers), charge complete spans.
The V2 frame has 4 header + 2 N + 2 G + 2 Fletcher bytes, plus 4 for each
X/Y/Z/E/F field. Illustrative minimum lengths: single axis/E 14,
XYE 22, XYEF 26. The actual host mix is not assumed to satisfy any of
these minima. ACK is one atomic span of at most 15 bytes. For an RX
invocation bound R, allow the full 127-byte ring, one carry-in frame
and one already staged/in-flight ACK: A=floor((R+127)/L)+2.
At most 63 initially queued TX bytes plus one intersecting service and
15*A newly published bytes. Empty services <= A+2 (one per possible
enable epoch plus initial epoch and overlap). Intersect with the
existing generic wire bounds. No RX reduction at the 20k average target.
Read the exact linked UART wake proof and fingerprint the relevant source
spans before reporting this conditional sensitivity. No ACK-only premise
for the whole printer, no foreground completion or release proof.

Local abstract randomized queue/parser/span scheduling test: 115200
subwindows, no violations. #1760 exact linked costs: at 160000 clocks
full wire counts 254 RX, 254 TX, 255 empty. Minimum 22-byte frames give
254 RX, 254 TX, 21 empty, reducing the sufficient conditional other IRQ
charge by 14976 clocks on every board. This is not a measured runtime
saving or demonstrated admission. The general simultaneous demand
bound is unchanged. No firmware changes. FLASH FORBIDDEN.
