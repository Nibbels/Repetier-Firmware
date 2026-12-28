# Solo · Der E-Vergleich vor und nach der Vorhaltberechnung

Bei [G1 160, X-Schritt 4.899](solo_block_lead.md) entscheidet bei 4.311 Schritten/s die Reihenfolge darüber, ob der Motor einen Schritt erhält. Bei 4.312 Schritten/s entsteht in beiden Reihenfolgen genau ein Puls.

Der [Prüfer](solo_block_linked.py) führt `updateAdvanceSteps` ab Byteadresse `0x312a8` und einmal Timer0 COMPA über Vektor 21 des RF2000-X44-Programms aus #2995 aus. Ausgangszustand sind Vorhalt zehn, Faktor 152, positiver Saldo eins, positive Richtung und ein ausgabebereiter Timer. Die E-Position vor dem Versuch beträgt im Hostprofil 573.

| Schritte/s | E-Dienst | Saldo vor Berechnung | Vorhalt danach | Saldo nach Berechnung | E-Position nach beiden Diensten |
|---:|---|---:|---:|---:|---:|
| 4.311 | früh | 0 | 10 | 0 | 574 |
| 4.311 | spät | +1 | 9 | 0 | 573 |
| 4.312 | früh | 0 | 10 | 0 | 574 |
| 4.312 | spät | +1 | 10 | +1 | 574 |

Das Programm sperrt die Interrupts mit `CLI` bei `0x312c8` bereits vor der Multiplikation. Beim Produkt 655.272 liest es den Saldo ab `0x31300`. Einen noch offenen Grundschritt kann es durch Abbau des Vorhalts ausgleichen. Beim Produkt 655.424 ist der ganzzahlige Anteil schon zehn. Die Abfrage des Saldos für die Rundung entfällt.

Pro Eingabe läuft der E-Dienst an 14 Stellen bis unmittelbar vor `CLI` und an vier Stellen ab der zweiten Anweisung nach `SEI`. Der Prüfer kontrolliert die STEP-Flanken, beide Bytes jeder Buchung sowie die Wiederherstellung von Registern und Stack. Mit den beiden Grenzwerten und den 52 Geschwindigkeiten der unveränderten Hostfahrten sind das 972 Anordnungen. Bei X 4.899 liegen 42 der 52 Eingaben zwischen 4.283 und 4.286, die übrigen zehn bei 4.323 Schritten/s.

Für weitere 3.224 Aufrufe aus dem Abschnitt X 4.876 bis 4.937 aller 52 Fahrten stimmen Produkt, Vorhalt und Saldo ohne eingeschobenen E-Dienst mit dem Hostmodell überein. Vier Einzelproben ergänzen ganzzahlige Ziele einschließlich null und die Rundung bei offenem oder ausgegebenem Grundschritt.

Die 18 Stellen sind bewusst gewählte Unterbrechungen. Welche Stelle in einer vollständigen Fahrt tatsächlich erreicht wird, hängt unter anderem von der Timerphase ab. Dieser Test prüft die lokale Wirkung. Er bestimmt weder die Häufigkeit der Fälle noch die spätere Zahl der Rückpulse.

## Wiederholung

Die [Eingaben des Blockversuchs](solo_block_lead.md#reichweite-und-wiederholung) mit aktiven Assertions verwenden.

```sh
python3 -B "$R/solo_block_linked.py" "$CURRENT" "$ARDUINO"
```
