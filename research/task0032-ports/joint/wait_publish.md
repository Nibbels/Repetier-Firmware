# X44 · Kann das Z-Ziel nach der späten Rücksetzung noch wechseln?

**Die Rücksetzung bei +760.869 passt nicht zum geprüften
Heizregler.** Der [vorbereitete Zeitverlauf](wait_prior.md)
braucht selbst bei kostenloser Z-Veröffentlichung und ohne
Anrechnung des Zwischenaufrufs 1.072 Vordergrundtakte mehr als
verfügbar. Die Veröffentlichung allein könnte in die Lücke passen.

Das Ergebnis betrifft den [Verlauf mit drei Z-Flanken und
Rücksetzung](wait_age.md) auf Stufe 15. Bei den übrigen dort
beschriebenen Verläufen entfällt der späte Zielwechsel. Diese
Rechnung entscheidet sie nicht.

## Wer ein neues Z-Ziel veröffentlichen kann

Der [Prüfer](wait_publish.py) bindet die 200 Quelldateien und
kontrolliert alle direkten STS auf die vier Zielbytes ab
`0x046a`. Die Gruppen bei `0x7d98`, `0xd888` und `0x23c26`
schreiben null. Nur `recalculateZCompensation` ab `0x7442`
schreibt einen variablen Wert. Seine vier Aufrufe bei
`0x9ec8`, `0xb372`, `0x1f60c` und `0x3637e` gehören zum
Vordergrund. Es gelten intakte Objekte, r1 = 0 im normalen
Aufrufkontext, keine fremden indirekten Schreibzugriffe,
kein Reset und keine erneute Initialisierung.

* `Commands.cpp` prüft den Kompensationstakt in der regulären
  periodischen Bearbeitung vor dem Temperaturdienst. Beim
  Diagnosezugriff liegt die Prüfung erst danach.
* `EepromZoneAvr.cpp` erlaubt beim laufenden EEPROM-Dienst
  die Neuberechnung nach dem Temperaturdienst.
* `GCodeMotion.cpp` berechnet in `finishMotion` den Endpunkt
  nach dem Warten auf alle Ausgänge. Der aktive Einzelschritt
  erfüllt diese Wartebedingung noch nicht.

`BedMesh.cpp` berechnet Bettform, Offset und ECMP-Verhältnis
vor der Sperre. Ein COMPB-Takt oder eine Offsetänderung allein
ersetzt diese Übergabe nicht. Ein vor dem Zwischenaufruf
unterbrochener Vordergrund könnte jedoch unmittelbar vor der
Sperre fortsetzen. Die lokale Gegenprobe beginnt bei `0x78e8`
mit vorbereiteter Form −322, Offset null und ECMP 419.430.
Ab dort sind nach 20 Takten die vier Z-Bytes und nach 28 die
vier ECMP-Bytes geschrieben. Bis zur Wiederherstellung von
SREG ergeben sich je nach [Sense-Freigabe](wait_mesh_gate.md)
34, 47 oder 49 Takte. Bei inzwischen ausgeschaltetem Ausgleich
endet die Sperre nach acht Takten ohne Veröffentlichung.

## Wofür die Zeit fehlt

Die zweite [Linie mit je einem X- und E-Schritt](wait_singleline.md)
ist aktiv. Relativ zum produktiven Treffer liegt der letzte
Zwischenvergleich bei −1.037. Der Prüfer startet diesen Aufruf mit
Ziel und angewendetem Wert null, Stufenbyte 140 für negative Richtung,
Alter −1.071 und altem TOP 43.085. Timer1 erreicht Stufe 15,
Alter 42.015 und TOP 1.036. Nach 574 eigenen Takten endet er
bei −463, ohne Flanke. Bis zum produktiven Aufruf muss das Ziel
wieder −322 sein. Weitere Dienste können die verfügbare Zeit
verkürzen.

Für den zweiten Zeitbezug liegt null beim Eintritt in die
Heizfunktion. Der produktive Timer1 mit ECMP-Übertrag und
verschachteltem Richtungsdienst endet in allen vier Proben
bei −6.032. Die Queue wird leer oder behält einen Platz.
Beide geprüften alten OCR0A-Abstände führen zum nächsten
Treffer bei −5.962. Während des gesamten produktiven Timer1
kommt der Vordergrund nicht zum Zug.

Der [Regler](wait_chain.md) beginnt bei `0x2b740`. Bis
`0x3ba38` bei −3.090 verbraucht er bereits **5.051 eigene Takte**.
Auf dem gesamten Weg gibt es keinen Aufruf der Neuberechnung
und keinen Schreibzugriff auf Ziel oder Istwert. Für einen
Wechsel nach dem Zwischenaufruf müsste also auch der Regler
erst danach beginnen. Alle übrigen Vordergrundarbeiten,
die Publikation selbst und sämtliche weiteren Interrupts
dürfen für die Obergrenze null kosten.

| Gutschrift vor dem produktiven Aufruf | Danach bis −3.090 | Zusammen | Fehlen bis 5.051 |
|---:|---:|---:|---:|
| 1.037 | 2.942 | 3.979 | 1.072 |
| 463 | 2.942 | 3.405 | 1.646 |

Eine zweite Rechnung lässt den Zwischenstand bei −3.090 offen.
Sie verlangt zwei vollständige [Warteaufrufe](wait_pulse.md)
vor Heizbeginn mit jeweils mindestens 888 eigenen Takten.
Die isolierten Proben bei Ziel −322 kosten jeweils 1.040.
Bei diesem Rückstand erreicht der Aufruf auch mit
[leerer Queue](wait_vacant.md) den Warteweg vor der
Belegungsabfrage. Bis Heizbeginn bleiben höchstens
1.037 + 6.032 − 2 × 888 = **5.293 Takte**. Alle neun geprüften
[Reglerwege](wait_credit.md) benötigen mindestens 5.757 und
lassen keine Z-Veröffentlichung zu. Damit fehlen mindestens
464 Takte, bei 463 Takten Gutschrift sogar 1.038. Ein einzelner
Warteaufruf mit unveränderter Zeitgrenze genügt für den
gröberen Ausschluss nicht.

Beide Rechnungen setzen die genannten Zeitanker, reguläre
Rückkehr, ununterbrochenen Besitz des Vordergrunds durch
den jeweiligen Regler und genau den geprüften Reglerpfad
ab seinem Eintritt voraus. Die lokalen Ausführungen bereiten
Uhrphasen, Bewegungs- und Rechenzustände getrennt vor. Sie
prüfen keine vollständige Fahrt und keine reale Erzeugung
der Offsetänderungen.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions und den
[gebundenen Eingaben](../solo_auto.md#wiederholen) ausführen.

```sh
python3 -B -m unittest joint.wait_publish_test
python3 -B joint/wait_publish.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die [Tests](wait_publish_test.py) zählen die freien Takte auch
direkt und prüfen die Grenzen bei Gleichheit. Alle Programme
stimmen an 6.497 geprüften Befehlsadressen und in den Ergebnissen
überein. SHA-256 der sortierten JSON-Zeile mit LF ist
`71a5853de0799814cf800b0e16d28ae883fb7e7521feaf0dfbec82b312635652`.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
