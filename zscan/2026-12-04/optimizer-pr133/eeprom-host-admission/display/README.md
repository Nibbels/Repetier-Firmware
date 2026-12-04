# Passive normal LCD update

The audit follows the normal LCD renderer, all shipped field formats, startup and terminal pages, and the functions they call. Normal display rendering starts no new ADC conversion, DMS conversion or EEPROM transaction. The endstop diagnostics are the only fields that directly sample input pins.

| LCD value | Current source | Owner treatment |
| --- | --- | --- |
| Hotend and bed temperature | Converted Celsius in the temperature controller | Reuse the matching ADC publication time from the temperature owner. |
| DMS digits | The most recent StrainGauge history entry | Read via the existing 325 ms default freshness check. The foreground DMS service also runs without an active print. |
| X min, Y min, Z min and fitted Z max | Direct endstop pin reads via the motion interfaces | Publish a periodic foreground motion status bitset for the display. Homing, jogging and M119 keep their live reads. |
| Positions, mesh values, heater targets, fan state, motor settings, progress and warnings | Existing firmware owner state or derived display formatting | Consume the corresponding owner state. |

Startup and emergency output write the LCD bus. Panel keys are control input. The optional X35 chamber temperature is a UART M105 field and already uses HAL ADC publications.

The local preflight stores a temperature sample's publication time and sensor identity without changing regulation. A temperature up to 500 ms old can be formatted. For DMS, the existing owner accepts up to 325 ms from conversion start with default settings. An unavailable or stale value renders as `-` on the next redraw. Normal output sends at most one LCD byte per foreground visit, after temperature and pressure services. Pending thermal work and received UART bytes defer LCD output. Boot and terminal behavior are covered by the existing replays.

The detailed UI, key-visibility, scheduler, formatter, GPIO and temperature sensor tests passed on their supported profiles. The four local Native Recovery builds pass both flash margins. On RF2000v2 the updated warm replay recorded 132 LCD enable strobes by the next grant, a 100.1933125 ms bed-grant interval, and 2.61675 ms from fit return to the next grant. The 132 strobes are the prefix observed at the grant boundary. The earlier three phase choices are also retained.

The patch applies to PR head `131174d2629bb9d12f0c0329805f72060fced446`, whose tree was the local starting point. The local passive candidate was `09706d55f0f97658aef787842a023616da09556d` with tree `76e80ac1008d953283eea9e8e38ccc0f8592d98c`. It saves duplicated LCD nibble writes to fit the recovery budgets. Direct endstop display reads still use the current code. Moving them to the periodic owner and running Hosted Canonical, Native/CMake/pair and Supplemental for a proposed production candidate remain open.

Use [lcd-witness.py](lcd-witness.py) with the matching Native Recovery RF2000v2 image and pinned force trace from the parent report. The retained updated case uses `z-offset`, initial LCD age 320 ms, compensation counter 20, and temperature counter 225 with alignment. [Preflight patch](passive-display.patch) · [Native resources](native-resources.json) · [Latest linked case](linked-current.json) · [Earlier linked cases](previous-linked-cases.json)
