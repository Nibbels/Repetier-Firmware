# RF2000 Solo · Eine gemeinsame Uhr für Planung und Eintrag

**Die Variante bleibt außerhalb der Firmware.** Ein einziger Zeitstempel macht die Planung im Hostmodell und im AVR-Programm leichter vergleichbar. Die [vier V2-Fahrten](solo_reserve_run.py) bleiben mit dieser Änderung aber jeweils etwas langsamer und die Geschwindigkeit schwankt stärker. Beide Halte bei 275 ms bleiben bestehen.

## Änderung

Der [Generator](solo_stamp_build.py) erzeugt ein lokales X44-Programm. Nach der Geometrie und unmittelbar vor der Vorbereitung wird bei normaler Hostbewegung einmal die Millisekundenuhr gelesen. Die Prüfung der alten Schätzung und die spätere Messung des neuen Intervalls verwenden diesen gemeinsamen Wert. Nach der Übergangsplanung liest die Firmware den aktuellen Pufferstand weiterhin neu. Eine abgewiesene Bewegung trägt keinen Schätzwert ein. Im Gegensatz zur [Gegenrechnung bei festgehaltenen Zeiten](solo_stamp_chain.md) verändert sich auch die Zeit bis zur jeweils nächsten Vorbereitung.

Der [Hostvergleich](solo_stamp_host.py) prüft 52.000 Aufnahmen in elf Fahrten einschließlich der Platzwartezeit, der verschobenen X-Ziele, beider Seiten der Sekundengrenze und des Extrusionsbeginns. Alle protokollierten Felder und die Ergebnisse bleiben gleich. Im Hostmodell verstreicht innerhalb der Vorbereitung keine Zeit. Die Änderung an der internen Schnittstelle wird nur im temporären Verzeichnis erzeugt. Die Messung betrifft den regulären G1-Pfad.

## Vollständige AVR-Fahrten

Je Zelle steht zuerst die unveränderte Referenz #2995, dann das lokale Bild. Die Kennzahlen gelten für das [gleiche Messfenster](solo_deep_supply.md#gleicher-auftrag-in-der-avr-simulation) mit 7.709 X-Abständen. Die E-Spalte zählt ab der jeweiligen Forderung bis zur ausgeführten E-Flanke in CPU-Takten. Die erste Forderung und zurückgenommene Forderungen sind ausgenommen. Die längste Zeit bis zur Rücknahme beträgt in allen vier Fahrten 25.260 Takte in der Referenz und 24.527 im Versuch.

| Pause | X in mm/s | Streuung in % | E-Rückpulse | Längste spätere E-Wartezeit |
|---|---:|---:|---:|---:|
| 0 ms | 30,468 / 30,430 | 11,96 / 12,51 | 7 / 7 | 35.998 / 35.886 |
| 200 ms | 29,623 / 29,596 | 13,86 / 14,33 | 7 / 7 | 35.932 / 35.922 |
| 275 ms | 28,811 / 28,740 | 16,94 / 17,48 | 20 / 19 | 39.293 / 39.192 |
| 500 ms | 25,826 / 25,795 | 20,92 / 21,26 | 15 / 15 | 36.048 / 36.000 |

Bei N237 steigt die Schätzung von 5.405 auf 5.426 Schritte/s. In der Variante mit durchgehend früher Erfassung unter festgehaltenem Zeitverlauf waren es 5.419. Bei 275 ms finden beide ersten Belegungsprüfungen nur noch zwei Einträge. Vor N238 und N239 bleiben 49.040 und 49.214 Takte zwischen den X-Flanken. Nur bei 500 ms läuft die Queue vorzeitig leer. Die längste X-Lücke wächst dann von 3.618.019 auf 3.633.027 Takte.

Der [Prüfer](solo_reserve_check.py) gleicht alle vier Zeitverläufe mit den verknüpften Schreibstellen, der Ratenrechnung und den E-Buchungen ab. Je Fahrt kommen 5.734 Bytes an, die Bewegung endet mit netto 896 E-Schritten und die beobachtete E-Schuld bleibt im Bereich −2 bis +2. Die bedingte IRQ-Inventur erfasst 38.254 Timer1-Zustände. Das lokale Bild benötigt 248.128 Byte Flash, 132 Byte mehr als die Referenz, sowie unverändert 5.594 Byte statisches SRAM. Kein allgemeiner Nachweis oder Druckerversuch.

## Wiederholung

Wie beim [Filter mit wechselnden Abständen](solo_phase.md#wiederholung) mit aktiven Assertions und neuen Verzeichnissen ausführen.

```sh
set -eu
python3 -B "$R/solo_stamp_host.py" "$CURRENT" "$ARDUINO"
b="$g/stamp"
python3 -B "$R/solo_stamp_build.py" "$CURRENT" "$CLI" "$b"
python3 -B "$R/solo_reserve_check.py" --inventory "$CURRENT" "$b"
pypy3 -B "$R/solo_reserve_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-run"
python3 -B "$R/solo_reserve_check.py" "$OBJDUMP" "$b" "$b-run" "$out/booking.json"
```
