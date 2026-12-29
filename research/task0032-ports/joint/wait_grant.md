# X44 · Die Heizfreigabe nach tatsächlichem Z-Warten

**Bei der Heizfreigabe `0xec26 × 0xe438` reichen mit freier
Timer3-Probe je 1.179 Takte bis zum nächsten E-Dienst und zum
nächsten Timer1.** Für TX bis 84 bei fortgesetzter Fahrt waren
[je 1.387](progress.md) hinreichend. Die neue Grenze gilt auch im
breiten Modell. Sie erfordert den Warteweg über `0xecda`, beide
abschließenden Flagtests frei und eine ausreichende Z-Frist.

A und T bezeichnen untere Grenzen ab der TX-Auswahl für die erste
COMPA-Auswahl und die nächste Timer1-Auswahl. Eine Zeile pro Paar
genügt. Die Angaben gelten auf Arduino #2995 bis zur ersten
Empfangslücke unter den [Betriebsbedingungen](progress.md) auf
10.196 gemeinsamen Phasen.

| Weg beim Paar mit `0xe438` | A | T |
|---|---:|---:|
| Freie Probe, bisheriger Rückweg bis 625 ohne weitere Verkürzung | 1.186 | 1.186 |
| Freie Probe, Z-Frist erlaubt höchstens 618 | 1.095 | 1.496 |
| Wie oben | 1.179 | 1.179 |
| Wie oben | 1.464 | 1.095 |

Bei der [Z-Frist](wait_deadline.md) reichen für T = 1.179 ein
TCNT1-Stand C bei TX bis 1.817 und eine gespeicherte Zeitbasis
B mit B + C ≤ 4.819. Nach einer wirklichen Z-Flanke im selben Aufruf
ist B höchstens null. In allen drei kürzeren Fällen gilt
`84 + 625 < T`. Bei der ersten Probe ist der Ausweichweg
`0x31090` damit ausgeschlossen. Die Rechnung mit 618 ist hier
unabhängig von der Kalibrierung. Sie verlangt für die verkürzte
Rückkehr den genannten Fristnachweis auch dann, wenn gar kein
weiterer Timer1 bis zur Lücke ausgewählt wird.

## Freie Timer3-Probe

Es genügt, wenn beide erreichten Tests bei `0xde54` und `0xde66`
frei bleiben. Eine mögliche Begründung ab der Auswahl von TX ist
**TOV3 frei und TCNT3 höchstens 65.531 bei A ab 1.409**. Dafür
gelten die [Timer3-Bedingungen](plane.md) mit Teiler 256. Die
Einschränkung auf 1.409 gilt für diese Herleitung aus dem Zählerstand.
Die direkt geprüften freien Tests brauchen diese Ergänzung nicht.

Die betrachteten alten Rückwege haben vor RETI keine weitere Öffnung.
An `0xe436` steht noch ein IN vor der CLI. Bei weiter wartendem RX
kann nach IN höchstens ein RX vor der CLI liegen. B und O werden
frühestens bei 1.532 sichtbar. Gewinnt hier Timer1, liegen noch vor
der CLI drei Öffnungen. Die dritte RX-Auswahl liegt dann spätestens
bei `84 + 625 + 1 + 206 + 2 × 82 = 1.080`. Selbst mit 82 Takten bis
zur Rückkehr ist die Lücke bereits erreicht. Andernfalls kosten
beide Tests bis zur zweiten Probe höchstens
`84 + 625 + 1 + 82 + 179 = 971` Takte. Für alle 256 Vorteilerphasen
liegt ein neuer Überlauf frühestens bei 1.025.

## Weitere Rückkehrstellen

Die Tabelle nennt A für die Heizfreigabe ab CLI ohne zusätzliche
T-Frist. Die freie Probe lässt den alten Timer1 unverändert. Ohne
Z-Uhr wird die Probe `0x31008` im alten Timer1 nach TX nicht erreicht.
Beide Bedingungen sind getrennt verwendbar.

| Timer1 | Freie Probe, beide Modelle | Ohne Z-Uhr, Fahrt | Ohne Z-Uhr, breit |
|---|---:|---:|---:|
| Restauftrag `0xe7f6` | 1.351 | 1.303 | 1.324 |
| Langer Auftrag `0xe802` | 1.345 | 1.296 | 1.318 |
| Queue-Rückgabe `0x28454` | 1.396 | 1.358 | 1.379 |

An `0x28454` ohne Aufwärmzweig reichen sogar 1.084 bzw. 1.156 für
die CLI. Der [Prüfer](wait_grant.py) verwendet dort die 281 Takte
des regulären Rückwegs. Die Rückkehrgrenzen ohne Z-Uhr entstammen
der [Pfadprüfung](later_again.md). Die freie Probe allein verkürzt
keinen der beiden Widerrufe. Bei `0x28454` ohne Z-Uhr sind beide
auch ohne weitere A- und T-Vorgabe abgedeckt.

Für die alte und die neue Timer1-Ausführung wird kein gemeinsamer
Zeitabschlag übernommen. Der Lauf berechnet die unverkürzte Folge
mit der jeweils zulässigen Grenze des alten Rückwegs. Er vergleicht
die Präfixsuche mit allen 210 Reihenfolgen und prüft an jedem
Eckpunkt beide unmittelbaren Nachbarn. Die [Tests](wait_grant_test.py)
öffnen alle gemeinsamen Phasen erneut. Der Aufruf erfolgt über die
gemeinsame Prüfung oder mit `python3 -B -m unittest joint.wait_grant_test`.
Der konkrete Empfangszeitpunkt eines Bytes oder eine vollständige Druckhistorie
werden dabei nicht vorausgesagt. `releaseProof=False`.
