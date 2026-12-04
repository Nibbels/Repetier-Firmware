# Private G-code retirement assessment

Source f8487a0b397c6981b037661c7bde835914862282; baseline production matches clean7fdea0ae (all177 source hashes). This is an owner-requested candidate assessment, not selection or application of any production feature retirement.

| RF2000v2 native raw probe | Flash B | Saved B | Globals B |
| --- | ---: | ---: | ---: |
| Baseline | 260318 | 0 | 6176 |
| Without M360 | 258746 | 1572 | 6176 |
| Without M3902 R/E | 259588 | 730 | 6176 |
| Without M3013 | 259334 | 984 | 6176 |
| Without M360 and M3902 R/E | 258010 | 2308 | 6176 |

Every original size guard failed; all five images remain unqualified diagnostics. Both256-byte recovery reserves and the boot boundary are unchanged. The combined package still needs at least4570 bytes before whole-partition layout. Removing M3013 in addition to that package was not measured.

The ZIP contains five original ELF/map sets, all source/input hashes and command records, four private patches/reports, original probe and pinned build drivers, and the bootloader replay fixture. No application HEX is provided. SHA256: 95e9c49316b27a4ccee23b080b3b5051d4d340e3ae973620b4a9ba98f5af1668. See archive-metadata.json and the complete member manifest inside the ZIP.

M360 loses host configuration reporting. M3902 R/E lose hole repair and flattening; retired parameters reject before preserved Z/S operations. M3013 loses the remote mesh dump and is recommended for retention during initial beta diagnosis. M3028 remains protected by the Task0032 owner contract. Shared settings, motion, scan, storage, protection and UI were not changed in the task branch.

Rebuilding requires the pinned full source repository and AVR toolchain. Original identities are preserved; generated ELF/map hashes can depend on paths. This archive is evidence, not a release or hardware authorization.
