# X44 · Erster wartender TX am dritten NOP

Bei `0xe7a8` bleiben im Arduino-Bau #2995 **vier Vordergrundadressen
mit je höchstens 6.192 Phasen**. Das sind `0x93aa`, `0xe438`, `0xf08c`
und `0x2b4f8`. Für alle vier genügt es, wenn die nächste COMPA-Auswahl
erst nach Takt 259 ab TX erfolgt, bei TX bis 74 nach Takt 249.

Der [Prüfer](step_third.py) verwendet beide Vorlaufklassen des
[ersten wartenden TX](ready_age.md) und die 10.196 gemeinsamen Phasen.
Er behandelt den Fall ohne früheres COMPA (A) im selben Timer1.
Der Zweig mit A ist für diese Stellen bereits durch die vorherige
Prüfung abgedeckt. Die Aussagen reichen jeweils bis zur ersten
RX-Lücke und setzen die dort geprüften Druck-, Timer-, Puffer- und
Speicherbedingungen voraus. Der [reguläre Timer3-Vorlauf](../solo_adc_wrap.md)
gilt hier auch für den COMPB-Dienst (B) unmittelbar vor dem Eintritt.
Ein zusammengefallenes Flag oder ein erst nach der letzten Prüfung
sichtbarer älterer Timer1-Treffer liegt außerhalb dieses Modells.

## Vor dem alten Timer1

Zu jeder der 15 Vordergrundadressen prüft der Lauf den unmittelbar
vorher ausgeführten Befehl und alle Zugänge dazu im Maschinenprogramm.
Dieser Befehl kostet höchstens drei Takte. Zuvor war eine
Interruptauswahl möglich. Für die Vorgänger eines IN ist auch ein
Rücksprung über RET zulässig. Die [Terminalprüfung](step_terminal.py)
und der [Schritteintritt](step_grant_entry.md) sichern den regulären
Timer1-Fall ab. Ein dort ausgewählter Timer1 könnte innerhalb der
drei Takte nur mit einem [positiven Rest](../solo_tx_spacing.md)
erneut aufgerufen werden. Der hier betrachtete Schritt verlangt
Rest null. Eine frühere Auswahl von A bleibt möglich.

Vor TX gibt es zwei Dienste und zwei eigene Takte ab dem ersten NOP.
Unter den [Vorbedingungen zum Rückstand](ready_age.md) können weder
zwei B noch zwei Überläufe (O) diese beiden Dienste stellen.
Zwei reine RX würden einschließlich TX nur 250 Takte brauchen.
Selbst mit 968 Takten Rückstand erfordern das zweite frühere
Byte und das Zielbyte zusammen mindestens 312 Takte.

Wenn B sowohl beim vorigen Befehl als auch im alten Timer1 gewinnt,
sind es zwei aufeinanderfolgende B. Höchstens einer kann Timer3
synchronisieren. Aus den [vier PWM-Zeilen](pwmprice.md) ergeben sich
mit acht Takten Eintritt folgende Maxima.

| Zeile des ersten B | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| Erster B mit Synchronisierung | 728 | 837 | 797 | 797 |
| Zweiter B ohne Synchronisierung | 691 | 651 | 651 | 582 |
| Erster B ohne Synchronisierung | 582 | 691 | 651 | 651 |
| Zweiter B mit Synchronisierung | 837 | 797 | 797 | 728 |

Beide zusammen kosten höchstens 1.488 Takte. Zusammen mit vier
Takten Unsicherheit, dem vorherigen Befehl, dem Timer1-Eintritt,
zwei NOP und dem anderen Dienst ergeben sich
`4 + 3 + 198 + 2 + 1.488 + 85 = 1.780`.
Bei einem A vor dem Befehl genügen
`4 + 3 + 198 + 2 + 231 + 837 + 85 = 1.360`.
Damit kann das nächste A frühestens bei `2.470 − 1.360 = 1.110`
liegen. Beide Rechnungen begrenzen auch TCNT1 bei der TX-Auswahl.

