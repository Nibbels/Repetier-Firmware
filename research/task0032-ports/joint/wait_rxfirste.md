# X44 · Erste E-Buchung und COMPA während N15

**Beim ersten X-Schritt bleibt COMPA gesperrt.** Die erste positive
Buchung reicht bei eingeschaltetem Advance und unbekannter Richtung
noch nicht zum Start. Das gilt auch für den gesamten Folgedienst und
bis zur zweiten Buchung im 351. X-Schritt. Diese Aussage benötigt
keine obere Schranke für die Antwortzeit von COMPA.

## Anfang und zulässige Schreiber

Der [Prüfer](wait_rxfirste.py) erweitert den [gebundenen Schnitt](wait_rxwakeup.md)
bei C + 77.695 auf Arduino #2995. Im Speicher stehen beide Salden,
Richtung, Drain-Flag, ECMP-Verhältnis, Rest und alle Überfahrwege
auf null. Intervall und Wartezeit betragen 36. TIMSK0 ist 5,
Advance eingeschaltet und nur `MotorsDisabled` gesetzt. Bei der
[erfolgreichen Aktivierung](wait_rxwakesuccess.md) löscht
`0x313ba…0x313c0` das Bit 2 der Sperrmaske. Die beiden Zugriffe
bei Alter 0 und 26 lassen die Maske in der Ausführungsprobe auf 4,
der Zugriff bei 27 setzt sie auf null.

Es gelten der dortige normale G1-Ablauf, unveränderte Konfiguration
und Werkzeugwahl, kein direkter Auftrag, Druckwächtereingriff,
Heizfehler, Endanschlag, Stopp, Pause oder sonstige Sperre.
Die fünf benannten Drain-Aufrufe gehören zu Pause, Ende, Stopp
oder einem Wartepfad mit leerer Queue. N15 bleibt bis zum Abschluss
belegt. Die [Geometrie](wait_rxwakez.md) liefert an allen 1.403
Positionen eine relative Betthöhe von null. Damit ist der Anstieg
auch in beiden Übergangsfällen der Ausblendung null. Eine erneute
ECMP-Veröffentlichung kann keinen Zusatzschritt auslösen.

Bei der Energieplanung liegen Start und Ziel höchstens bei 14.939².
Der normale Anstieg endet spätestens am Ziel, die begrenzte
Fortschaltung bleibt zwischen bisheriger Energie und Ziel oder
meldet einen Fehler, die Bremsrampe fällt. Damit gilt für jede
erfolgreiche Grenze `completedRate × 3 ≤ 44.817 < 65.536`.
`trackLead` behält den Vorhalt null. Die Aufrundung beim Abbau
erfordert einen kleineren ganzzahligen Zielwert als den alten Vorhalt.

## Verknüpfte Rechnung

Die E-Phase startet bei null, verliert je X-Schritt vier und erhält
bei negativem Ergebnis 1.402 zurück. Die 1.402 Aufrufe von
`0x2d244` bis vor `0x2d352` buchen bei **1, 351, 702 und 1.052**.
Auch mit zurückgehaltenem COMPA bleiben höchstens vier Schritte
offen. Bei der ersten Buchung geht `0x2ee0c` direkt nach `0x2ee76`.
Mit bereits positiver Richtung, gesetztem Drain-Flag, ausgeschaltetem
Advance oder einem vollen ECMP-Zusatzschritt erreicht hingegen
jede Gegenprobe schon beim ersten Schritt `0x2ee72`.

Ab dem zweiten Eintrag in den Saldo werden alle 256 Differenzen
zwischen OCR0A und TCNT0 geprüft. Die Zählerprobe bei `0x2ee12`
liege bei t relativ zu C. Im Interpreter ist t das Ende des
eintaktigen IN. Das gilt auch bei Gleichstand mit einem Zählertick. Für Gleichheitsabstand d erscheint das
Flag auf dem Raster C + 666 + 64 k beim ersten Tick nach t plus
d weiteren Ticks. Ab t sind das 64 d + 1 bis 64 (d + 1) Takte.

