# Restoring the qualified hosted firmware and native ZIPs

The exact run, source, image and artifact identities are in `workflows.json` and `qualified.json`. Join the numbered chunks and verify the compressed delta hashes.

```sh
cat canonical-delta.tar.xz.part1 canonical-delta.tar.xz.part2 canonical-delta.tar.xz.part3 > canonical-delta.tar.xz
echo "96a147dace6652eb2aaf5f45e6ea2f399f950328819c3b565b7230222a6d4725  canonical-delta.tar.xz" | sha256sum -c -
cat native-delta.tar.xz.part1 native-delta.tar.xz.part2 > native-delta.tar.xz
echo "250407874ee3e16c34657d01e3ab421089681fa418292c86c0bf97c667a5b846  native-delta.tar.xz" | sha256sum -c -
```

Each delta archive includes its restoration script, base requirements and complete ZIP checksum. The qualified original ZIP identities have been reproduced from the stored base/delta chain.
