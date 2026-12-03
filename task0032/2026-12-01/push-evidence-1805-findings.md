# Exact #1805 fixed-profile phase correlation

Source/tested merge da0e29e638a9ce7083bc99d806a31870acbc1fb2. Canonical #1805, Native #241, Supplemental #761 green.
Original canonical ZIP SHA256 e4d947cc7f24ed5fd51f30f5a36aef0a1c62a316b3cad480110dbc246263565e;
native ZIP SHA256 3b19b3bdb261cc7c9a68679fe743131052b1893e49315723b23aa0f9c0b1c96e.
Independently checked both ZIP CRCs and all 40 summary image/ELF/map hashes.
389135 fixed-phase arithmetic cases passed in the exact report.
Dense nested Advance, three 192-slot segments, 5000 primary/s, zero CMP,
no extra SREG delay, 160000-clock window. Compare independent conditional
Timer1 own upper / blocked upper, #1797 -> #1805:

| Board | Own | Blocked |
|---|---:|---:|
| RF1000 | 290813 -> 254321 | 176691 -> 170714 |
| RF2000 | 310531 -> 272583 | 196385 -> 190014 |
| RF2000v2 | 310531 -> 272583 | 196385 -> 190014 |
| RF2000-X44 | 289453 -> 253067 | 175331 -> 169388 |

All still exceed the 160000-clock own-time budget before other load.
Not a runtime saving, rate admission or release certificate. The observed
RX gap maxima of #1797 are unchanged. FLASH FORBIDDEN.
