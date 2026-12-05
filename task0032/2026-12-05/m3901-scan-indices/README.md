# Scan point input on M3900 and M3901

Production commit e355df5f772712557c35a8432f3751737b275d6d, parent a5637004fd9194afb0d6b116b4cee91b5f27c34d. The candidate firmware tree is 918fa8665b7bd427e337e50b137876e3c4256142, shared by local build b2f4282df077833eb986d307fa9ae4aa685af5a0. The full integration tree is dd86760309324b9c995783fdd74f5f8a4202f583.

The shared handler validates both supplied axes before converting to a byte, modifying the current scan settings, calling the EEPROM persistence layer or starting a scan. Binary32 values in [0,256) retain truncation toward zero, time-derived zero selection and clamping to the existing mesh interior. Negative zero is accepted. Values outside this interval, including all NaNs and infinities, reject the entire command. S-only handling and valid X/Y with an invalid S retain the prior contract documented in the firmware.

The regular host regression enables the float-cast-overflow sanitizer. On the reference the individual X=256 and Y=-1 cases report the original invalid conversions. On the candidate the test checks both G-code dispatch cases, the scan state, X/Y/S values and the EEPROM patch addresses, widths and values. The reproduction archive includes separate red and green runs. [Host regression in production](https://github.com/Nibbels/Repetier-Firmware/blob/e355df5f772712557c35a8432f3751737b275d6d/tests/z-offset-scan.cpp)

The AVR replay invokes the linked Commands::executeGCode with an idle runtime, acknowledged settings and a usable mesh. It runs to the actual persistence call or to command return. The fixture reads both patch arguments at persistence entry and output bytes from the real TX ring. It checks the scanner's state bytes at each boundary. Across all four boards per build profile, 80 invalid command cases now return with the invalid-settings diagnostic. The corresponding reference runs reached persistence. The 48 valid cases retain the byte values, addresses and widths of both patches. These are firmware calls and memory states, without a physical EEPROM write or machine movement.

Given the source checkout and the reference and candidate four-board evidence directories from the same toolchain, run the following commands.

```sh
python3 linked-scan-point.py "$source" "$reference_build" --reference > reference.json
python3 linked-scan-point.py "$source" "$candidate_build" > candidate.json
python3 check-arguments.py reference.json candidate.json
```

linked-dispatch-records.json.xz contains all baseline Native, candidate Native and candidate Canonical records with ELF identities. compare-native.json and compare-canonical.json give per-board outcomes. resources.json includes the standard recovery reserves and exact build-profile resource changes. The RF2000v2 uses 68 bytes of additional Flash. Static SRAM is unchanged on all four boards.
