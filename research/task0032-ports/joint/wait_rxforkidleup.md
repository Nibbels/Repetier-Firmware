# X44 · Beschleunigung bei N254 und N255 nach 500 ms Pause

**Auf drei X-Schritten sind fünf Timer1-Wege zu berücksichtigen.**
Die Grenze für die längste Variante beträgt 2.147 eigene Takte.
Der [Prüfer](wait_rxforkidleup.py) verwendet zwei getrennte
[Eintrittszustände](wait_rxforkfgspan.md) auf Arduino #2995.
Beide gehören zum ersten regulären Eintrag nach den vier
Warteschritten. Die globale Schrittzahl X und die nominale
Position unterscheiden sich um 1.372.

| Empfang | Eintritt | Nächster Schritt | E-Phase danach | Vorhalt danach | Abstand ab TCNT1 |
|---|---:|---|---:|---:|---:|
| N254 | +31.675.790 | X8171 | 19 | 2 | 12.684 |
| N255 | +31.726.727 | X8175 | 3 | 4 | 8.649 |
| N255 | wie zuvor | X8176 | 30 | 4 | 8.122 |

Im Ringplatz 5 steht ein Segment mit 31 X-Schritten, vier
E-Grundschritten und Faktor 147. Die Nummer k innerhalb des
Segments ist X − 8.168. Für k = 3, 7 und 8 beträgt die Energie
k × 457.140. Selbst mit einer weiteren Addition bleibt sie unter
der Austrittsenergie 2.947². Diese liegt unter der Höchstenergie
3.037². Daher führt der Pfad bei `0x2cdb2` über den Vergleich
des Bremshorizonts mit dem Rest. Anders als bei
[N16](wait_rxn16.md) fallen dafür bis zu 27 weitere Takte an.
Es verbleiben 28, 24 oder 23 Schritte, jeweils strikt mehr
als der Horizont 21. Die Energie steigt und die alte Periode
ist nicht wiederverwendbar. Die Summe der beiden abgerundeten
Wurzeln liegt zwischen 2.048 und 4.095. Das erlaubt dieselbe
Division wie im unteren Geschwindigkeitsbereich von N16.

| Schrittart | Beginn TCNT1-Lesung | Ende TCNT0-Lesung | RETI spätestens |
|---|---:|---:|---:|
| X8171 ohne E | 572–626 | entfällt | 2.013 |
| X8175 mit höherem Vorhalt | 572–622 | 916–966 | 2.079 / 2.097 |
| X8176 mit Grundschritt | 684–742 / 702–760 | 527–577 | 2.129 / 2.147 |

Die zweite Zahl je Paar gilt für neu geschriebenes OCR0A.
Auf X8175 steigt der ganzzahlige Vorhalt von drei auf vier.
Auf X8176 sinkt die Phase von drei um vier und erhält zum
Ausgleich 31 zurück. Beide Dienste buchen je einen Puls in der
bereits positiven E-Richtung. Es gelten weiterhin freie X-Fahrt,
neutrale Intervallskala, konstanter Z-Ausgleich −5, keine
zusätzlichen E-Schreiber, keine Störung oder Verwerfung und
kein Wechsel des aktiven Eintrags durch den Planer.

Die 72 Ausführungen im verknüpften Maschinenprogramm prüfen
an drei Eintrittsvarianten, vier OCR0A-Abständen und zwei
Zählerständen alle Schritte, Kantenkosten und Folgezustände.
Sie setzen die Abschaltung des früheren A-Dienstes jeweils
vor der nächsten Buchung voraus. Für N254 ist ein solcher
Dienst bereits beim Eintritt vorgemerkt. Seine tatsächliche
Frist, die Trennung der beiden neuen A-Folgen, die zulässige
Zahl der Timer1-Aufrufe und der Empfang sind separat zu prüfen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkidleup_test
python3 -B -m joint.wait_rxforkidleup source 2995.zip Csrc snapfg30c fg30-forkfgspan.out
```

SHA-256 von `WAIT_RXFORKIDLEUP` samt LF
`e87d1d2a6c1ea7df0dd5553e904de783c6af75314f0a5b3df397112b2ae9e70c`.
