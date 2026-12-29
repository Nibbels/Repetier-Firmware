# X44 · Welchen Tastgrad ein abgebrochenes M116 hinterlässt

Bei `0x2d216 × 0x27812` genügen für die lange Abschaltung **783 Takte**.
Die [Prüfung der zwölf Paare](faults.md) erlaubt bei TX bis 74 bis zu
786 Takte für den Vordergrund. Bei 386 Takten altem Timer1-Rest und
33 Takten bis zum Lesen ergibt sich höchstens 1.276. Die Grenze gilt
auch mit Z-Schwelle 15, ohne Zusatzbedingung für die nächste Auswahl
von COMPA oder Timer1 und unabhängig von der Position des TX im alten
Timer1. Es gelten weiterhin die 10.196 gemeinsamen Phasen der ersten
Empfangsfolge.

Der [Prüfer](heatwait_duty.py) wiederholt die
[Warteprüfung](heatwait.md). M116 muss zwischen zwei Beobachtungen
einen Teilnehmer verloren haben. Während dieses Dienstes bleibt die
Queue belegt. Für jedes entfallene Bit verlangt der Programmweg eine
Nullanforderung des zugehörigen Kanals.

| Entfallen | Maskenwechsel | Abschaltung höchstens | TX bis 84 bei altem Rest 386 |
|---|---|---:|---|
| Hotend | 1 → 0, 1 → 2, 3 → 2 | 783 | Bis TX 77 abgedeckt |
| Bett | 2 → 0, 2 → 1, 3 → 1 | 754 | Abgedeckt |
| Beide | 3 → 0 | 730 | Abgedeckt |

Die drei Schreiber eines Sollwerts werden getrennt geprüft. `0x2b290`
übernimmt nur einen aktiven Wert. Die beiden anderen erreichen
`0x2b04c` mit Tastgrad null vor der Veröffentlichung. Der Kanal ergibt
sich aus dem ersten Byte desselben Reglers. Der Widerruf schreibt
null nach `0x07ec` plus Kanal. Die Interrupts können nur löschen.

Die einzige mögliche positive Veröffentlichung im letzten Dienst
stammt aus dem PID-Regler. Der Zugang zur Selbstkalibrierung verlangt
an `0x15be2` eine leere Queue. Bei `0x2bf78` kann der Regler nur dann
eine positive Leistung anfordern, wenn der Vergleich an `0x2befc`
denselben Sollwert wie in M116 als aktiv erkennt. Zwischen Lesen und
Anfordern bleiben nur Sollwertänderungen über eine Fehlersperre.
Eine solche Sperre verhindert den angenommenen M116-Fehlerweg beim
abschließenden Test von Terminalbyte oder Sensorfehler. Die Verfolgung
setzt weiterhin gültige Reglerzuordnung, Stack, Register und die
[Eigentümerschaft der indirekten Zugriffe](../solo_auto_thermal.md) voraus.

Aus `research/task0032-ports` mit aktiven Assertions ausführen.

```sh
python3 -B joint/heatwait_duty.py /pfad/1b16d032 /pfad/2995.zip
```
