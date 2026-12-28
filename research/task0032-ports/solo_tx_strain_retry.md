# Solo X44 · Welche Schrittwiederholung zur Kraftmessung passt

**Acht weitere Adresspaare sind in allen 10.196 gemeinsamen Phasen abgedeckt.** Bei TX bis 84 sinkt der Rest der Kraftmessung von [63 auf 55 Paare](solo_tx_strain_revoke.md). Der [Prüfer](solo_tx_strain_retry.py) erhält sowohl die Wiederholung wegen Z als auch die wegen E.

## Achsen des aktiven Eintrags

Bei 0x91ec gilt für eine weiterhin gültige Beobachtung, dass ein Eintrag aktiv und Bit 6 in `dir` null ist. Das Bit bezeichnet eine nominale Z-Bewegung des Eintrags. Die Korrektur des Druckbetts darf weiterlaufen.

- Eine positive [Kontextprüfung](solo_tx_sense.md) muss durch `continuesAtMinimum` und `candidate` gehen. Dort liest 0x20a48 das Richtungsbyte. Der lange Rückweg ab 0x20a58 liefert Bit 6 XOR 1, die früheren Ausgänge liefern null.
- Bei unverändertem Eintrag kann Timer1 Achsenbits löschen. Die Schreibstellen bei 0x2c97a, 0x2d644, 0x2d782 und 0x2d948 verknüpfen den alten Wert jeweils durch UND mit einer Maske. Das Setzen der Bewegungsachsen gehört zur Vorbereitung eines neuen Eintrags. Es gelten weiterhin gültige Objekte, erhaltene Register sowie der Schutz des aktiven und folgenden Eintrags vor fremden Schreibzugriffen.
- Der [vorige Nachweis](solo_tx_strain_revoke.md) lässt ohne Widerruf nur den nahtlosen Wechsel des aktiven Eintrags zu. Der Aufruf bei 0x2d0fa holt den Nachfolger, dessen Adresse in r14 und r15 gesichert wird. Der Leseposition 39 folgt 0. Für alle 40 Positionen stimmt die Adresse mit dem Eintrag überein, den 0x2d1a4 und 0x2d1a8 nach der Rückgabe eintragen. Der Aufruf bei 0x2d1b0 übergibt denselben Nachfolger zur Initialisierung. Jeder vollständige Rückweg ohne Widerruf besteht hier erneut die Prüfung bei 0x2c86e. Andernfalls ruft 0x2c876 den Widerruf auf.

Damit bleibt die Aussage auch nach mehreren Timer1-Aufrufen erhalten. Die späteren Prüfungen im selben DMS-Aufruf können einen Widerruf weiterhin nicht zurücknehmen.

## Zwei getrennte Laufzeitgrenzen

Ab 0xe7a8 und 0x2d216 kann der alte Timer1 vor sieben Auswahlen nur über die [Wiederholungswege](solo_tx_retry.md) zurückkehren. Bei einer Wiederholung wegen Z liest der Prozessor bei 0x2d246 dasselbe Richtungsbyte mit gesetztem Bit 6. Für diesen Fall gelten die unveränderten Timer1-Grenzen und die kürzeren Vordergrundzeiten nach Widerruf. Bei fehlender E-Kapazität bleiben die ursprünglichen Vordergrundzeiten erhalten. Hier genügen ab 0x2d216 höchstens 285 Takte bis einschließlich RETI. Ab 0xe7a8 kommen je nach Zahl der Auswahlen 175 oder 177 hinzu. Ein alter Timer1, der weiterläuft, behält in beiden Fällen die ursprüngliche Prüfung.

Bei 0xe7a8 sind damit die Fortsetzungen 0x9336, 0x93a8, 0x9d1e und 0x9dde abgedeckt. Bei 0x2d216 sind es 0x9338, 0x93a8, 0x93aa und 0x9d1e. Von den zehn betrachteten Paaren bleiben 0xe7a8 mit 0x9338 und 0x93aa offen.

| Klasse | TX bis | Paare offen | Davon Kraftmessung | Kombinationen aus Paar und Phase |
|---|---:|---:|---:|---:|
| Breit | 84 | 461 | 55 | 3.309.772 |
| Breit | 74 | 421 | 51 | 3.039.582 |
| Fortgesetzte Fahrt | 84 | 335 | 55 | 2.592.542 |
| Fortgesetzte Fahrt | 74 | 303 | 51 | 2.365.309 |

Die Grenzen gelten bis zur ersten Empfangslücke unter den Bedingungen des Vorgängers. Der Prüfer benötigt dieselben drei Eingaben und aktive Assertions. `releaseProof=False`.
