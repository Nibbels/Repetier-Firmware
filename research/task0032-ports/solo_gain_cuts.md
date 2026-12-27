# RF2000 Solo · Rückpulse bei gefüllter Warteschlange

Der [Vergleich](solo_gain_cuts.py) zählt in 26 Druckfolgen mit je 256 G1 insgesamt **6.630 Übergänge**. An 21 davon fällt der positive Vorhalt zwischen zwei X-Flanken auf null. Bei 20 dieser Übergänge ist die Warteschlange nach Freigabe des alten Eintrags noch gefüllt. Ein einziger Fall hat einen wirklichen Leerlauf. Das ist die Referenz mit 500 ms Pause.

Die Erkennung verwendet die gepaarten Schreibzugriffe auf den Vorhalt, die offene E-Forderung und die Zuordnung der X-Flanken zu den G1. Der zeitliche Abstand ist ein Ergebnis. Der kürzeste der 21 erkannten Übergänge dauert 48.887 Takte. Der längste der übrigen 6.609 dauert 16.184 Takte. Die Trennung gilt nur für diese Eingaben. In der Referenz sind auch die [tatsächlichen Raten an beiden Übergängen](solo_gain.md) geprüft.

## Sendepause von 275 ms vor N238

Jede Zelle nennt den Abstand der X-Flanken in Takten, die Zahl der E-Rückpulse dazwischen und die Belegung nach Freigabe der alten Bewegung. Ein Strich bedeutet, dass es an dieser Stelle keinen Wechsel von positivem Vorhalt auf null gab. Die letzte Bewegung des Auftrags zählt nicht als innerer Übergang.

| Bild | Vor N238 | Vor N239 |
|---|---:|---:|
| #2995 | 49.214 / 2 / 6 | 49.214 / 2 / 12 |
| cruise | 49.048 / 2 / 6 | – |
| triple | 48.929 / 2 / 5 | 49.719 / 3 / 13 |
| early | 49.102 / 2 / 6 | 49.116 / 2 / 13 |
| pair | 49.290 / 2 / 7 | – |
| pairlead | – | – |
| due | 48.887 / 2 / 5 | 49.796 / 2 / 12 |
| stack | 49.421 / 2 / 3 | 49.196 / 3 / 12 |
| steady | 49.155 / 2 / 4 | 49.148 / 3 / 12 |
| sooner | 49.486 / 2 / 4 | 49.162 / 3 / 12 |
| level | 49.488 / 2 / 4 | 49.192 / 3 / 13 |
| ahead | 49.409 / 2 / 3 | 49.188 / 3 / 12 |

Alle 21 Wechsel bauen genau zwei Schritte Vorhalt ab. In sechs Fällen liegt bereits ein einzelner offener Gegenschritt vor. Der neue Saldo ist dann −3. Nach dem letzten der drei Rückpulse beträgt er wieder null. Sämtliche Fälle mit drei Rückpulsen liegen vor N239. Ohne Sendepause tritt bei keinem Bild ein innerer Abbau des Vorhalts auf null auf.

Bei `pairlead` gibt es hier keinen solchen Abbau, dafür eine [spätere Wartezeit von 59.988 Takten](solo_rate_debt.md) bei der Extrusion. Auch der neue Befund allein wäre daher kein ausreichendes Auswahlkriterium. Geringe Belegung während der Planung, ein späterer Leerlauf, eine stationäre Übergangsrate und E-Rückpulse sollten getrennt erfasst werden.

## Wiederholung

Die vier [Referenzfahrten](solo_gain.md#wiederholung), die zehn [separaten E-Aufzeichnungen](solo_rate_debt.md#wiederholung) und die sechs [Kombinationen](solo_due.md#reproduktion) im selben Arbeitsverzeichnis `g` vorbereiten. Der Vergleich prüft die Hashwerte der Eingangsdaten erneut. Alle Auswertungen sind Modellversuche ohne Hardwarefreigabe.

```sh
python3 -B "$R/solo_gain_cuts.py" "$g"
```