Ohne A vor diesem Befehl konnte ein im alten Timer1 bedienter B
damals noch kein sichtbares Flag haben. Sonst hätte B bereits dort
gewonnen. Der folgende B liegt frühestens bei `4.096 − 1.780 = 2.316`.
Wenn O und RX die früheren Dienste sind, wurde der zu O gehörige B
bereits vor dem ersten NOP bedient. Sein Flag folgte O um 64 Takte.
Daher reichen selbst bei einem alten O
`4.096 + 64 − 1.523 − (2 + 85 + 82) = 2.468`.
Die Prüfung verbindet beide Grenzen mit den
[zulässigen Phasen der Vorgängerzeile](ready_grid.md).
Verschiedene Timer1-Auswahlen oder ähnliche CPU-Zeiten allein belegen
keine Erreichbarkeit dieser Phasen.

## Vom TX zum Schritt

Auf Wegen zur frühen Rückkehr gibt es die Auswahl am Schritt nach
höchstens 175 Takten oder zwei Auswahlen nach 9 und 177 Takten.
Die erste der beiden liegt bei `0xe7ba`. Der Prüfer lässt an dieser
Stelle vorsichtshalber auch andere Dienste als A zu. Bis zum Schritt
können höchstens A und RX zusammen hinzukommen. B und O werden in den
gemeinsamen Phasen erst ab 1.532 sichtbar. Ein zweites A ist zu früh.
Bei gesetztem Vergleichsflag an der Z-Abfrage ist der spätere
Sollwert höchstens

`1.780 + 84 + 177 + 231 + 82 + 52 + 4 + 512 = 2.922`.

Das genügt für den kurzen Weg. Für alle übrigen Fälle gelten die
[getrennten Aufschubzeiten](step_retry.md), mit der neuen Grenze
von 1.780 für TCNT1 und ohne zusätzlichen Zwei-Takt-Abzug für den
ersten Eintritt. Bei einer langen Z-Frist darf die erste neue
Timer1-Auswahl nur entfallen, wenn auch mit vier Takten Unsicherheit
die Summe aus Zählerobergrenze und spätester Auswahl unter 3.000
liegt. Eine Zeitüberschreitung vor dieser Auswahl bleibt erhalten.

Für `0x9338` und `0x93aa` prüft der Lauf den [Widerruf der
Kraftmessung](../solo_tx_strain_revoke.md) erneut. Nach Widerruf
genügen bis zur ersten Vordergrundöffnung 26 oder 44 Takte bei
unveränderter Timer1-Rechnung. Ohne Widerruf ist Bit 6 des aktiven
Eintrags [weiterhin frei](../solo_tx_strain_retry.md). Damit bleibt
nur der [E-Aufschub ohne nominales Z](step_capacity.md) mit 219
Takten bei freiem Flag oder 233 bei Markierung. Bei `0x93aa`
und TX bis 74 verbleibt allein diese letzte Möglichkeit.

## Gegenproben

`linked` prüft die Eintrittsstellen und die Timer1-Induktion der
Kraftmessung. `crosscheck` wiederholt die Widerrufskurven und
kontrolliert 2.084 Befehlsadressen einschließlich gesperrter Aufrufe
über sieben Vordergrundöffnungen. Kein direkter Zugriff ändert in
diesem Bereich die Timer1-Register, die Z-Uhr oder die Restzeit.
Für die 96 indirekten Schreibstellen gelten die bisherigen
Besitzverhältnisse. `qualify` verarbeitet die zuvor geprüften
Phasenmasken. Bei der Gegenrechnung aller 210 Reihenfolgen pro
Zeitkurve stimmen die zulässigen Fristen mit der Präfixsuche überein.

Die [Tests](step_third_test.py) öffnen alle 10.196 Phasen für alle
15 Stellen erneut und verzichten auf engere Vordergrundkurven.
Bei `0x1f414` reicht sogar ein Zähler bis 1.812. Mit 1.813 bleibt
genau der Grenzfall `1.813 + 1.183 + 4 = 3.000` erhalten.
Ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.step_third_test
```

Die Prüfung bewertet den angegebenen Build unter den genannten
Bedingungen. `releaseProof=False`.
