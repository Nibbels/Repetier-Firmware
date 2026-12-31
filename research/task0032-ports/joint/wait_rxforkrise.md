# X44 · Zwei Beschleunigungen nach 275 ms Pause

**Für N251, N252, N258 und N259 genügen sieben mögliche
Timer1-Schritte in zwei Einträgen.** Der [Maschinenprüfer](wait_rxforkrise.py)
bindet die [Eingänge](wait_rxforkfgspan.md) und die
[Einteilung der Bewegungen](wait_rxforkmodes.md) auf Arduino #2995.
Er wertet beide OCR0A-Wege für jede Buchung aus. C ist 120.474.342.

| Paket | Schritt | Position im Segment | Vorhalt danach | E-Phase danach | Periode ab TCNT1 | Buchung |
|---|---:|---:|---:|---:|---:|---|
| N251 | X8172 | 4 | 3 | 15 | 11.178 | Advance |
| N252 | X8177 | 9 | 4 | 26 | 7.682 | – |
| N252 | X8178 | 10 | 4 | 22 | 7.306 | – |
| N258 | X8202 | 3 | 2 | 18 | 12.684 | – |
| N258 | X8203 | 4 | 3 | 14 | 11.178 | Advance |
| N259 | X8207 | 8 | 4 | 28 | 8.122 | Basis |
| N259 | X8208 | 9 | 4 | 24 | 7.682 | – |

## Verzweigung vor dem Bremshorizont

Die beiden aktiven Einträge haben 31 und 30 X-Schritte sowie je
vier E-Grundschritte. Für Position k beträgt die Energie
k × 457.140. Selbst mit einem weiteren Schritt bleibt sie unter
dem Quadrat der Höchstrate. Die Wurzelsummen für die Taktberechnung
liegen zwischen 2.048 und 8.191. Der Prüfer behält beide Wege
am Vergleich bei `0x2cb4c`.

- In Eintrag 236 stehen eine Höchstrate von 2.533 und ein
  stationäres Ende. Der Wert an Offset 40 ist hier keine
  freigegebene Austrittsenergie. Wie bei der [ersten Beschleunigung
  nach 500 ms](wait_rxforkidleup.md) führt der Weg bei `0x2cdb2`
  zum Restvergleich. Es verbleiben mindestens 21 Schritte bei
  einem Horizont von 15. Der maximal berechnete Eigenaufwand
  beträgt 2.097 Takte bei X8172 und 2.013 ohne Buchung.
- In Eintrag 237 entspricht die Austrittsenergie 2.455² der
  Höchstenergie. Der [Pfad von N16](wait_rxn16.md) springt
  unmittelbar nach `0x2cde2`. Der Eigenaufwand beträgt bis zu
  2.070 Takte für den höheren Vorhalt, 2.120 für die Basisbuchung
  und 1.987 ohne Buchung.

Bei einem höheren Vorhalt liegt die TCNT0-Probe nach dem
TCNT1-Anker, spätestens bei 966 eigenen Takten. Bei der
Basisbuchung liegt die Probe schon bei 527 bis 577 und damit
vor dem frühesten Anker bei 684. Alle drei E-Buchungen kosten
einen positiven Puls mit 231 Takten und anschließend eine
Abschaltung mit 145 Takten.

Die 168 Ausführungen prüfen drei Eingangsvarianten, vier
OCR0A-Abstände und zwei Timerstände je Schritt. Die
Kantenkosten, das Ergebnis des TOP-Schreibens, die Queue,
der Bewegungszustand und das Ende des E-Dienstes werden
abgeglichen. Vorausgesetzt bleiben die freie X-Fahrt, ein
unveränderter aktiver Eintrag, neutrale Intervallskala,
Z-Korrektur −5 und das reguläre E-Profil ohne weitere
Schreiber. Die [gemeinsame Rechnung](wait_rxforkriserx.md)
prüft die zeitlichen Voraussetzungen und die Empfangsfristen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkrise_test
python3 -B -m joint.wait_rxforkrise source 2995.zip Csrc "$NEW" "$FORKFGSPAN" "$FORKMODES"
```

SHA-256 von `WAIT_RXFORKRISE` einschließlich LF
`397b98b3385623de5b94747950dc1f30227af28fb7d1690005e38a0641690515`.
