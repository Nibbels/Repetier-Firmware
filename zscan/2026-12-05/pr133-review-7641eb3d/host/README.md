# PR 133 host review witnesses

The standalone Python runner exports the pinned base and head into temporary directories and instruments their existing host test harnesses. It requires a Git clone containing both listed commits, Python 3, tar and a C++11 compiler with the float-cast-overflow sanitizer. Invoke replay.py with the repository path as its sole argument. Its captured output is in observed.txt.

## Serial emergency admission

The fixture exercises the production USART RX ISR, G-code parser, two-slot FIFO, outer command loop and immediate M112 admission. Both controls and both revisions receive the same ASCII bytes at the same simulated times for a given case. The first command is M3900. The full-queue case adds G1 X1 at 10 ms and G1 X2 at 20 ms. M112 arrives at 30 ms in both cases. The modeled scan may run until 10,000 ms. The base reuses the actual synchronous wait loop from ZOffsetScan.cpp with a modeled completion predicate. The head uses the new command-loop barrier with the same predicate. No physical scanner, heaters or motion planner is simulated. The motion count records calls into G1 dispatch.

With two ordinary commands in front of M112, both revisions defer emergency admission until the modeled scan completes. One G1 dispatch precedes admission on the head and two on the base. With no intervening commands, the head admits M112 immediately at the first receiving visit after its arrival. The clock values distinguish event order and are not measurements of hardware latency or scan duration. A local panel action, transport fault and thermal interlock are separate paths.

## Scan index conversion

On the head, the existing Z-offset fixture delivers decoded M3901 fields X=256 and Y=-1 to the production command dispatch and scan settings handler. An existing measured mesh and acknowledged settings permit configuration. The sanitizer diagnoses both floating-point-to-byte conversions and the fixture records one call to the mock EEPROM writer. The resulting indices shown in observed.txt apply only to this compiler and fixture. They make no prediction about how AVR resolves a conversion outside the C++ domain. No hardware or persistent settings are touched.
