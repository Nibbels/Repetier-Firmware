# X44 · Welche Byteabstände an der dritten Öffnung genügen

**Endet das dritte Byte frühestens 1.481 Takte nach der TX-Auswahl,
sind alle vier Restpaare an `0xe7a8` bis zur ersten Empfangslücke
abgedeckt.** Das erste Byte darf in TX beliebig früh enden. Bei
durchgehender E-Aufnahmereserve genügen 1.426 Takte. Wenn das dritte
Byte ganz ausbleibt, ist die Bedingung ebenfalls erfüllt. Ein früheres
Byteende belegt keinen Fehler.

Die [Rechnung](step_third_wire.py) verwendet TX bis 84, die [beiden
Vorgeschichten](step_third.md) ohne früheres A im Timer1, die zusätzliche
[Zählergrenze](step_third_clock.md) und die 10.196 gemeinsamen Phasen
von Arduino #2995. Sie verlangt weder einen bestimmten vorherigen TOP
noch ein Mindestalter des letzten Z-Schritts. Die Spalten nennen den
**ersten ausreichenden Takt des dritten Byteendes**, wenn nur die
jeweilige Art des Aufschubs möglich ist.

| Vordergrund | E bei Rest null | E markiert | Z kurz | Z lang | Z mit Flag |
|---|---:|---:|---:|---:|---:|
| Kraftmessung `0x93aa` | 1.290 | 1.294 | entfällt | entfällt | entfällt |
| Heizfreigabe `0xe438` | 1.481 | 1.455 | 1.419 | 1.426 | 1.409 |
| Ablehnung der Simulation `0xf08c` | 1.385 | 1.359 | 1.323 | 1.330 | 1.313 |
| Thermische Abschaltung `0x2b4f8` | 1.389 | 1.363 | 1.327 | 1.334 | 1.317 |

Bei TX bis 74 sinken die Zahlen um zehn Takte. Die Schätzung
1.481 verlangt im Vergleich zum frühestmöglichen dritten Byteende
bei 1.280 höchstens 201 zusätzliche Takte, entsprechend 12,5625 µs.
Sie dient der Bewertung eines tatsächlich vorliegenden Byteverlaufs.

## Warum das dritte Byte ausreicht

Die Gegenrechnung aller 210 Reihenfolgen prüft zunächst die alten
Fristen. Bei den verbleibenden Paaren kann nur noch COMPA (A) an der
Schrittöffnung vor RX gewinnen. Bei A an der Zusatzöffnung oder bei
RX an der Schrittöffnung endet die Folge schon vor 640. COMPB wird
frühestens bei 2.316 sichtbar, Überlauf frühestens bei 2.252 und ein
weiteres A nicht vor dem Mindestabstand 2.470.

Für jede mögliche Rückkehr und jeden Eintritt des nächsten Timer1
zählt der Prüfer die drei folgenden RX-Auswahlen. Bei der langen
Z-Frist prüft er vor jeder Auswahl, ob der nächste Timer1 überhaupt
schon eintreten kann. Dazu verwendet er TCNT1 bei TX bis 1.233.
Die Reihe ohne Eintritt bleibt mit allen 386 Takten erhalten.

Im längsten Fall liegen die drei Lesungen spätestens bei 1.480,
1.564 und 1.648. Die erste Zahl entsteht durch
`84 + 175 + 231 + 271 + 516 + 170 + 33`. Für die zweite Lesung
liegt die nächste Grenze bei 1.920, für die dritte bei 2.560.
Selbst das Ende des dritten RX liegt mit 1.697 vor dem frühesten
vierten Byte. Die [Tests](step_third_wire_test.py) prüfen alle
vier Adressen und die Gleichheit am Vergleich für die lange Z-Frist.

Das Ergebnis gilt für den ersten bereits angebotenen TX bei
fortgesetzter Fahrt mit den genannten Vorbedingungen. Es ist keine
Vorgabe zur Drosselung der seriellen Schnittstelle. `releaseProof=False`.
