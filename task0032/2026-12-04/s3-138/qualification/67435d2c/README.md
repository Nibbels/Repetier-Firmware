# Restoring the #1905 and #341 hosted ZIPs

Canonical #1905 failed in the linked Advance replay. All four application builds, native/CMake/pair #341 and Supplemental #861 passed. The absent final linked reports are identified in qualified.json. Replaying the ADS correction on these images is independent from the recorded hosted conclusion.

The exact run, source, image and artifact identities are in `workflows.json` and `qualified.json`. Join the numbered chunks and verify the compressed delta hashes.

```sh
cat canonical-delta.tar.xz.part1 canonical-delta.tar.xz.part2 > canonical-delta.tar.xz
echo "bff82686a53c7577fd49e9d6386e33b314280663192c6d35051aed097e3089a3  canonical-delta.tar.xz" | sha256sum -c -
echo "b960d63c832e122232cfa2024692d05f2a9fd8e94bc79713c450ad4e45e532af  native-delta.tar.xz" | sha256sum -c -
```

Each delta archive includes its restoration script, base requirements and complete ZIP checksum. Both original ZIP identities have been reproduced from the stored base/delta chain.
