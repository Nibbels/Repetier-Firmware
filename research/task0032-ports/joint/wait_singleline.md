# X44 · Zwei stehende Einzelschritte mit X und E

**Eine neue Buchung kann die Richtungswahl vor Vergleich 15
zeitlich treffen.** Nach zwei gleich langen Linien mit je einem
Schritt X und E sind mit ECMP drei Vorwärtsschritte offen.
Wird der letzte Platz frei, liegt die Wahl D bei −7.157.
Mit einem weiteren Platz liegt sie bei −7.079. In beiden Fällen
läuft D **im produktiven Timer1 vor der X-Flanke**. Die
[Rückkehrgrenze der späten Vorhaltfreigabe](wait_junction.md)
darf auf diesen frühen Start nicht übertragen werden.

Der [Prüfer](wait_singleline.py) trennt zwei Versuche. Er erzeugt
den E-Zustand mit dem Planer und dem Timer1. Für die Zeitmessung des
letzten Timer1 übernimmt er den Bewegungszustand und setzt die Z-Uhr
sowie die Peripheriephase gesondert. Ein gemeinsamer Vorlauf mit
Z-Korrektur, Empfang und Heizregler ist offen.

## Wie der gehaltene Schritt entsteht

* Ausgangspunkt ist ein vorbereiteter regulärer Abschluss bei
  q = h = 0, rückwärtigem DIR, Advance und ruhender E-Uhr mit
  I = 36. X, E und Z sind bereit. Es gibt keine Entleerung.
* Bei einem veröffentlichten Altplatz verarbeiten
  `setSegmentGeometry` und `prepareCheckedMove` X = E = +1,
  98 mm/s, 152,38 bzw. 280 Schritte/mm und Advance 20.
  Die Primärachse ist E. Es ergeben sich Beschleunigung 228.570,
  Vorhaltfaktor 1.310 und **vMax = 42**. Der Test verwendet
  diesen Planereintrag für jede Veröffentlichung bei Tiefe eins.
  Die Eingabeschritte, der Planerzustand der kurzen Linien und der
  angeforderte E-Wert eins sind vorbereitet.
* Jeweils noch während eines aktiven Platzes wird der Nachfolger
  veröffentlicht. `updateLookahead` lässt beide Endraten null.
  Bei Tiefe eins ist `storeRepeat` gesperrt. Nach Veröffentlichung
  genügt die Tiefe zwei auch für `extendLookahead` noch nicht.
  Der erste alte Abschluss durchläuft `finishQueuedSegment`.
* Je Linie folgt die [Aktivierung aus der Ruhe](wait_activation.md).
  Für 42 beträgt die Sollperiode aufgerundet 32.000.000 / 42 =
  761.905. Einschließlich Vergleichstakt sind das bei erledigtem Z
  **22 × 32.769 + 40.988 = 761.906**. Alle 22 Zwischenaufrufe
  lassen das Segment aktiv und die E-Uhr aus.
* Der erste produktive Timer1 bucht genau einen Schritt und schließt
  den Platz. Gegen DIR bleibt q = +1 gehalten. Nach der nächsten
  Aktivierung und den Zwischenaufrufen gilt unverändert h = 0,
  q = +1. Beim zweiten produktiven Timer1 startet die Grundbuchung
  auf q = +2 den Timer. Ein ECMP-Übertrag erhöht weiter auf +3.
  Bei einem Verhältnis von 419.431 / 2²³ reicht der Anfangsrest
  18 × 419.431 für den Übertrag erst im zweiten Aufruf. Rest null
  ergibt bei derselben Einstellung keinen Übertrag.

## Zeitmessung im zweiten produktiven Timer1

Null ist der Eintritt in die Heizfunktion. Vorgaben wie beim
[vorbereiteten Z-Warten](wait_prior.md) sind die negative Korrektur
−400, Schwelle 320, Stufe 15 und eine Zeitbasis, die bei Vergleich
17 genau 51.017 Takte ergibt. Damit wird im produktiven Aufruf kein
Z-Puls fällig. Die lange erste Periode allein erzeugt diese Z-Uhr
nicht. Dazu wäre zuvor eine passende physische Flanke nötig.

