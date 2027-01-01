# RF2000-X44 Solo, 80 mm mit E und F5880

Die [Gerade aus H1](../../joint/solo_speed_pair.md) bleibt unverändert.
Nach Reset, Wiederherstellung, G28 und M104 S210 beginnt N15 bei
X9,4 und fährt mit E3,2 bis X89,4. Es folgen M105, M400, M114 und M104 S0.
Die Eingabe beträgt 98 mm/s. Der Vergleich verwendet die 10.190 Abstände
zwischen X-Anstieg 1.001 und 11.191. Am Anfang und Ende entfallen jeweils
1.000 Abstände. Alle Takte beziehen sich auf das Modell bei 16 MHz mit
synthetischem Bettgitter. Die Werte gelten für diesen Startzustand.

## Ergebnis im lokalen Pilotlauf

Das lokale ELF
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`
erreicht im Messfenster **58,379 mm/s**. Die 18.327.822 Takte entsprechen
1.145,49 ms. Gegenüber #3000/#1436 sind das 24.554 Takte oder 1,53 ms
mehr. Die Referenz aus dem isolierten Planertest bleibt gleich.

| Zeit bis zur nächsten steigenden X-Flanke | #3000 und #1436 | Lokaler Pilot |
|---|---:|---:|
| Referenz mit 1.072 Takten je Abstand | 10.923.680 | 10.923.680 |
| Darüber hinaus bis zur Fälligkeit | 400.480 | 391.100 |
| Von der Fälligkeit bis zur Auswahl | 182.546 | 181.385 |
| Eigene Timer1-Arbeit von Auswahl bis X | 6.110.968 | 6.114.713 |
| Verschachtelte Dienste von Auswahl bis X | 685.594 | 716.944 |
| Gesamtes Fenster | 18.303.268 | 18.327.822 |

Im selben Fenster entfallen 12.631.007 Takte auf Timer1, 281.624 auf E,
1.375.877 auf PWM und ADC, 89.570 auf Überlauf, 1.515 auf TX und
3.948.229 auf das Hauptprogramm. Es gibt keinen RX-Interrupt.
Die Timer1-Arbeit allein übersteigt die Referenz um 1.707.327 Takte.
Das Ergebnis beschreibt diese Fahrt mit einem durchgängigen G1.
Es liefert keine mechanische Geschwindigkeitsgrenze.

Die gesamte Gerade umfasst 12.191 positive X-Schritte sowie neun negative
und acht positive Z-Schritte. Die 896 E-Basisbuchungen führen zu 901
positiven und fünf negativen E-Pulsen. Der offene E-Saldo bleibt
zwischen −2 und +2 und der Vorhalt erreicht 21. Beim Aufruf von M114
liegt die letzte STEP-Flanke 19.635 Takte zurück. Die fünf Gegenproben
mit alter SRAM-Adresse, verändertem E-Saldo, gekippter X-Flanke, zu frühem
Vergleich und falschem E-Endwert wurden verworfen.

## Auswertung

[Der isolierte Planertest](reloc_limits.py) wiederholt den unveränderten
Prüfkörper von [solo_limits.py](../../solo_limits.py) ab der ersten
Gleitkommafunktion direkt aus dem per SHA-256 gebundenen Original. Alle
694 Proben einschließlich 50 erwarteter Ablehnungen liefern die bekannte
Ausgabe. Bei XY32 und ausreichend gefüllter Queue ergeben die reinen
X-Proben für 98 mm/s mit 8, 30 und 31 Schritten weiterhin je 14.939
Schritte/s und aufgerundet 1.072 Takte. Diese Referenz ergibt 10.923.680
Takte für das Messfenster. Der Fahrversuch beinhaltet zusätzlich Extrusion.

[Die Fahrt](reloc_speed.py) verwendet direkt `Long` aus
[solo_group_long.py](../../solo_group_long.py), den Bootloader aus
Native #1436 und das EEPROM-Verfahren aus #2992. Die Zuordnung der
Beobachter folgt den Symbolen und Feldgrößen des geladenen Bildes.
[Der Prüfer](reloc_speed_check.py) gleicht die Rohspuren vor der
Rückübersetzung der SRAM-Adressen ab. Er übernimmt die Flanken-,
E-Salden-, RX-, Takt- und Erneuerungsprüfungen von
[solo_group_long_check.py](../../solo_group_long_check.py).
Ein zweiter Durchgang teilt dasselbe Intervall mit
[partition](../../solo_joint_cpu.py) nach CPU-Besitzer auf.
Verschachtelte Dienste zählen jeweils einmal. Die Aufteilung relativ zur
X-Flanke und die nach CPU-Besitzer beschreiben dieselbe Zeit.

## Originalarchive und Wiederholung

Für die eigenständige Pilotdiagnose verwendet die Fahrt anstelle beider
aktueller Archive #3000 und das lokale X44-Verzeichnis sowie `--pilot`
anstelle der Pins. Der Prüfer erhält nur die Pilotspur und `--pilot --controls`.
Zur Zuordnung einer schon berechneten Pilotspur zu Arduino nimmt der
Paarprüfer zusätzlich `--local X44_DIR AVR_OBJDUMP` entgegen.
[programs](contour_check.py) verlangt hierzu identischen Flash einschließlich
Baudatum, identisches HEX, identische dekodierte Instruktionen, Symbole,
Größen und SRAM-Startwerte sowie die tatsächlichen IRQ-Einstiege des
neuen Arduino-Archivs. Die native Spur muss aus dem nativen Archiv stammen.
Beim Neulauf mit den Originalarchiven entfällt diese Option.

| Pilotausgabe mit LF | SHA-256 |
|---|---|
| Planer | `449f02bb9eef399361cd10814ca7c55fe71889d3a4aedec227cd159272c216fa` |
| Hostgrenzen | `555dc9b2f47d11bdf94ec250dbcfee7a4f10652095cd84e162e2d47a534346f1` |
| Rohspur | `2084365754923ae8bbd433e489792fd8d12c82ec4084ada346b1be9aaf0802dc` |
| Auswertung | `48fe46e6693ecf6f5ad21bd83810a3e808a31f52646ce2d08b09a42063034ed3` |


Ab `research/task0032-ports`, Linux, aktive Assertions, CPython 3.12.16,
PyPy 3.11.17 und g++ 14.2.0. `FW` zeigt auf 35798809 und `BASE` auf
das Archiv #2992. `ORIGINAL` ist #1436. `OBJDUMP` bezeichnet avr-objdump
mit avr-nm und avr-objcopy daneben. `CURRENT` ist der saubere Quellbaum
zum getesteten Commit `BUILD`. `A` und `N` sind die beiden aktuellen
Originalarchive mit ihren SHA-256-Prüfsummen `ASHA` und `NSHA`.
Das native Bild verwendet sein eigenes ELF und die beiden mit den
nativen Abhängigkeiten sowie dem Quellbaum abgeglichenen Sketchheader
aus dem Arduino-Archiv.

```sh
set -eu
mkdir -p "$out"
export PYTHONPATH="$PWD/parallel/a:$PWD${PYTHONPATH:+:$PYTHONPATH}"
python3 -B parallel/a/reloc_limits.py "$CURRENT" "$PWD" "$A" --pins "$BUILD" "$ASHA" > "$out/limits-a"
python3 -B parallel/a/reloc_limits.py "$CURRENT" "$PWD" "$N" --pins "$BUILD" "$NSHA" --canonical "$A" "$ASHA" > "$out/limits-n"
cmp "$out/limits-a" "$out/limits-n"
g++ -std=c++17 -ffp-contract=off -Wall -Wextra -Werror -O2 -I"$CURRENT/Repetier" solo_ranges.cpp -o "$out/ranges"
"$out/ranges" > "$out/host"
pypy3 -B parallel/a/reloc_speed.py "$FW" "$BASE" "$ORIGINAL" "$OBJDUMP" "$A" "$A" "$out/arduino" --pins "$BUILD" "$ASHA" "$NSHA"
pypy3 -B parallel/a/reloc_speed.py "$FW" "$BASE" "$ORIGINAL" "$OBJDUMP" "$A" "$N" "$out/native" --pins "$BUILD" "$ASHA" "$NSHA"
python3 -B parallel/a/reloc_speed_check.py "$out/arduino" "$out/native" --archives "$BASE" "$A" "$N" --pins "$BUILD" "$ASHA" "$NSHA" --controls > "$out/result"
sha256sum "$out/limits-a" "$out/host" "$out/arduino" "$out/result"
```

Die Rohdaten und zugehörigen JSON-Dateien bleiben außerhalb von Git.
Die Wiederholung ist eine Softwarediagnose ohne Hardwarefreigabe.
