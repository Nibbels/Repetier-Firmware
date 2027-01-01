# Richtungen, Fluss und lokale Bilanz an 32 Ecken

Zwei Läufe auf der X44 prüfen dieselben acht kleinen geschlossenen
Drucklagen. Zu jeder Ecke werden die vorzeichenrichtigen X-, Y- und
Z-Flanken, Motor- und Nennposition sowie E-Auftrag, Vorhalt und
ausgegebene E-Flanken verglichen.

## Prüffolge

Zeitnull vor der ersten Höhenänderung, X72 Y48 Z3 in mm, E0,
Schrittrest null, DIR E vorwärts, Advance 20 ms, Fluss vorgegeben
durch M221. Dieselbe [Mesh-Geometrie](contour.md) bei bereits
abgeschlossener Ausblendung, ECMP und Z-Korrektur durchgehend null.
Jede Lage beginnt mit einem G1 um 1/128 mm nach oben bei F300.
Die Seiten verlaufen bei F1200 in der Reihenfolge +X, +Y, −X, −Y.
Die vier Kombinationen aus 8 bzw. 12 und 4 bzw. 8 Einheiten zu
1/128 mm wiederholen sich einmal. Pro Seite steigt das absolute E um
1/128 mm. Vor jeder Seite steht M221 mit 75, 125, 50 oder 100 %,
in dieser Reihenfolge.

* **Durchgehend** sind anfangs zwei Lagen geplant. Nach einer Lage
  folgt, solange vorhanden, die übernächste. Erst nach der achten
  Lage läuft die Queue leer.
* **Unterbrochen** endet der Nachschub an der zweiten Ecke jeder
  Lage. Nach dem Leerfahren folgen der M400-Zweig und 70
  Timer1-Leerlaufaufrufe vor der nächsten Veröffentlichung. Beide
  Varianten enthalten denselben Abschluss nach der letzten Ecke.
  Beide durchlaufen einen Umbruch des Queue-Index.

## Soll und Messung

Die Tabelle zeigt die zweite Ecke in Schritten und die kumulierte
E-Grundmenge an allen vier Ecken. Ausgangspunkt jeder Lage ist
X10.971 Y7.314. Ecke eins ändert nur X, Ecke drei kehrt auf den
Ausgangswert in X zurück. Ecke vier schließt auch in Y.

| Lage | X2 | Y2 | Z | E1 | E2 | E3 | E4 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 10.981 | 7.319 | 3.850 | 2 | 4 | 5 | 8 |
| 2 | 10.986 | 7.319 | 3.860 | 9 | 12 | 13 | 15 |
| 3 | 10.981 | 7.324 | 3.870 | 17 | 20 | 21 | 23 |
| 4 | 10.986 | 7.324 | 3.880 | 25 | 27 | 28 | 31 |
| 5 | 10.981 | 7.319 | 3.890 | 32 | 35 | 36 | 38 |
| 6 | 10.986 | 7.319 | 3.900 | 40 | 43 | 44 | 46 |
| 7 | 10.981 | 7.324 | 3.910 | 48 | 50 | 51 | 54 |
| 8 | 10.986 | 7.324 | 3.920 | 55 | 58 | 59 | 61 |

XY wird mit 7.619/50 Schritten/mm aus den absoluten Koordinaten
gerundet, Z mit 1.280 Schritten/mm. Eine Einheit zu 25 % des
E-Zuwachses entspricht genau 35/64 Schritten. Der Vergleich
rundet die kumulierte gewichtete Menge an jeder Ecke.
61,25 Schritte ergeben am Ende 61 Buchungen und +0,25 Rest.

## Unterschiede an den Ecken

Auf Arduino #3000 und Native #1436 treffen beide Varianten alle
40 XYZ-Ziele und sämtliche E-Grundmengen. Der E-Motorstand weicht
an **15 von 32 Ecken** zwischen den Varianten um bis zu drei
Schritte ab. Der unterschiedliche Vorhalt erklärt jede Abweichung
vollständig. Der offene E-Auftrag nach dem COMPA-Dienst ist an
jeder Ecke null.

| Kumulierte Flanken | Durchgehend | Unterbrochen |
|---|---:|---:|
| X vor / zurück | 100 / 100 | 100 / 100 |
| Y vor / zurück | 60 / 60 | 60 / 60 |
| Z vor / zurück | 80 / 0 | 80 / 0 |
| E vor / zurück | 150 / 89 | 151 / 90 |
| Maximaler Vorhalt an einer Ecke | 10 | 8 |
| E netto am Ende, Vorhalt null | 61 | 61 |

An Ecke zwei der ersten Lage stehen jeweils vier Grundschritte.
Durchgehend sind es sechs Nettoflanken mit zwei Schritten Vorhalt,
unterbrochen vier ohne Vorhalt. An Ecke drei liegt der Vorhalt
bei sechs bzw. fünf, an Ecke vier jeweils bei null. Diese Trennung
ist für D wichtig, wenn die lokale E-Ausgabe auf einen Zwischenhalt
bezogen wird. Die beiden Abläufe unterscheiden sich in der
Gesamtzahl der E-Pulse. Im Test bleibt die
kumulierte Grundmenge erhalten.

## Nachprüfung und Grenzen

[contour_edges.py](contour_edges.py) als Python-Modul
`parallel.b.contour_edges` mit denselben drei Eingaben wie die
[Konturprobe](contour.md). Die vier
[DIR-Pins](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/Pins.h#L237-L275)
werden beim steigenden STEP-Übergang gelesen, da sich DIR noch
im gleichen Timer1-Aufruf ändern kann. X über PF1 ist
[invertiert](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/RFx000Defaults.h#L87-L90),
Y über PF7, Z über PL1 und E0 über PA6 sind positiv bei High.
Für jede Seite werden die Summen beider Richtungen getrennt geprüft.
Die Gegenrechnung für E addiert zum vorzeichenbehafteten Motorstand
den offenen Auftrag p und zieht den Vorhalt h ab.

Die vorbereitete Ausgangslage setzt Referenzierung und aktive
Treiber voraus. Die G1- und M221-Dispatcher erhalten dekodierte
Felder. Die M221-Meldungen werden mit USART0 UDRE geleert.
Timer1 und Timer0 COMPA laufen nacheinander. Nach jeder
Timer1-Bedienung wird E bis zur Abschaltung bedient. Nach jedem
Segment wird die Z-Kompensation neu berechnet. Die Messung gilt
für die Registerflanken in dieser Reihenfolge. Ob die gesamte
Bedienung vor dem nächsten realen Vergleich möglich ist, ob der
Host dieses Muster liefert und wie der Antrieb mechanisch folgt,
bleibt offen.
