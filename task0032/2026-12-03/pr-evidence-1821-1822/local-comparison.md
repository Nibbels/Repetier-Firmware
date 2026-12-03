# Independent local versus hosted comparison

Model source 9f70cb948a9325c1a8fd3a88b3b1ace3addc8a22; #1821 tested merge 95e6c4f1a02da82ba81db09f2ee23fb4552f8d30 and #1822 tested merge b2f132b9dd67a43e4a5eea089b828410cdb2ef30. The candidate RX diagnostics ZIP has SHA256 f81520b20d97939e3553bce904576325560585440fbb078ca62e4099409763f0 and Git blob da174c5cc91fcd45098d5358581f2a7cd4614744. It retains all four exact local 1821/9f70 RX reports and the as-run driver.

The hosted comparator independently verifies all 24 movement and 12 control objects without field filtering or numerical tolerance. All canonical ELF/images and recovery payloads are byte-identical across 1821/1822. Root independently verifies both outer ZIP SHA256/CRC, all 24+16 member hashes and exact native/canonical pair; all 819+110 selected member hashes per pair match the original downloaded archives.

The current as-run comparator expects original ZIPs; the retained selected ZIPs contain its semantic inputs. A portable selected-archive entry point is being qualified separately; do not silently relabel selected bytes as original uploads. These are finite replay and artifact identity checks, not global workload, UART or release proof. No hardware experiment.
