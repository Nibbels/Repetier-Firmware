# RF2000-X44 · E-Bilanz über 16 Schichten

**An allen 256 geprüften Ecken der vier Fahrten stimmt die gebuchte
Grundmenge.** Die [Kontur](solo_contour_job.md) fordert 3 mm Filament
mit 280 Schritten/mm. Auf der geneigten Stelle kommen zwei Schritte
durch die geometrische Extrusionskorrektur ECMP hinzu. Die Pause vor
N119 ändert die Endbilanz in beiden Paaren nicht.

| AVR-Lauf auf #2995 | Grundschritte | ECMP | Netto an Ecke 64 | Netto nach M400 | Unerklärter Rest |
|---|---:|---:|---:|---:|---:|
| steady | 840 | 0 | 841 | 840 | 0 |
| pause | 840 | 0 | 841 | 840 | 0 |
| mesh | 840 | 2 | 843 | 842 | 0 |
| mesh-pause | 840 | 2 | 843 | 842 | 0 |

## Drei getrennte Vergleiche

1. **Grundmenge.** Jede Seite enthält drei Teilstücke mit je 1/64 mm
   Extrusion. Bis zur Ecke j sind das 105 j / 8 Schritte. Die
   [Auswertung](solo_contour_e.py) rundet die Gesamtsumme am jeweiligen
   Ort. So kommen abwechselnd 53 und 52 Schritte pro Schicht hinzu.
   Wer je Schicht pauschal 53 rechnet, erhält 848 und damit bereits
   acht Schritte zu viel.
2. **Zusatzmenge.** An jeder positiven Grundbuchung bei `0x2d454`
   addiert der Prüfer das in der [Aufzeichnung](solo_contour.md)
   gelesene ECMP-Verhältnis zum bisherigen Rest. Er gleicht den Rest
   mit dem Speicherwert ab. Bei 8.388.608 Einheiten wird genau eine
   Zusatzbuchung bei `0x2d4f4` fällig. In beiden Mesh-Fahrten ergeben
   die beobachteten Verhältnisse insgesamt 19.206.438 Einheiten. Die
   beiden Überträge liegen auf den Seiten zu Ecke 10 und 15. Es bleiben
   2.429.222 Einheiten. Der Test prüft hier die Anwendung des
   veröffentlichten Verhältnisses. Seine geometrische Herleitung ist
   eine eigene Frage.
3. **Ausgabe.** Die steigenden E-Flanken werden mit ihrem jeweiligen
   Richtungsvorzeichen bis zur Entnahme des Ecksegments aufsummiert.
   An jeder Ecke muss die Summe der Grund- und Zusatzbuchungen mit
   Netto-E plus offenem Saldo minus Advance-Vorhalt übereinstimmen.
   Die ausgegebenen Nettoschritte liegen an den geprüften Ecken um
   einen oder zwei Schritte vor den Buchungen. An der letzten Ecke
   beträgt der Vorhalt null, der offene Saldo −1. Vor dem Aufruf
   von M114 nach M400 ist auch dieser Rückschritt ausgeführt.

Die Bilanz und die Spanne `local` beziehen
sich auf die simulierten elektrischen Ausgänge und die gelesenen
Buchungen. Ein nicht erklärbarer Versatz an einer Ecke bricht die
Prüfung ab, auch wenn am Ende die richtige Summe erreicht wird.
Eine Abweichung, die sich bereits vor der nächsten Ecke wieder
ausgleicht, kann diesem Vergleich entgehen. Über realen Materialfluss,
Motorschlupf oder Druckqualität trifft er keine Aussage.

Die [sechs Tests](solo_contour_e_test.py) prüfen unter anderem eine
verspätete Buchung, eine verspätete Flanke bei gleichem Endwert, einen
falschen Saldo oder Vorhalt, einen fehlerhaften ECMP-Übertrag und eine
zu späte Rücknahme. Ausführung ab research/task0032-ports.

```sh
python3 -B -m unittest joint.solo_contour_e_test
```
