# Task0032/0039 exact documentation-only baseline #1640/#76/#596

Published head b15606187c10306aa70698dac81faad6c992e39a; tested merge 8d66f8a816bcb0d4edef3c707880c627dbf1a6ed. Canonical #1640 run 46509808216 job 142169751522 SUCCESS; Native #76 run 46509808438 job 142169752168 SUCCESS; Supplemental #596 run 46509808194 both applicable jobs SUCCESS (other jobs skipped). Four ZIP files downloaded, SHA256 independently recomputed, all ZIP CRCs checked.

| Artifact | SHA256 |
| --- | --- |
| 15421744227 | 37a073c41f5f0a345e7a6bd77b6db6dcbece19187f0dc0bcb0b6213c68b36109 |
| 15423641710 | f4f26865bed5154ef90f4231ce44379c707f48a24a7e88250e31109975045acc |
| 15422461474 | 169296c933e8f6ac5a1b0c62e6b3b6594eb8bbfcbc6b767721a47e7e337df46c |
| 15422206844 | f10d776c8c5e44d15ea9b21cf537823ddba48052cfc198d5426831127fdb11dd |

Bytewise comparison against #1639/#75: all eight ELF files and all application/EEPROM/bootloader image members identical. Refer to [exact previous member hashes](Task0032-evidence-1639.md). Map members differ; new SHA256 in RF1000/RF2000/RF2000v2/X44 order:
- canonical: c676d2daed2eb59c9e317442efdd1e992c6be20018e9aec0a97f1126e09b2c29 b69855930c28b169beef2af6b036a66ce1755f1a278500121b77089539de222d 84095dc44b61c09bb7c34eb62a407d6c1cd1d9c571ff6478dc917bc48cca708e dad6783f7f677097f1df9e0f689d1612a0f5ef0e3efa205cd0c402cea35f5043
- native: e6692f699c622eb83abe780581761ed37a4defc24f82221e166bc26d83d4e82e 2ee582aa80a14d72ca1992c05b62cb1f3d2dfd9242cc6c3525d85104099d12c3 9ee754127ca05a98c0c7200518c0c26ef03cc6f642c0a4436fc7c53ff493101f 0210a5eb44d3fbec0981f3a6fd89fe2b290b64a9852fff50c9158863880da1cd

Accepted compact baseline; 150 static SRAM bytes and 90 unpadded flash bytes saved on every board. No repeated minimum-rate/long-wait experiments unless premises change. E-owner qualification, FastRoot98 disposition, grouping and joint-service/final gates remain open.
