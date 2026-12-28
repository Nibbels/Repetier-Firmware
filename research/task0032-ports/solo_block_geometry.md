# RF2000 Solo · Geometrie der 256 gemischten Bewegungen

Der [Prüfer](solo_block_geometry.py) rekonstruiert die Geometrie aus ganzzahligen Wegstücken. Er vergleicht sie mit den [V2-Eingaben](solo_block_serial.py) und mit den tatsächlich im [Hostmodell](solo_block_edges.py) veröffentlichten Profilen. Alle 256 Zielpunkte, alle ganzzahligen Vorhaltfaktoren und alle 734 E-Grundbuchungen stimmen für die geprüften Vorschübe überein.

## Einheiten und Rundung

Der Zähler `d` misst den zurückgelegten X-Weg in Schritten zu 0,05 mm. Der Vorlauf setzt ihn auf 200. Danach kommen abwechselnd 32-mal vier und 32-mal eine Einheit hinzu, im letzten Block noch 31-mal eine. Von X10 Y10 E0 aus ergeben sich die absoluten Ziele X = (200 + d) / 20 und E = d / 320. Y bleibt auf 10. Das entspricht 17,5 E-Schritten je Millimeter X bei 280 E-Schritten/mm. Alle Zielwerte werden einzeln auf binary32 gerundet.

Der X-Zähler beginnt bei 1.524 und endet bei 7.916 Schritten. An allen 256 Punkten liefert die Rechnung mit 152,38 Schritten/mm als binary32 dasselbe ganzzahlige X-Ziel wie die exakte Dezimalrechnung. Die V2-Pakete enthalten X, E und F. Der getrennte Anfahrbefehl setzt Y. Der Prüfer kontrolliert die Feldbelegung und die Prüfbytes sowie die vorgesehenen Zeitabstände. Das Hostmodell misst Abstände ab Aufnahme, die serielle Simulation zwischen Sendestarts. Daraus folgt keine Gleichheit der Zeitverläufe.

Für E zählt die Differenz der absoluten binary32-Werte. Die Firmware behält den Bruchteil in Motorschritten über jede Zeile. An allen Punkten entspricht die Summe aus Nettoschritten und Rest exakt dem binary32-Ziel mal 280 ohne weitere Rundung. Gegenüber dem rationalen Soll von 7d/8 beträgt die größte Abweichung 0,000026703 Schritte. Von 80 exakten Halbwerten runden 48 wie die ideale Rechnung nach oben. Bei 32 fällt der Nettostand um eins kleiner aus. Der Endstand beträgt 734 Schritte mit einem Rest von 0,12501335. Es gibt keine fortschreitende Abweichung.

## Die Buchung vor X 4899

| G1 | Zeilennummer V2 | Relative X-Endlage | X-Schritte | E-Schritte | Netto-E | Faktor |
|---:|---:|---:|---:|---:|---:|---:|
| 159 | 173 | 4.876 | 31 | 4 | 560 | 147 |
| 160 | 174 | 4.906 | 30 | 4 | 564 | 152 |
| 161 | 175 | 4.937 | 31 | 3 | 567 | 147 |

E startet je Bewegung bei Phase null. Für die E-Buchung mit Index k ab null sind vor der betreffenden X-Flanke bereits `floor(k × ΔX / ΔE)` Schritte dieser Zeile ausgeführt. Die Grundbuchungen 561 bis 564 liegen damit bei X-Zähler 4.876, 4.883, 4.891 und 4.898. Auf die letzte folgt die [X-Flanke 4.899](solo_block_lead.md). Bei G1 160 kommt der Faktor 152 aus dem ungerundeten E-Wunsch von rund 3,5000134 Schritten, 30 X-Schritten und Advance 20. Insgesamt treten die Faktoren 147, 150 und 152 bei 60, 128 und 68 Bewegungen auf.

## Wiederholung

Mit den [Quelldaten des Hosttests](solo_block_lead.md) und aktiven Assertions ausführen.

```sh
python3 -B "$R/solo_block_geometry.py" "$CURRENT" "$ARDUINO"
```

Je Vorschub müssen zehn Eingabefehler auffallen. Sie betreffen die Felder und die beiden Prüfbytes von G1 160 sowie den zeitlichen Abstand vor G1 162. Die Ergebnisse prüfen Eingaben und ideale Bewegungsplanung. Die Ausführung der übertragenen Daten auf dem AVR und die Reihenfolge der Timerdienste bedürfen eines getrennten Abgleichs.
