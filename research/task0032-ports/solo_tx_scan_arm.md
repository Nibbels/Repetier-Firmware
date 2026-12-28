# Solo X44 · Zulassung einer direkten Z-Fahrt

**Bei der Z-Kalibrierung sinkt die Zahl offener Paare von 19 auf drei.** Der [Prüfer](solo_tx_scan_arm.py) trennt im Build #2995 die abgewiesene Fahrt von der Übernahme durch eine Direktfahrt. Er übernimmt die Eingaben und Voraussetzungen der [Stoppprüfung](solo_tx_fg_stop.md).

## Die gesperrte Entscheidung

Die Rückkehr in den Vordergrund liegt bei 0x32622, 0x32624 oder direkt beim CLI bei 0x32626. In den drei Aufrufkontexten ab 0xd70e, 0x32250 und 0x32982 erreichen 480 Zustände des Vordergrundgraphen bis zur ersten garantierten Öffnung nur die beiden Ausgänge 0x3263c und 0x3296e. Ohne das Schreiben bei 0x32964 ergeben sich über die vollständigen Aufrufwege die folgenden oberen Grenzen in eigenen Takten.

| Rückkehr | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0x32622 | 2 | 3 | 161 | 163 | 164 | 174 | 176 |
| 0x32624 | 1 | 159 | 161 | 162 | 172 | 174 | 175 |
| 0x32626 | 158 | 160 | 161 | 171 | 173 | 174 | 176 |

## Die zugelassene Fahrt

Bei 0x32964 wird der Direktzustand an 0x0856 auf 4 gesetzt. Die übrigen sechs Interruptvektoren können ihn nur bei 0x2223a auf 10 setzen. Beide Werte sind ungleich null. Nach Wiederherstellung von SREG zählt die Rechnung das unmittelbar folgende LDS noch als gesperrt. Vor einer weiteren Änderung im Vordergrund folgen sieben offene Stellen bei 0x3296e, 0x32970, 0x32974, 0x32976, 0x32978, 0x9df2 und 0x9df4.

Für diesen Teil gilt die [Klasse regulärer Timer1-Aufrufe](solo_tx_spacing.md). Auch wenn die letzte untersuchte RX-Auswahl mitten in einem Aufruf liegt, muss dessen **vollständige Ausführung** die regulären Bedingungen erfüllen. Mit positiver Restzeit setzt das bei 0xe724 den Wert null voraus. Ohne Restzeit gilt dasselbe bei 0xe8b6 oder 0xe888. Der Prüfer verfolgt beide Zweige über 106 bzw. 141 Zustände bis zu diesen Entscheidungen. Vor dem Test kann der neue Timer1 den Wert nicht selbst zurücksetzen.

Somit kann nach der Freigabe innerhalb dieser Klasse kein neuer Timer1 hinzukommen. Für die bis zu zwei Öffnungen vor CLI behält die Rechnung die langen Vordergrundzeiten und alle dort zulässigen Eintritte. Der Zeitbedarf einer tatsächlich anlaufenden Direktfahrt bleibt gesondert offen.

## Ergebnis für sich allein

| Vordergrund | TX bis | Offene Paare | Kombinationen mit Phase |
|---|---:|---:|---:|
| Breit | 84 | 464 | 3.339.922 |
| Breit | 74 | 424 | 3.069.685 |
| Fortgesetzte Fahrt | 84 | 338 | 2.622.692 |
| Fortgesetzte Fahrt | 74 | 306 | 2.395.412 |

In allen vier Fällen verbleiben 0xec24 mit 0x32626 sowie 0xec26 mit 0x32624 und 0x32626. Die Rechnung setzt aktive Assertions voraus. `releaseProof=False`.
