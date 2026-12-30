# X44 · Die 118 inneren Schritte von N17 bis N20

**Pro Timer1-Dienst genügen 2.125 eigene Takte.** Ab dem zweiten
Schritt jeder Linie sind es höchstens 1.987. Der
[Prüfer](wait_rxrasterx.py) behandelt die inneren Schritte auf
Arduino #2995 getrennt von den [vier Übergängen](wait_rxrasterjoin.md).
Die [Rastereinträge](wait_rxrasterz.md) und die Bedingungen der
[Vorgängerlinie](wait_rxn16.md) bleiben erhalten. X fährt positiv
bei freiem Endschalter, Z ist ausgeglichen und das Profil bleibt
unverändert. Kein Eingriff, Abbruch, Überfahrrest, Stopp, Drain,
Bremsbefehl oder Auftrag außerhalb der normalen G1-Folge.

| Linie | Innere Schritte | Eintrittsrate | Vorhalt | Grundschritte E | Intervall wiederverwendbar ab |
|---|---|---:|---:|---|---|
| N17 | X1434–1462 | 3.037 | 7 | 1434, 1441, 1449, 1456 | X1440 |
| N18 | X1464–1493 | 3.402 | 7 | 1464, 1474, 1484 | X1466 |
| N19 | X1495–1523 | 3.503 | 8 | 1495, 1505, 1515 | X1501 |
| N20 | X1525–1554 | 3.825 | 8 | 1525, 1532, 1540, 1548 | X1527 |

Die effektive Eintrittsrate entspricht der erreichten Rate des
Vorgängers. Jede Linie reserviert ihre eigene Höchstenergie.
Für den i-ten Schritt ab eins wächst die Eintrittsenergie aus
dem Quadrat der Eintrittsrate um i × 457.140 bis zur Sättigung.
Der Nenner der Intervallrechnung liegt zwischen 4.096 und 8.191,
die folgende Energie unter 2²⁴. Erst bei gleicher abgeschlossener
und voriger Rate greift die Wiederverwendung. Der Graph lässt
beide Längenvergleiche bei `0x2dd1e` zu. Auch bei kurzem Rest
gilt die Energiereservierung. Der Abstand sinkt bis auf 4.069,
alle Abschlüsse bleiben auf dem langen Timer1-Weg.

## E-Saldo und Kontrolle der Zeitpfade

Der ganzzahlige Vorhalt aus Rate mal Verstärkungsfaktor geteilt
durch 65.536 bleibt innerhalb jeder Linie konstant. Die E-Phase
startet bei null, verliert je Schritt den jeweiligen E-Weg und
erhält bei negativem Ergebnis die Linienlänge zurück. Bei jedem
Grundschritt kommt genau eins zum Saldo hinzu. Eine noch aktive
Freigabe kann bei X1434 und X1495 von der Erhöhung des Vorhalts
am Linienanfang stammen.

* `held` überspringt bei gesetztem OCIE0A den Aufruf bei
  `0x2d45a`. Die vorhandene Freigabe bleibt erhalten.
* Bei gelöschtem OCIE0A startet die Buchung neu. Die
  TCNT0-Lesung endet nach 527 bis 581 Takten ab Auswahl.
  Für Differenz null oder eins bleibt das alte Ziel bestehen,
  sonst wird der Abstand zwei programmiert. Nach der Freigabe
  vergehen 80 bis 88 eigene Takte bis zur ersten Öffnung.
* Das frühe COMPA-Fenster bei `0xe7ba` bleibt in allen Graphen
  für die Höchstzahl der Einschübe enthalten. Für die garantierte
  RX-Gelegenheit zählt es nie. Damit ist auch eine Abschaltung
  zwischen dem frühen Test und der Buchung abgedeckt.

| Pfad | Ankerbeginn | Höchstens ab Anker | Bis RETI ab Auswahl |
|---|---:|---:|---:|
| Berechnung ohne Buchung | 572–626 | 1.361 | 1.987 |
| Erstes E, Ziel erhalten | 684–746 | 1.361 | 2.107 |
| Erstes E, neues Ziel | 702–764 | 1.361 | 2.125 |
| Erstes E, noch aktiv | 625–687 | 1.361 | 2.048 |
| Wiederverwendung ohne Buchung | 572–626 | 756 | 1.382 |
| Wiederverwendung, Ziel erhalten | 684–746 | 756 | 1.502 |
| Wiederverwendung, neues Ziel | 702–764 | 756 | 1.520 |

## Wiederholung

1.416 verknüpfte Proben prüfen Zustände, Kanten und Zeitkosten.
Die künstlich eingeschobenen COMPA-Aufrufe prüfen auch die Fälle
mit zurückgehaltenem Puls oder Sperrdienst. Die Zeitlage wird
im Übergangsprüfer behandelt. Die [Tests](wait_rxrasterx_test.py)
vergleichen zusätzlich die Planung und alle Perioden.

```sh
python3 -B -m unittest joint.wait_rxrasterx_test
python3 -B joint/wait_rxrasterx.py "$W/source" "$W/2995.zip" "$W/Csrc" | sha256sum
```

Der optionale Abgleich mit Speicher und Registern am
[N16-Schnitt](wait_rxjoincut.md) als viertem und fünftem Argument
liefert dieselbe Zeile. SHA-256 samt LF
`88eef9099accacb48ed54b6a58a920af0d57a5ef6d3810e0d4b4c7185417250f`.
Keine Hardwarefreigabe.
