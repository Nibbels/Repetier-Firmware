# Exact #1809 fixed transition count refinement

Source/tested merge 15881e46e751ba50418fb6ab8f011dffbcec97a4. Canonical #1809, Native #245, Supplemental #765 green.
Original canonical ZIP SHA256 eb25d53229c6b46325fa4517a2ed3193354e81d13ea58170a0521316f19b26ac;
native ZIP SHA256 4bfd438e3282410196a2044dfb2846826b1fae9c64b3316dc5da14dbd62f5012.
Both ZIP CRCs and all 40 summary image/ELF/map hashes independently checked.
All native pair differences resolved against that exact canonical archive.
372148 fixed transition arithmetic cases passed in the exact report.
Dense nested Advance, three 192-slot segments, 5000 primary/s, zero CMP,
no extra SREG delay, 160000-clock window. Independent transition count
2 -> 1 on all boards. Conditional Timer1 own upper / blocked upper,
#1805 -> #1809:

| Board | Own | Blocked |
|---|---:|---:|
| RF1000 | 254321 -> 245975 | 170714 -> 167308 |
| RF2000 | 272583 -> 263839 | 190014 -> 186222 |
| RF2000v2 | 272583 -> 263839 | 190014 -> 186222 |
| RF2000-X44 | 253067 -> 244745 | 169388 -> 166006 |

Even refined own bounds exceed full 160000-clock capacity.
Not a runtime saving, rate admission or release certificate.
FLASH FORBIDDEN.
