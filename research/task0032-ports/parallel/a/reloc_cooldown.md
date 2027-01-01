# X44 Solo · Kalibriertes E-Intervall und geteilte Wartezeiten

Der [Prüfer](reloc_cooldown.py) verfolgt auf beiden [X44-Bildern
aus #3006 und #1442](reloc_native_pair.md) die Übernahme eines
geänderten Intervalls, die Vorhaltänderung von null auf zwei,
gegebenenfalls die DIR-Wahl, zwei Vorwärtspulse und das Warten bis
zum Abschalten. Die ersten drei Einstellungen verwenden die X44-Dichte
für E16, E32 und E64 bei 25 mm/s. Die weiteren drei prüfen gezielt
lange Intervalle. Die EEPROM-Blöcke für Geometrie und Vorschub werden
einzeln vom AVR-Programm akzeptiert. Daraus folgt keine Freigabe einer
beliebigen Kombination von Einstellungen.

| Schritte/mm | mm/s | I in Timer0-Ticks | Warteabschnitte | B | F | D |
|---:|---:|---:|---|---:|---:|---:|
| 140 | 25 | 72 | 72 | 8.970 | 21.633 | 20.578 |
| 280 | 25 | 36 | 36 | 6.666 | 19.585 | 18.530 |
| 560 | 25 | 18 | 18 | 5.514 | 19.585 | 18.530 |
| 123 | 8 | 255 | 254 + 1 | 25.044 | 37.707 | 36.652 |
| 140 | 7 | 256 | 254 + 2 | 25.108 | 37.771 | 36.716 |
| 280 | 1 | 893 | 254 + 254 + 254 + 131 | 74.600 | 87.263 | 86.208 |

Bei gleicher und entgegengesetzter Ausgangsrichtung wird jeweils
das alte Ziel bei Abstand null oder eins übernommen oder bei zwei neu
gesetzt. Jede Fortsetzung ohne Flanke verbraucht genau den nächsten
Abschnitt, unverändert bleiben Richtung, Vorhalt und offene Menge.
Ein alter naher Vergleich lässt zunächst den gesamten Rest stehen.
Auch nach der letzten Flanke muss das volle Intervall verstreichen,
bevor das Programm abschaltet. Die beobachteten Pulse sind 31
CPU-Takte HIGH. Von der TCNT0-Probe bis zur letzten Flaglöschung,
einschließlich zweier Takte für den Schreibbefehl, zählt der Prüfer
bei den neu gesetzten Zielen höchstens 48 Takte. Das liegt innerhalb
des kürzesten hier geprüften Compare-Fensters von 64 Takten.

## Bedingte Zeitrechnung

Der Interpreter setzt den Zähler beim Eintritt künstlich auf den
jeweils programmierten Zielwert. Die letzten drei Spalten sind
**berechnete Obergrenzen in CPU-Takten** unter den Voraussetzungen
des [regulären COMPA-Dienstes](reloc_timer.md). Die Prüfung der
Zustandswechsel liefert selbst keine Auswahlfrist.

Für einen Abschnitt von s Ticks fallen s + 1 bis zum programmierten
Vergleich und höchstens ein weiterer bis zum Flag an. Pro Abschnitt
wird R = 3.963 + 262 + 9 = 4.234 vollständig neu angesetzt. Die
Abschnitte beginnen am jeweils frisch abgelesenen Zähler. Bei festem
I, korrekter Uhr, gültigem Rest, fortbestehendem ausführbaren Auftrag
und ohne Widerruf, Reset oder erneute Kalibrierung genügen damit

* C(n) = 64 n + ⌈n / 254⌉ (128 + R) für n positive Warteticks,
* B = C(I) je Folgepuls in gleicher Richtung,
* F = 1.378 + 128 + R + C(max(I, 40)) + C(40) + 1 ab ausführbarer
  Buchung bei Aktivierung binnen 1.378 Takten,
* D = F − 1.378 + 323 unter denselben Bedingungen ab Eintritt in
  `drain()` bei Aktivierung binnen 323 Takten.

F und D berücksichtigen ein nahes altes Ziel, die höchstmögliche
Restzeit einschließlich vorheriger DIR-Wahl, gegebenenfalls eine neue
DIR-Wahl und einen Randtakt wie bei der [Rechnung für I = 36 bis 40](../../advance/interval.md).
Die Berechnung setzt die genannte Auswahlfrist je Vergleich voraus,
auch bei sehr kurzen Reststücken. Die Nachweise für [COMPB und
Überlauf](reloc_timer.md) haben eigene Intervallbedingungen.
Die [Saldo- und Altersgrenzen](reloc_debt.md) für feste Profile mit
I = 36 bis 40 dürfen nicht unverändert auf andere Kalibrierungen
übertragen werden. Insbesondere fehlen in F das Warten auf eine
ausführbare Buchung und in D die Zeit bis zur Entleerungsanforderung.

## Wiederholung

Wie bei [reloc_clock](reloc_timer.md) ab `research/task0032-ports`,
mit CPython und aktiven Assertions. `BASE`, `ORIGINAL` und `BEFORE`
sind #2992, #1436 und #3000. Die restlichen Werte stehen bei der
[Bildpaarung](reloc_speed.md).

```sh
export PYTHONPATH="$PWD/parallel/a:$PWD${PYTHONPATH:+:$PYTHONPATH}"
python3 -B parallel/a/reloc_cooldown.py "$BASE" "$ORIGINAL" "$OBJDUMP" "$BEFORE" --pair "$BUILD" "$ASHA" "$NSHA" "$A" "$N"
```

SHA-256 der Ausgabe mit LF und den Archivnamen `3006.zip` und
`1442.zip` ist
`cc0803ab7f0bd5f11a68bb8fe5cb7d103c40f8b40840d287547e7e5e2246352d`.
