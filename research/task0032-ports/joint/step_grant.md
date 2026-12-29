# X44 · COMPA unmittelbar vor dem Sichern von SREG

Für das Paar `0x2d216 × 0xe438` sind bei **COMPA vor dem IN
`0xe436` alle 10.196 gemeinsamen Phasen abgedeckt**. Im ungünstigsten
betrachteten Fall muss das nächste A-Flag frühestens bei 1.111
liegen. Der geprüfte Ablauf liefert 1.118. Das gilt bei TX bis 84
für Arduino #2995 und die [fortgesetzte Fahrt](../solo_tx_print.md).
Bei TX bis 74 genügen 1.101. Die Zahlen beziehen sich auf das
Auftreten des Flags in CPU-Takten ab TX-Auswahl.

Unmittelbar nach dem IN gewinnt der alte Timer1. TX wartet bereits
an dessen erster Öffnung. In diesem Timer1 tritt bis zur TX-Auswahl
kein weiterer COMPA (A) ein. Beide [Rückstandsklassen](ready_age.md)
sind zulässig, einschließlich bis zu 1.523 Takten Flagalter bei
höchstens 691 Takten RX-Alter. Es gelten der [Zählernachweis](step_clock.md),
die normalen [Aufschubpfade](step_retry.md), die [autonome E-Uhr](booking.md)
ohne Neufreigabe und der [gemeinsame Vorteiler](grant_sensor.md) von
Timer0 und Timer3. Der Fall ohne A vor IN hat eine
[eigene Rechnung](step_gate.md).

## Abstand bis zum nächsten A

[Der Prüfer](step_grant.py) setzt zunächst die Vordergrunddauer ab CLI
auf 392 Takte. Für alle Aufschübe bestehen dann sämtliche Reihenfolgen
ohne zusätzliche Frist. Die Fehlerabschaltung bei `0xe604` deckt dieser
Fall ebenfalls ab. Sie setzt das gespeicherte Fehlerbyte, an dem die
angeforderte Freigabe [spätestens nach 109 Takten endet](later_lease.py).
Für die längere Freigabe bleiben also höchstens
[170 Takte bis zum ersten NOP](step_grant_entry.md).

Bei einer vorherigen Synchronisierung in COMPB (B) benötigt der
Vordergrund nach der [gemeinsamen Timer3-Prüfung](../solo_tx_heat_shared.md)
ebenfalls höchstens 392 Takte. Es bleibt deshalb nur B ohne
Synchronisierung. Je nach PWM-Zeile genügen [582, 691, 651 oder
651 Takte](pwmprice.md). Bis STEP kosten drei frühere Dienste und
der eigene Weg zusammen höchstens

```text
177 + max(691 + 82 + 82, 582 + 85 + 82, 85 + 82 + 82) = 1.032
```

Der zweite Ausdruck im Maximum deckt B mit Überlauf ab, der dritte
den schon zuvor erledigten B. Drei RX und das Zielbyte schließen die
Abstände der Byteenden aus. Vom letzten A-RETI bis TX vergehen also
höchstens ein Takt für IN, 170 für den Eintritt und 1.032 bis STEP.
Damit ist das nächste autonome A-Flag frühestens bei
`2.321 − 1 − 170 − 1.032 = 1.118` möglich.

## Die fünf kritischen Takte

Ohne die gemeinsame Phase fordert die Rechnung bei TX bis 84 die
nächste A-Auswahl ab 1.123. Nur der kurze E-Aufschub mit Restzeit
null und bis zu 271 Takten bis RETI erreicht diese Schwelle. Bei
einer um fünf Takte kleineren Summe aus TX, altem Timer1 und
[Heizfreigabe](grant_clock.md) reicht bereits 1.118.

Die [Zeit bis zum ersten Test](../solo_tx_grants.md) und die
Restzeit ab demselben Test lassen sich im Aufrufgraphen trennen.
Bei `0xde54` sind die Rückkehradresse und der Zustand der Altersprüfung
eindeutig. Die gesperrte Rechnung lässt für jede feste
Kanalbelegung jeden ihrer Nachläufe mit dem jeweils längsten
Vorlauf zu.

| Alte Hotend-Anforderung | Bis `0xde54` | Ab `0xde54` bei zweitem Aufruf | Zusammen |
|---|---:|---:|---:|
| Null | 153 | 357 | 510 |
| Positiv mit gültigem Vergleich | 165 | 351 | 516 |

Für mehr als 511 Takte kommt nur die zweite Zeile mit neuem TOV3
zwischen den beiden Tests infrage. Die Tests liegen elf Takte
auseinander. Auch der gesamte zweite Befehl zählt zur Obergrenze.
Es dürfen höchstens vier Takte aus TX, altem Timer1 und Vorlauf
fehlen. Daraus ergibt sich ein neues TOV3 zwischen
`84 + 271 + 165 − 4 = 516` und `84 + 271 + 165 + 14 = 534`.

Ein rechtzeitiges A-Flag müsste zwischen 1.118 und 1.122 liegen.
Der Abstand zum neuen TOV3 wäre 584 bis 606 Takte. Zwischen neun
und zehn Timer0-Schritten von 576 bzw. 640 Takten ist keine
passende Flanke möglich.

## Kontrolle aller Phasen

Für jede Rückkehr und jeden der 64 Taktreste ermittelt die Prüfung
den kleinsten Verlust gegenüber der Summe der drei Maxima, bei dem
eine gemeinsame Flanke möglich bleibt. Die Ausgabe `caps` nennt die
Obergrenze für diese Summe abzüglich der angesetzten TX- und
Rückkehrzeit. Sie darf nur zusammen mit den jeweiligen Maxima
verwendet werden. Jeder noch scheiternden A-Auswahl ordnet der Prüfer
das letzte dazu passende A-Flag zu. Die Auswahl darf beliebig später
als das Flag liegen. Die vollständige Rechnung endet bei 1.110
bzw. 1.100 als spätestem potenziell kritischen Flag.

Im gemeinsamen Lauf verwenden `linked(ins,irq)` und
`qualify(proof,case,split)` dieselben verknüpften Befehle und
Eingaben wie die Aufschubprüfung. Die [Tests](step_grant_test.py)
zählen die Taktverluste vorwärts, prüfen alle 16.384 Positionen
und wiederholen beide TX-Grenzen. In `research/task0032-ports`
mit aktiven Assertions ausführen.

```sh
python3 -B -m unittest joint.step_grant_test
```

Die Aussage endet an der ersten Empfangslücke. Sie setzt das
genannte Taktmodell voraus. `releaseProof=False`.
