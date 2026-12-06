# PWM phase correlation and compare rearm deadline

Exact #1772/`c595a2f` linked PWM event classes overapproximate a heater
frame and panel key scan in the same vector. The frame guard tests the
private uint8 counter for zero, then its sole write adds two; the later
key gate tests bit 2. They cannot coincide. Preserve all other ordinary
and fault paths, the generic CFG and P0 peak. Check the actual source
span, linked private scalar, unique writer, both branch/skip topologies,
guard dominance, frame-before-update and update-before-key chronology
before emitting a narrower conditional peak. No new firmware behavior.

On the exact #1772 report, excluding only that event combination lowers
the four body upper bounds 1518/1799/1799/1608 -> 1341/1592/1592/1441
clocks (RF1000/RF2000/RF2000v2/X44). Still too large to certify a
1280-clock sufficient oldest-byte deadline at saturated 250000 8N1,
even without further interference. This is a conservative certificate
failure, not evidence of actual DOR.

Also compute the linked longest prefix through the unique OCR0B write,
verifying its read/+64/write pattern and no return bypass. The PWM
compare sequence has a distinct strict rearm deadline at 4096 clocks
after equality, under nominal Timer0 clock and no terminal disable.
Future response proof must establish that bound inductively before
using an unbroken 4096-cycle release chronology. Entry and interference
not included in this prefix, no response/admission/release proof.
Hosted exact-image validation pending. FLASH FORBIDDEN.
