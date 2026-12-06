"""Build alternate host-only scan policies without a production test selector.

Source-extraction replays are single translation units. Mirror the firmware
tree so quoted includes also resolve to the variant header (no mixed class
definitions). The source checkout and the shipping build remain untouched.
"""
import re
import shutil


def variant_headers(firmware, destination, **overrides):
    shutil.copytree(firmware, destination)
    header = destination / "ScanSettings.h"
    source = header.read_text(encoding="utf-8")
    for field, value in overrides.items():
        pattern = rf"^(    static constexpr [\w ]+ {re.escape(field)} = )\d+;$"
        source, count = re.subn(pattern, lambda match: match[1] + str(value) + ";",
                                source, flags=re.M)
        assert count == 1, (field, count)
    header.write_text(source, encoding="utf-8")
    return destination
