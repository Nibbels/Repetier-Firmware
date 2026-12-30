# X44 · Timer1 und Z an jedem langen inneren X-Schritt

**In den vier instrumentierten Fahrten waren alle 25.720 langen
inneren X-Schritte bei der Auswahl vor `0xe802` bereits ausgeglichen.**
19.756 davon hatten eine von null verschiedene Korrektur. Alle
326 Vergleiche vor Takt 1.247 entstehen aus dem nominalen Auftrag
und dem bereits erreichten Timerstand. Die Fahrten belegen keine
Unerreichbarkeit anderer Z-Zustände.

Der [Prüfer](wait_activesample.py) verbindet das Lesen von TCNT1, den
alten Vergleich, Z-Zeitbasis, Stufe, Ziel, Ist, den Auftrag in r12 bis
r15 und den tatsächlich geschriebenen TOP mit der
[X-Flanke](wait_activevisits.md) und der [UART-Auswahl](wait_activeoffer.md).
Eine unterbrochene CLI erscheint nach RETI ein zweites Mal. Nur die
erste Auswahl zählt. Die vier alten JSON-, OBS- und Besuchsdateien
müssen bytegenau passen. Vier weitere Prüfsummen binden die neuen
Zeitproben. Bei offener Korrektur, Zwischenprobe bei `0x31008` oder
einem abweichenden Rückweg bricht der Prüfer ab.

| Pause in ms | UDRIE0 an | Fällig vor 1.247 | Davon UDRIE0 an | Nächste Auswahl vor 1.532 mit UDRIE0 an | TX gewählt insgesamt |
|---:|---:|---:|---:|---:|---:|
| 0 | 188 | 81 | 6 | 10 | 2 |
| 200 | 189 | 80 | 6 | 13 | 2 |
| 275 | 170 | 83 | 6 | 11 | 2 |
| 500 | 175 | 82 | 6 | 11 | 2 |

In allen 45 Fällen der vorletzten Spalte war das Senderegister belegt.
Die beiden TX je Lauf liegen außerhalb dieser Gruppe. Der früheste
Vergleich jedes Laufs betrifft N30, erste innere X-Flanke, mit UDRIE0
aus. C = 2.916, D = 3.146. Der neue Vergleich ist nach
3.146 + 1 − 2.916 = **231 Takten** fällig. Der Vektor wird nach
**232 Takten** ausgewählt. Die Rechnung prüft in allen 25.720 Fällen
die Fälligkeit gegen beide Flagproben und die nächste Timer1-Zeile.
Kein Vergleich benötigt dort die Untergrenze der letzten Probe plus
128. Für die Gleichheit gilt der [eigene Nachweis](wait_activesettled.md).

## Wo die bisherige Timer1-Annahme tatsächlich geprüft wurde

| Pause in ms | Positive Kopfproben | Bis dahin höchstens | Temperaturdurchläufe | Davon mit Timer1 über 1.716 | Größte Eigenzeit darin |
|---:|---:|---:|---:|---:|---:|
| 0 | 269 | 2.016 | 88 | 9 | 3.684 |
| 200 | 269 | 2.107 | 89 | 10 | 3.684 |
| 275 | 269 | 2.016 | 89 | 10 | 3.684 |
| 500 | 270 | 2.016 | 91 | 11 | 4.349 |

Die Probe beginnt schon beim CALL bei `0xf556` und endet beim ersten
positiven Kopfladen von zwei möglichen. Sie enthält auch den Vorlauf.
Die einzelne `wait`-Ausgabe je Lauf liegt bei 114.388.050 vor N15.
Bei keiner positiven Probe überstieg eine Timer1-Eigenzeit 1.660.
Die Temperaturintervalle ab `0x2b796` bis vor `0x2ba12` umschließen
beide 98er-Fenster und weitere Arbeit. In jeweils fünf dieser Intervalle
gibt es auch eine Teilfolge über der alten Anzahlgrenze. Das lokalisiert
die [Überschreitungen](wait_activebudget.md) auf größere Abschnitte.
Es ordnet sie keinem einzelnen der beiden Fenster zu. Bei allen 357
Eintritten war der Sendering leer. Die [neue Rechnung](wait_activecharge.md)
deckt unter ihren Voraussetzungen auch Rückstand.

Kein Eintritt in die beiden blockierenden Warteschleifen oder in
`0xf5b2`, `0x711a` und `0x27812`. Bei allen 1.273.743 Proben vor
`0xf152` über `0x7110` sind Blockierfehler, die unteren sieben
Empfangsverlustbits und Wiederholungsphase null. Kein Beleg für
alle möglichen Vorgeschichten, keine Hardwarefreigabe.

## Wiederholung

Je Pause mit den [Eingaben des Beobachters](wait_observe.py) in ein
frisches Verzeichnis schreiben. Parallele Aufrufe für verschiedene
Pausen verwenden getrennte Dateinamen.

```sh
python3 -B -m unittest joint.wait_activesample_test
python3 -B joint/wait_activesample.py "$MS" "$SKETCH" "$W/2992.zip" "$BOOT" "$OBJDUMP" "$APP" "$W/2995.zip" "$RUN"
python3 -B joint/wait_activesample.py check "$RUN" | sha256sum
```

SHA-256 der gemeinsamen Ergebniszeile für 0, 200, 275 und 500 ms samt LF
`d31ac96a806f6a1dc0af21dd54352446e8467134bd7a110d5e6f439ef8e2bdb9`.
