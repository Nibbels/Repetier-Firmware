"""Re-run the 98 mm/s replenishment and timing checks after the startup fix.

Supply the four inputs of timer3_prefix.py followed by X19 or X44 and
edge or late. For a static check, append just one of timing, domain,
intervals or profile98. For RF2000 Single alone use domain --single or
intervals --single. No change to fixture state or per-board pass criteria.
"""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import adc_phase
import replay
from timer3_prefix import ARCHIVE, CANDIDATE, IMAGES


def main():
    if not __debug__ or len(sys.argv) not in (6, 7) or IMAGES.get(sys.argv[4]) is not CANDIDATE:
        raise SystemExit("Supply firmware, observer, corrected archive, SHA-256 and one selector")
    options = sys.argv[5:]
    if len(options) == 2 and options[1] == "--single":
        if options[0] not in ("intervals", "domain"):
            raise SystemExit("--single requires intervals or domain")
    elif len(options) == 2:
        port, case = options
        if port not in ("X19", "X44") or case not in ("edge", "late"):
            raise SystemExit("Expected X19/X44 and edge/late")
        options = ["stream", "--port", port, "--speed", "98", "--refill", case]
    elif options[0] not in ("timing", "domain", "intervals", "profile98"):
        raise SystemExit("Unknown timing check")
    with patch.object(sys, "argv", sys.argv[:5] + options), patch.multiple(
        replay, QUALIFICATION=CANDIDATE.source, FIRMWARE=CANDIDATE.source,
        ELF=CANDIDATE.elf, HEX=CANDIDATE.hex_file, LISTING_BODY=CANDIDATE.listing,
    ):
        if options[0] == "intervals":
            # The 25 exclusions and two CPSE equality arms retained their
            # offsets in the reviewed helpers and COMPB. adc_phase still
            # verifies every address against the newly constructed graph.
            delta = 0x1650E
            assert CANDIDATE.sites == tuple(p + delta for p in ARCHIVE.sites)
            with patch.multiple(
                adc_phase,
                X44_EXCLUDED=tuple(p + delta for p in adc_phase.X44_EXCLUDED),
                X44_OFF_EDGE=tuple(p + delta for p in adc_phase.X44_OFF_EDGE),
            ):
                return replay.main()
        if options != ["profile98"]:
            return replay.main()
        import profile98

        current, harness, archive = map(lambda name: Path(name).resolve(), sys.argv[1:4])
        with TemporaryDirectory() as work:
            replay.inventory(current, harness, archive, sys.argv[4], Path(work) / "evidence", CANDIDATE.source)
        with patch.multiple(profile98, SHA=CANDIDATE.source, ZIP=sys.argv[4]):
            profile98.check(current)
            profile98.linked_fade(current, archive)


if __name__ == "__main__":
    main()
