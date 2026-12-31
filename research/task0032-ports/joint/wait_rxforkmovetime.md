# X44 · Timerabstände über die ersten Empfangsfolgen ab N238

**In den drei bewegten Eingängen überlappen die Freigabegruppen
von COMPA unter den unten genannten Voraussetzungen nicht.**
Der [Prüfer](wait_rxforkmovetime.py) verbindet die
[Timer1-Pfade](wait_rxforkmove.md) mit den [Eingängen](wait_rxforkcut.md)
von Arduino #2995. Alle Zeitpunkte zählen ab C = 120.474.342.

| Pause | Erster möglicher Timer1 | Erster ausgeschlossener Timer1 | Frühester Termin dieses Aufrufs | Abstand zum Nachlauf |
|---:|---|---|---:|---:|
| 0 ms | X6793 | X6798 | 23.164.778 | 1.782 |
| 200 ms | X7734 | X7761 | 26.433.789 | 393 |
| 275 ms | X8087 | X8112 | 27.634.406 | 1.010 |

## Voraussetzungen

Die erste Vordergrundöffnung darf höchstens 368 eigene Takte
benötigen, B höchstens 498 Takte und die Auswahl von A nach
wirksamem Flag höchstens 1.251 Takte. Für die Bedienung von
Timer1 gelten die bisherigen [Dienstkontingente](wait_rxsecondservice.py)
und der [Schreibschutz für TOP](wait_rxcruisetimer.py). Mit
höchstens 872 Takten Anlauf und maximal 163 weiteren bis
zum ersten geschützten TOP liegen alle drei Abläufe unter
1.600 Takten. Die Rechnung mit 14.700 Takten Horizont für
einen Aufruf ergibt höchstens 14.079 Takte bis zur Rückkehr.
Der Timer1-Anker plus Periode abzüglich vier Takten begrenzt
den jeweils folgenden Termin nach unten. Die einzelnen
Voraussetzungen für den Vordergrund und die A-Auswahl sind
mit der gemeinsamen RX-Rechnung zu prüfen.

## Dienste von COMPA

| Buchung | Früheste TCNT0-Probe | Frühestes weiteres A | Erste Bedienung |
|---|---:|---:|---|
| X7742 | 26.373.180 | 26.375.733 | Positiver Puls |
| X7749 | 26.395.692 | 26.398.245 | Positiver Puls |
| X7757 | 26.421.404 | 26.423.957 | Positiver Puls |
| X8093 | 27.568.146 | 27.570.699 | Positiver Puls |
| X8100 | 27.591.834 | 27.594.387 | Positiver Puls |
| X8107 | 27.617.718 | 27.620.479 | Richtungswechsel |

Für positive Pulse liegt die garantierte Öffnung vor der Rundung
mindestens 14 eigene Takte hinter der spätesten notwendigen
Bereitschaft. Nach einem Puls liegen mindestens 2.553 Takte bis
zum nächsten Flag. Die letzte Rückkehr nach einer Buchung erfolgt
ab TCNT0-Probe bei höchstens 5.428 Takten mit dem normalen
Abschalten oder 5.451 Takten mit dem zurückgehaltenen
Einzelschritt bei X8100. Schon die vollständigen Timer1-Intervalle
zwischen zwei Buchungen dauern mindestens 19.200 Takte.
Nach der spätesten früheren Rückkehr bleiben damit bei 200 ms
mindestens 13.772 und bei 275 ms mindestens 14.838 Takte.
Die geforderten 2.470 Takte gelten auch über den Neustart hinweg.

Der Richtungswechsel bei X8107 endet selbst bei später Auswahl
innerhalb von 192 + 1.251 + 183 = 1.626 Takten ab Probe.
Der kleinste Rest im Timer1 beträgt dort 1.880 eigene Takte.
Damit liegt die Rückkehr mindestens 254 Takte vor dem Ende
des Aufrufs. Die negative Richtung ist vor X8108 eingestellt.
Der folgende Puls kann ab Auswahl des Richtungsdienstes frühestens
nach 2.761 Takten beginnen. Für die Kette mit bis zu zwei
Rückschritten und abschließendem Abschalten gilt eine Obergrenze
von 13.323 Takten ab Probe bei fortbestehenden Dienstgrenzen
und ohne neue Befehle für den Extruder. Diese Kette kann über
das Ende der Empfangsfolge hinausreichen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkmovetime_test
python3 -B -m joint.wait_rxforkmovetime mot30-forkmove.out forkcut28.out
```

SHA-256 von `WAIT_RXFORKMOVETIME` samt LF
`fc3925066265a1eaa457a1ac7a79793590c92d9b5ab390e9a36833bf92d9deb1`.
