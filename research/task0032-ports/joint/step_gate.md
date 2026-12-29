# X44 · Welche Timerphasen nach dem IN noch möglich sind

Beim [ersten wartenden TX](ready_age.md) an `0x2d216 × 0xe438` bleiben
für die lange Heizfreigabe ohne COMPA (A) beim vorausgehenden IN und
bis zum TX höchstens **4.032 der 10.196 gemeinsamen Phasen** übrig.
Die früheste mögliche nächste COMPB-Flanke (B) liegt dann bei 2.528
Takten ab TX. Der [Prüfer](step_gate.py) verwendet Arduino #2995, die
[Zählerprüfung](step_clock.md), den [Eintritt](step_grant_entry.md)
und das durchgehende warme Raster. Der Fall mit A wird separat geprüft.

## Vorrang unmittelbar vor der Heizfreigabe

Ein vorheriger Timer1 unmittelbar vor dem IN ist unter den
[regulären Abstandsbedingungen](../solo_tx_spacing.md) ausgeschlossen.
Bis zum Eintritt vor CLI verstreicht nur der eine Takt des IN. Bei
mindestens 13 Takten Abstand reicht das nicht. Die Ausnahme mit schon
erkanntem Flag setzt einen positiven Rest voraus, den der aktive Schritt
ausschließt. Ein nach dem zweiten Test erst verspätet sichtbares altes
Flag gehört weiterhin nicht zu diesem Modell.

* Gewinnt B vor IN, kann kein zweiter B vor TX gewinnen.
* Andernfalls hatte B dort noch kein bedienbares Flag. Nur Überlauf
  (O), RX, TX oder Timer3 mit höchstens 111 Takten können den Beginn
  noch verzögern. Mit IN, Eintritt und vier Takten Unsicherheit ist
  ein bei den drei Auswahlen bedienter B am ersten NOP höchstens
  `111 + 1 + 196 + 4 = 312` Takte alt.

Bei [ungeteilter Timer3-Synchronisierung](booking.md) kann die lange
Heizfreigabe nur zusammentreffen mit einem früheren B ohne solche
Synchronisierung. Die vier Preise sind dann 582, 691, 651 und 651.
Bei B im alten Timer1 benötigen die übrigen zwei Dienste höchstens
164 Takte, bei B der Zeile null höchstens 167. Die Rechnung zieht
von 4.096 das Flagalter, die 177 eigenen Takte und diese drei Preise
ab. Die bekannte Untergrenze der Dienstdauer beschränkt das andere
Intervallende.

Ohne B im alten Timer1 müssen O und zwei RX das Angebot verdrängen.
Das dauert ab dem NOP höchstens 426 Takte. Für drei Byteenden inklusive
des Zielbytes muss das erste mindestens `1.280 − 426 − 84 = 770`
Takte zurückliegen. Nur die zweite Rückstandsgrenze lässt das zu.
Das zu O gehörige B-Flag liegt 64 Takte später. Es wurde schon vor
dem NOP bedient. Damit gilt für das folgende B die Untergrenze
`4.096 + 64 − 1.206 − 426 = 2.528`.

| Rückstand RX / B und O | Mit B im Timer1 frühestens | Ohne B im Timer1 frühestens | Phasen vereinigt |
|---|---:|---:|---:|
| 691 / 1.523 | 2.752 | entfällt | 3.702 |
| 968 / 1.206 | 2.752 | 2.528 | 4.032 |

Die [Gegenprobe](step_gate_test.py) zählt die 16.384 Positionen für
beide Preisfamilien und sechs Alterskombinationen einzeln durch.
Sie prüft auch den Wechsel bei 769/770 Takten. Eine zulässige Position
ist noch kein beobachteter Ablauf. `releaseProof=False`.

```sh
python3 -B joint/step_gate.py
python3 -B -m unittest joint.step_gate_test
```
