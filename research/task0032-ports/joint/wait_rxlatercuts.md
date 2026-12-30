# X44 · Zwei weitere Rückkehrpunkte in N15

**Nach X705 und X986 ist COMPA gesperrt.** Das sind zwei zusätzliche
Beobachtungen derselben Referenzfahrt auf #2995. Sie dienen als
getrennte Voraussetzungen für spätere Pakete. Keine davon ist nötig,
um die [erste Rückkehr nach B27370](wait_rxcruisecut.md) zu prüfen.

| Eigenschaft | Nach X705 | Nach X986 |
|---|---:|---:|
| Takte ab C = 120.474.342 | 2.689.012 | 3.195.133 |
| Bisherige Lesungen | 772 | 816 |
| Letztes COMPB-Flag | B27544 | B27667 |
| Druckproben | 0 | 1 |
| Übrige Schritte | 697 | 416 |
| Energie für den Folgeschritt | 223.173.721 | 190.687.269 |
| Vorbereitetes Intervall | 1.072 | 1.159 |

Der [Prüfer](wait_rxlatercuts.py) vergleicht Adresse, Stapel,
Zähler und Fingerabdruck von Speicher und Registern am äußeren
Schleifenkopf. Er prüft für beide Zustände die N15-Daten mit
Austrittsrate 987, die E-Phase, Richtung und Salden, die neutrale
Skala, E0 mit 190 und 210 °C und den Stand der beiden Tick-Bits.
Die Bremsenergie nach X986 ist 987² + 415 × 457.140.

Bei X705 genügt die Schrittzahl allein noch nicht. Der
[relative Nachweis](wait_rxcruisea.md) lässt dort einen letzten
Sperrdienst zu. Das Bild belegt zusätzlich die bereits erfolgte
Abschaltung. Wer nur den relativen Nachweis verwendet, braucht
stattdessen mindestens das Flag von X706 vor dem ersten Byteende
und eine Schranke für die nächste Buchung.

Der gemeinsame Lauf verwendet die sechs Eingaben der
[Referenzfahrt](wait_rxphase.md) mit aktiven Assertions. Er gibt
zuerst die identische Zeile `WAIT_RXCRUISECUT` und dann
`WAIT_RXLATERCUTS` aus. SHA-256 der zweiten Zeile samt LF
`5dd361a7728a66852aec0dc7feaa2db3a9675b258d195d39972a33a914809208`.
Die [Regressionen](wait_rxlatercuts_test.py) prüfen auch abweichende
Zähler, Sperren und Intervallwerte.
