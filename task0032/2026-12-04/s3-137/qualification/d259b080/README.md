# Planner image and delayed-refill proof transfer

Integration `d259b0805b3c1554ae595702d1fc867f0a850eca` produced four canonical and four native AVR builds. [Canonical #1893](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47421895483) failed its pinned-source check in the delayed-refill proof, which also prevents the formal pair comparison from starting in [Native #329](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47421895530). [Supplemental #849](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47421895498) passed.

The unmodified canonical result reports the single host failure reproduced in `refill-failure.txt`. On the original two archives, `pair_diagnostic.py` ran the same per-board image, startup and comparison checks independently, including six failing mutations. All binary differences resolve under the established comparison. Actual CI status and the under-test archive hashes are recorded in `pair-diagnostic.json`.

The reviewed successor is `d0110003d92a298bbbdb5f8224eb3ed8267e145c`. The integer base demand, rate ceiling and nonnegative activation delay retain the premises of the delayed-refill lemma. The successor supplies the reviewed five file identities and keeps the whole-file pins.
