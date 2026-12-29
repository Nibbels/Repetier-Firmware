# X44 · Welche Pakete gleichzeitig mit einer Heizfreigabe eintreffen

**In den vier vollständigen Fahrten überschneidet sich keine der
untersuchten Hotend-Freigaben mit einem Binärpaket.** Auch die
beiden Freigaben bei leerer Queue in der 500-ms-Pause liegen zwischen
den Paketen. Ein Abstand von mindestens **5.447 Takten** bleibt
selbst bei Erweiterung jeder betrachteten Stelle um 537 Takte.

| Pause | Freigaben bis LF273 | Davon bis zum Ende von N273 auf der Leitung | Aktiver Zeiger | Belegt ohne aktiven Zeiger | Leere Queue |
|---:|---:|---:|---:|---:|---:|
| 0 ms | 20 | 17 | 19 | 1 | 0 |
| 200 ms | 20 | 18 | 19 | 1 | 0 |
| 275 ms | 21 | 19 | 20 | 1 | 0 |
| 500 ms | 23 | 21 | 20 | 1 | 2 |

Die Zählung beginnt beim Sendestart N15 und endet beim letzten
vollständig übertragenen Antwort-LF. Viele dieser Takte sind in den
vier Fahrten identisch. Die Summe von 84 Beobachtungen ist keine
Stichprobe unabhängiger Phasen.

## Drei getrennte Prüfungen

1. [Der Prüfer](wait_grants.py) verlangt die vollständige
   [Ausgabeprüfung](wait_actual.md) und ordnet jeweils eine IN-Grenze
   bei `0xe436`, eine CLI-Grenze einen Takt später bei `0xe438` und
   einen OCR3A-Schreibzugriff 291 oder 295 Takte nach der CLI einander
   zu. Weitere Besuche derselben Grenze würden diese Zuordnung
   verwerfen. Ein Vergleich mit allen 259 Leitungsintervallen
   einschließlich der Endpunkte verwendet das Intervall vom IN bis
   537 Takte nach der CLI. Die [breite Zeitgrenze](grant_clock.md)
   dient hier als zusätzliches Vergleichsfenster. Die 537 Takte
   sind keine Messung der tatsächlichen Sperrdauer.
2. Jeder der 2.413 UDR-Schreibzugriffe pro Fahrt liegt 42 Takte
   nach Beginn eines 74 Takte langen TX-Dienstes. Der Prüfer fordert
   unabhängig davon nach der letzten Veröffentlichung und vor dem
   IN einen weiteren [Leerdienst mit 61 Takten](wait_tx.md), der
   UDRIE0 abschaltet. Dessen Ende liegt mindestens 20.713 Takte
   vor dem IN. Beide Ringindizes sind bei IN und CLI gleich.
   Im Vergleichsfenster beginnt weder ein TX-Dienst noch eine neue
   Veröffentlichung. Ein leerer Softwarepuffer allein würde die
   Abschaltung noch nicht belegen.
3. Der Zeiger wird aus einzelnen Bytezugriffen rekonstruiert.
   Der erste belegte Platz der V2-Phase hat Index 16.
   Jede Freigabe eines Bewegungsplatzes verschiebt den erwarteten
   Index modulo 40. An jedem beobachteten IN und CLI muss ein
   aktiver Zeiger genau auf diesen 65-Byte-Platz zeigen.
   Belegung und Zeiger werden getrennt geprüft. Bei der ersten
   CLI bei 120.870.383 sind acht Plätze belegt und der Zeiger ist
   null. Bei 149.691.170 und 151.289.013 im 500-ms-Lauf sind beide
   Werte null. An allen übrigen Stellen zeigt der Zeiger auf einen
   aktiven Eintrag.

Der kleinste Abstand entsteht nach N66 vor dem IN bei 125.671.562,
noch vor der gemeinsamen Sendepause. Der Auftrag fordert nur das
Hotend an. Diese Beobachtung trifft keine Aussage über andere
Sendefolgen, Phasen oder zwei gleichzeitige Heizanforderungen.

Ab `research/task0032-ports` mit [den Aufzeichnungen](wait_observe.md).

```sh
python3 -B joint/wait_grants.py "$out"
python3 -B -m unittest joint.wait_grants_test joint.wait_actual_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`990554fbf66dd35b720c8b8681b1b91a753ed5534af6f4c7bd6ba9c03705e9b0`.