Die CPU wählt Timer1 beim frischen Treffer. Einziger weiterer Dienst
ist das verschachtelte COMPA zur Richtungswahl. Timer0 läuft mit
Teiler 64 und Zähler 213 bei null. Das alte A-Flag ist gesetzt und
maskiert, das vorige B und der vorige Überlauf sind erledigt.
Geprüft sind die alten OCR-Abstände 0, 1, 2, 10 und 255 bei der
Probe, beide Annahmeregeln nach SREG und beide Folgetreffer.
Separat führt der Prüfer `startTimer(+2)` mit sämtlichen 256
Abständen aus. Die alte Gleichheit oder ihr unmittelbarer Nachfolger
spart jeweils 18 Takte.

| Zweite Buchung | Timer1 bei leerer Queue | Timer1 bei einem Restplatz |
|---|---:|---:|
| +1, ECMP aus | 1.614 / 1.632 | 1.536 / 1.554 |
| +1, nur Rest fortgeschrieben | 1.651 / 1.669 | 1.573 / 1.591 |
| +2, mit Übertrag | 1.695 / 1.713 | 1.617 / 1.635 |

Die Eigenzeiten laufen von Auswahl bis einschließlich RETI. Links
steht jeweils der kurze, rechts der lange Start. D kostet weitere
**180** Takte und liest TCNT0 bei +133. Rückwärts wären es 183 und
+136. Ein Puls kostet in beiden Richtungen 231 und liest bei +184.
Die letzte TCNT1-Probe hebt den angeforderten TOP 1.000 auf die
gemessene Phase plus 160. Der neue Treffer folgt 161 Takte nach
der Probe und 70 nach RETI. Gemessen wird beim Registerzugriff des
AVR-Modells. Andere Dienste können diese Zeiten verschieben.

| +2 unmittelbar vor | Restplätze | Timer1-Auswahl, kurz / lang | D | Flag für den ersten Puls |
|---|---:|---:|---:|---:|
| 15 bei −5.962 | 0 | −7.907 / −7.925 | −7.157 | −4.352 |
| 15 bei −5.962 | 1 | −7.829 / −7.847 | −7.079 | −4.288 |
| 16 bei −2.961 | 0 | −4.906 / −4.924 | −4.156 | −1.344 |
| 16 bei −2.961 | 1 | −4.828 / −4.846 | −4.078 | −1.280 |

Für das [ursprüngliche Auswahlfenster](wait_release.md) des
Zielpulses von −1.785 bis −1.720 verschiebt sich D vorwärts um
drei Takte. Vor 15 bleibt −8.326 bis −7.045 zulässig. Die beiden
Fälle mit +2 liegen darin. Vor 16 verlangt das ursprüngliche Fenster
−5.318 bis −4.485, also mindestens 1.524 Takte Abstand zum Treffer.
Die gemessenen Abstände einschließlich aller +1-Fälle sind mit
Restplatz 1.051, 1.052 oder 1.117 und ohne Restplatz 1.129,
1.130 oder 1.195. Keiner reicht dafür. Das ist eine Aussage über
diese Dienstfolge und dieses Auswahlfenster. Eine andere Lage des
Zielpulses oder weitere Unterbrechungen erfordern eine eigene Rechnung.

## Wiederholung

Mit aktiven Assertions und den [gebundenen Eingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen.

```sh
python3 -B joint/wait_singleline.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
python3 -B -m unittest joint.wait_singleline_test joint.wait_activation_test joint.wait_writers_test
```

Die vier Programme stimmen an allen 4.213 abgerufenen
Befehlsadressen und in den 120 Zeitproben je Programm überein.
Die [Tests](wait_singleline_test.py) prüfen unter anderem die
Fenster unabhängig auf dem Timer0-Raster. SHA-256 der sortierten
JSON-Zeile mit LF ist
`bf21a0e5cf162bc2baafe2849bc617ef24ec46fb834132c5c489122e87f62190`.

`conditional=True`, `preparedZ=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
