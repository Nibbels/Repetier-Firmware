# X44 · Gemeinsame Lesefristen für N77 bis N80

**Die geringste Reserve beim ersten Lesen beträgt 41 Takte.**
Der [Prüfer](wait_rxnextjoint.py) deckt auf Arduino #2995 die
88 Byteenden der vier Pakete in ihren jeweiligen Fenstern ab.
Die Spalten für die erste bis dritte Lesung zählen ab dem
ersten Byteende einer durchgehend wartenden Folge. Die letzte
Spalte zeigt die größte beobachtete Einzelwartezeit der vier
Referenzfahrten. Alle Angaben sind CPU-Takte.

| Paket | Erster Abschluss ab C | Erste Lesung | Zweite Lesung | Dritte Lesung | Beobachtet |
|---|---:|---:|---:|---:|---:|
| N77 | +6.879.041 | 1.238 | 1.485 | 1.569 | 507 |
| N78 | +6.988.163 | 1.025 | 1.283 | 1.422 | 417 |
| N79 | +7.096.346 | 1.159 | 1.417 | 1.556 | 449 |
| N80 | +7.204.107 | 1.025 | 1.283 | 1.422 | 162 |
| Grenzwert | | 1.279 | 1.919 | 1.919 | |

Für C = 120.474.342 gelten die [beobachteten Ausgangszustände](wait_rxnextcut.md)
mit leerem FIFO und ruhender E-Ausgabe. Alle Fenster liegen im
ersten [engen Vordergrundintervall](wait_rxlatefg.md) vor dem
Timer3-Überlauf. Die [Timer1-Rechnung](wait_rxnextx.md) umfasst
bis zu sieben X-Schritte je Paket und genau einen möglichen
positiven E-Puls mit anschließendem Sperrdienst. Die Aussagen
gelten unter den dortigen Voraussetzungen, jeweils bis zur ersten
möglichen Fristverletzung.

## Antwortgrenzen und Warteklassen

Die [Timer0-Termine](wait_rxlategrid.md) erlauben ab dem jeweiligen
Schnitt höchstens 339 Takte für COMPB und 85 für den Überlauf.
Ein zurückkehrender und ein neu ausgewählter Timer1 sind gemeinsam
zugelassen. Die Kosten der ersten drei Öffnungen betragen 555,
557 und 558 Takte. Damit ergeben sich 894 bis zur Auswahl von COMPA,
1.212 bis zur Rückkehr von COMPB und 1.297 bis zur Rückkehr vom
Überlauf. Der Abstand von mindestens 2.470 zwischen Puls und
Sperrdienst schließt zwei A-Dienste in einer Wartefolge aus.
Auch einschließlich 1.886 Takten bis zur letzten RX-Auswahl
liegen die betrachteten Flagtermine weniger als 4.032 Takte
auseinander. Die Auswahl von Timer1 benötigt höchstens 515 Takte.
Ab Auswahl reichen im Fenster mit dem Linienwechsel X2134
höchstens 13.582 Takte und in den übrigen Fenstern 11.037.

Je Byteende prüft der Rechner alle noch möglichen Folgelesungen.
Er berücksichtigt den Anschnitt eines TX-Dienstes, bis zu zwei
frühere RX-Dienste, die möglichen B- und Überlaufdienste, die
eigenen Takte bis zur Auswahl und die 33 Takte bis UDR0. Bei
Überlappung mit einem Puls gilt die [Lage innerhalb der Buchung](wait_rxpostpulse.md).
In N78 liegt die Untergrenze für den Sperrdienst hinter der letzten
betrachteten Lesung. In N80 gilt das bereits für den Puls.

## Die vier engeren Fälle in N77

Bei den Byteenden vier bis sieben kann die erste Lesung mit
dem Sperrdienst, B28568 und O7771 zusammentreffen. Für die
[drei verdrängten Öffnungen](wait_rxleveltail.md) sind die
Voraussetzungen des Rückkehrnachweises mit B28567 zu 339 Takten
und dem Paarpreis 270 + 80 erfüllt. Der kürzeste Abstand vom
Puls zur neuen Timer1-Auswahl beträgt in dieser Kombination 2.031,
der längste 3.510 Takte. Die Prüfung aller 1.480 ganzzahligen
Abstände lässt mindestens 72 Takte Abstand zum Rückkehrfall des
buchenden Dienstes. Ein dazwischenliegender langer Timer1 würde
mindestens 3.581 Takte benötigen.

Damit genügen 107 + 170 + 349 = 626 Takte. Zusammen mit 84 für TX,
145 für den Sperrdienst, 350 für das Paar und 33 bis UDR0 ergibt
das 1.238 Takte. Die [Gegenprobe](wait_rxnextjoint_test.py) mit
734 anstelle von 626 scheitert an der Frist.

Die letzte geprüfte Frist endet bei C + 7.219.466. N81 beginnt
bei +7.387.396 und bleibt eine eigene Prüfung. Keine Hardwarefreigabe.

## Wiederholung

Mit aktiven Assertions, dem Verzeichnis der vier Referenzspuren
und den angegebenen Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxnextjoint_test
python3 -B joint/wait_rxnextjoint.py "$W/traces" "$NEXTCUT" "$NEXTX" \
  "$LATEFG" "$LATEGRID" "$BRAKETX" | sha256sum
```

SHA-256 von `WAIT_RXNEXTJOINT` mit LF
`22562330bf95415c842334b2a0374714650a3b0cc9ef8c9a8b7368df5690f139`.