* Bei alter Differenz 0 oder 1 bleibt das Ziel erhalten. Bis zum
  abgeschlossenen STS bei `0x2ee72` vergehen neun Takte ab IN-Beginn.
  Das Flag kann bereits warten. Der erste Start behält Rest 36.
* Sonst programmiert der erste Start d = 37 und benötigt 47 Takte
  ab IN-Beginn einschließlich STS. Bei späterem Neustart mit Rest null gilt
  d = 2 bei 27 Takten. Die alte und die neue Gleichheit sind in
  beiden Fällen frühestens 65 Takte nach der Probe möglich.

| COMPA ab Auswahl | Beginn des IN | d | Bis einschließlich RETI |
|---|---:|---:|---:|
| Rest 36 abwarten | 109 | 37 | 156 |
| Richtung setzen | 132 | 41 | 180 |
| Positiver Puls | 183 | 37 | 231 |
| Sperren | entfällt | entfällt | 145 |

Die Werte in `A` sind die Befehlsanfänge. Für das folgende Flag
verwendet `next_flag` die tatsächliche Zählerprobe einen Takt später.
Das ergibt bei einer Tickgrenze einen um 64 Takte späteren Termin.
Der [Grenztest](wait_rxfirste_test.py) prüft beide Seiten für alle
drei neu programmierenden Dienste. Die Flagzeiten der vier
Referenzfahrten und die Obergrenze für die ganze Folge bleiben gleich.

Für die vollständigen Folgen gelten zusätzlich die
[Timer- und Antwortbedingungen](wait_activequota.md), insbesondere
höchstens 3.963 Takte bis zur Auswahl des durchgehend freigegebenen
A und kein fälliger Heizablauf. Der erste Start erfordert optional
einen Wartedienst, dann Richtung, zwei Pulse und Sperren. Die beiden
weiteren Starts benötigen jeweils Puls und Sperren. Schon 349
dazwischenliegende Schritte ohne E-Buchung kosten allein im geprüften
Abschnitt 349 × 137 = 47.813 Takte. Das übersteigt
9 + 5 × (3.963 + 231 + 42 × 64) = 34.419 für die längste Folge
ab Zählerprobe. Somit bleibt Zeit bis zur nächsten Buchung und
auch bis zum letzten Schritt von N15. Insgesamt fallen **acht
oder neun Auswahlen mit 1.539 oder 1.695 eigenen Takten** an.

## Unabhängiger Vergleich und Wiederholung

Alle vier Aufzeichnungen zeigen X1 bei +949.415 und X2 bei +969.727.
X351 liegt bei +2.037.420, X352 bei +2.039.307. Erst bei +2.039.642
beginnt COMPA mit dem Richtungswechsel. Die weiteren Flags folgen
den Zählerproben und alle vier positiven E-Flanken erscheinen je
115 Takte nach ihrer Auswahl. Die Aufzeichnungen dienen dem Vergleich.
Die Rechnung endet vor einer Aktivierung von N16.

Ab `research/task0032-ports` mit der unveränderten Zeile
`WAIT_RXWAKECUT` samt LF als `CUT` ausführen.

```sh
python3 -B -m unittest joint.wait_rxfirste_test
python3 -B joint/wait_rxfirste.py "$ZIP2995" "$FIRMWARE" "$CUT" "$TRACES" | sha256sum
python3 -B joint/wait_rxfirste.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | tail -1 | sha256sum
```

SHA-256 der Rechnung mit LF
`8f298b26260ef859db1b00255e2dd092d440da79247962b37875c136c65dd1e3`.
Die zusätzliche Ausgabe auf dem vorhandenen Speicher- und Registerabbild
ergibt `f20970f3f4f9f35cdf89d85976daf374abd4fb046dada7df3461dead5d1c4bef`.
Die [Tests](wait_rxfirste_test.py) prüfen Änderungen am Schnitt,
Zielerhalt, Überlauf und Trennungsgrenze. Keine Hardwarefreigabe.
