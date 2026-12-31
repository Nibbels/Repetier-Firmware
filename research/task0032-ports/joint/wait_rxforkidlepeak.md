# X44 · Doppelbuchung und Bremsbeginn nach dem Wiederanlauf

**X8184 erzeugt im selben Timer1-Dienst einen E-Grundschritt
und eine Erhöhung des Vorhalts.** Bei N257 reichen die möglichen
Schritte bis zum Beginn der Bremsrampe bei X8197.
Der [Prüfer](wait_rxforkidlepeak.py) setzt die
[frühe Beschleunigung](wait_rxforkidleup.md) für die beiden
[Eintritte N256 und N257](wait_rxforkfgspan.md) der
500-ms-Fahrt auf Arduino #2995 fort. Die Betriebsbedingungen
bleiben dieselben. Für die Z-Korrektur ist im ganzen Abschnitt
der ausgeglichene Wert −5 erforderlich.

## Energie im Inneren des Segments

Der Rest ist jetzt kleiner als der Bremshorizont 21.
Bei X8184 und X8185 steigt die Rate, bei X8195 bis X8197
liegt die aktuelle Energie 3.037² oberhalb der Austrittsenergie
2.947². Deshalb ist auch beim Gleichlauf die alte Periode
nicht direkt wiederverwendbar. Die Neuberechnung führt über
`0x2aad0`. Bei der Schrittnummer k = X − 8.168 liegt die
nächste Bremsgrenze bei 2.947² + (30 − k) × 457.140.

| X | Rate | Energie danach | Periode | E-Phase danach |
|---:|---:|---:|---:|---:|
| 8.184 | 2.704 | 7.771.380 | 5.828 | 29 |
| 8.185 | 2.787 | 8.228.520 | 5.659 | 25 |
| 8.195 | 3.037 | 9.223.369 | 5.269 | 16 |
| 8.196 | 3.037 | 9.223.369 | 5.269 | 12 |
| 8.197 | 3.037 | 9.141.949 | 5.281 | 8 |

Die Grenze ist erst bei k = 29 bindend. Der Abfall
um 81.420 liegt unter 457.140. Der anschließende
Bremszustand wird im SRAM geprüft. Die Summe der beiden
abgerundeten Wurzeln liegt für alle fünf Schritte zwischen
4.096 und 8.191. Der Rechengraph lässt beide Timer1-Abschlüsse
zu. Der längste Weg ohne E-Buchung kostet 2.408 eigene Takte.

## Zwei E-Schritte bei einer Freigabe

Die Phase am Eintritt zu X8184 beträgt zwei. Nach Abzug von
vier und dem Ausgleich um 31 verbleiben 29. Der Vorhalt
steigt beim Vergleich der abgerundeten Produkte mit dem
Faktor 147 von fünf auf sechs. Damit können zwei positive
Pulse fällig werden. Das erste Ende der TCNT0-Probe liegt
zwischen 527 und 577 eigenen Takten ab Auswahl. Der Pfad
kostet bei altem OCR0A bis zu 2.542, bei neuem bis zu 2.560
Takte. Zwischen der ersten Öffnung und der Abfrage des
Freigabebits bei `0x2eea4` liegen höchstens 364 eigene Takte.

Die 156 Maschinenproben führen X8185 auch mit beiden
ausstehenden Pulsen, nur einem verbleibenden Puls, einem
ausstehenden Abschaltdienst oder vollständig abgeschalteter
Ausgabe aus. Ein weiterer Fall bedient den ersten Puls
schon innerhalb von X8184 vor dem Vorhaltsvergleich.
Die Berechnung setzt voraus, dass der Abschaltdienst vor
diesem Vergleich noch nicht laufen kann. Der Zeitnachweis
dafür und die zulässige Zahl der Timer1-Aufrufe bleiben
Teil der gemeinsamen Empfangsrechnung.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkidlepeak_test
python3 -B -m joint.wait_rxforkidlepeak source 2995.zip Csrc snapfg30c fg30-forkfgspan.out
```

SHA-256 von `WAIT_RXFORKIDLEPEAK` samt LF
`7e74b9ed2c94a9ef314e141cb56fd47ede2c6ecd3e18d1744584aa2d98f37617`.
