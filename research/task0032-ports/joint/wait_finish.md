# X44 · Die fünf Abschaltfälle beim Warten auf Z

**Bei jeder der drei nachstehenden Kombinationen reichen die Zeitgrenzen
für alle fünf Paare bis zur ersten Empfangslücke.** Ob die Firmware
diese Bedingungen im gesamten Druckbetrieb einhält, ist offen.
Die Rechnung verändert weder die UART-Rate noch die Heizsteuerung.

Der [Vorgänger](wait_run.md) deckt unter den [gemeinsamen Bedingungen](wait_scope.md)
bei TX bis 84 alle 214 Paare während der Fahrt und 268 von 273 im
breiten Modell ab. Bei tatsächlichem Warten bleiben in der letzten
Gruppe fünf Paare mit 41.146 Paar-Phasen. Die Übernahme eines
Queue-Eintrags und das tatsächliche Warten sind getrennte Fälle.

## Welche Annahmen reichen für die fünf Paare?

Es gelten die 10.196 gemeinsamen Phasen auf Arduino #2995, warmer
Betrieb, I = 36, bei TX leerer Empfänger, erstes Byteende während TX,
mindestens 640 Takte zwischen Byteenden und COMPA frühestens bei 1.179.
Alle Zeitwerte zählen ab der Auswahl von TX. Die [Z-Frist](wait_deadline.md)
und die freien Abschlusstests müssen zur jeweiligen Timer1-Grenze passen.

| Zusätzliche Voraussetzungen bei TX bis 84 | Nächster Timer1 ab | Drittes Byte ab |
|---|---:|---:|
| Alle Abschaltgründe und Heizleistungen, alter Rückweg bis 618 | 1.499 | 1.870 |
| Bei HeatWait belegte Queue, M116, TX bis 74 und passende Bettfrist, sonst weiter TX bis 84 | 1.532 | 1.482 |
| Abbau mit 584 Takten, gültige Fristen und eingeschränkte Abschaltgründe | 1.403 | 1.353 |

Die ersten beiden Zeilen erfordern zusätzlichen Abstand auf dem Draht.
Für die [dritte Zeile](wait_direct.md) genügt bei lückenloser Übertragung
ein erster Byteabschluss ab Takt 73 innerhalb des TX. Voraussetzung
sind ausgeschalteter Ausgleich, Restbetrag ab 16 und gesetztes
Referenzbyte. An den beiden gemeinsamen Stopps entfällt HeatWait.
Dort und bei den Einstellungen gelten ruhende Messung und E-Richtung
null an den jeweiligen Prüfungen. Die Bedingungen für [M116](wait_cut.md)
in der zweiten Zeile gelten nur im HeatWait-Zweig.
Die Spalten dürfen nur innerhalb derselben Zeile kombiniert werden.

## Wie wird geprüft?

[Der Lauf](wait_finish.py) wertet die beiden TX-Grenzen 74 und 84
unabhängig aus. Ein dritter Auftrag prüft mit demselben Timer1-Graphen
den Maschinencode für die [Einstellungen](wait_settings.md) bei
`0x1168a`, [Bewegung und Druckgrenze](wait_stop_gap.md) bei
`0x246d0` und `0x33072` sowie die [direkte Abschaltung](wait_direct.md)
bei `0x27810` und `0x27812`. Alle fünf gehören zum alten Timer1 bei
`0xec26`. Die möglichen Folgeeintritte nach dem Widerruf benötigen
149 oder 227 Takte. [Die Zusammenführung](wait_finish_test.py)
verlangt dieselben Adressen und die zugehörigen Bedingungen aus
[der vorigen Auswertung](wait_check.py). Phasenzahlen einzelner
Alternativen werden nicht addiert.

[Der Prüfer](wait_verify.py) kontrolliert auch bei einem gespeicherten
Ergebnis die Vorgängerkette, die beteiligten Programme und die
Reichweite der Aussage. Die [Gegenproben](wait_verify_test.py)
umfassen beschädigte Berichte, einen gewechselten Vorgänger und
einen unpassenden Datumsvergleich. Der [statische Vergleich](step_date.md)
mit Arduino #3000 überträgt nur die gebundenen Aussagen.

## Wiederholen

Ab `research/task0032-ports` mit [den Referenzeingaben](../solo_auto.md#wiederholen)
und den dort erzeugten Berichten ausführen. Für einen Neuaufbau
einschließlich der Vorgänger `--refresh` ergänzen.

```sh
python3 -B joint/wait_verify.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 4 --report "$W/terminal.json"
python3 -B joint/wait_verify.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/vergleich.json" --date-pair "$W/integration" "$W/3000.zip" \
    --jobs 4 --report "$W/terminal-3000.json"
```

| Ergebnis | SHA-256 |
|---|---|
| Arduino #2995, seriell und parallel | `d5608c7ef5388481183e9c4e5abedfe702c38316fc8796f8007b351107bb77f7` |
| Mit statischem Abgleich für Arduino #3000 | `350485a54d6cea4cf967836de46a487444829d18bebed126ec680b5a753c449f` |

Ohne Zusatzannahmen bleiben die ursprünglichen 214 bzw. 273 Paare
offen. `conditional=True`, `firstGapOnly=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
