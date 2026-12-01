# RFx000 engineering rationale

## Motion quality on stock hardware

Exact step counts establish the intended endpoint. Pulse spacing, grouping, segment transitions and the timing of extrusion shape the path through it. A useful comparison holds the machine, calibration, material and G-code fixed and records pulse timing, E tracking, print time and surface quality. A measurable surface improvement at the same feed rate remains a hypothesis for printer testing. [Motion timing](motion-timing.md)

## One motion execution contract

SenseOffset, DigitFlow, ECMP, Advance and WobbleFix have different purposes and share the movement, timing and protection contracts. Geometry and calibration translate physical units into steps. The core accounts for exact steps, time and deadlines. That distinction lets a developer identify whether a limit comes from process or mechanics, electrical timing, representation or service capacity. A future CNC application could reuse the core with its own process layer and safety qualification. [Drive system](drive-system.md) · [Motion domain](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0032-motion-domain.md)

## Resource limits and maintainability

Review the cost of the system composition before degrading a hot path. The historical compact C25 quotient candidate saved 26 bytes and used more cycles and stack on its measured path. Removing the authorized filament programs later recovered 3,700–3,948 bytes of raw Flash across the four builds. Pinned reference revisions preserve old implementations and comparisons. A complementary numerical fallback has an explicit supported domain and still earns its place. [C25 comparison](https://github.com/Nibbels/Repetier-Firmware/blob/fb70946e88f69c29ac41ab31d935e3f6e3f46393/coordination/tasks/Task0032-quotient-hint-C25.md) · [Filament retirement](https://github.com/Nibbels/Repetier-Firmware/blob/fb70946e88f69c29ac41ab31d935e3f6e3f46393/coordination/tasks/Task0032-filament-retirement.md) · [Project policy](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/AGENTS.md#3-engineering-and-resource-policy)

Choose between qualified near-equivalent designs using their total implementation and proof effort. A small cycle saving can matter near a hard deadline. An experiment may start by asking whether a computation is needed at every physical step, or whether the same result can be prepared once and corrected exactly. Compare its compiled cost, motion quality and effect on the rest of the system. [AVR examples](avr-optimizations.md)

## Evidence as reusable knowledge

One current contract per topic gives a maintainer a short entry from behavior to code, test and source. Old decisions and failed candidates retain their original scope, inputs and evidence in reachable history. This lets a new reader reproduce a result without loading the complete development log. [CI and regression gates](ci-regression-map.md)
