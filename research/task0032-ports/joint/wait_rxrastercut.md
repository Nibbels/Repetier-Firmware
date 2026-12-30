# X44 · Drei Rückkehrpunkte vor N62, N63 und N65

**In N17, N18 und N19 liegt jeweils nach dem ersten E-Grundpuls
eine offene Vordergrundstelle vor dem nächsten Timer1-Flag.**
Der [Prüfer](wait_rxrastercut.py) verlängert die
[gemeinsame Referenzfahrt](wait_rxjoincut.md) einmal bis kurz
nach X1495. Alle Zeitangaben gelten in Takten ab C = 120.474.342
auf Arduino #2995.

| Ereignis | N17 | N18 | N19 |
|---|---:|---:|---:|
| Schritt | X1434 | X1464 | X1495 |
| Timer1-Flag | 4.630.832 | 4.795.661 | 4.960.322 |
| E-Impuls ab Auswahl | 4.631.732 | 4.796.379 | 4.961.338 |
| COMPA gesperrt und RETI beendet | 4.634.475 | 4.799.084 | 4.964.075 |
| Geprüfter Schnitt | **4.634.476** | **4.799.086** | **4.964.076** |
| Vordergrundadresse | `0x7128` | `0x6686` | `0x3bafc` |
| Nächster Timer1 | 4.636.666 | 4.801.232 | 4.966.085 |
| Nächster COMPB | 4.637.402 | 4.801.242 | 4.965.082 |
| Nächster Überlauf | 4.637.338 | 4.801.178 | 4.965.018 |
| Nächstes Byteende | 4.706.306 | 4.864.305 | 5.033.308 |
| Paket | N62 | N63 | N65 |

Alle drei Schnitte liegen unmittelbar nach einem oder zwei
Pflichttakten im unterbrochenen Vordergrund. Die Prüfung bindet
Adresse, Stapel, Speicher, Register, freigegebene Interrupts und
den leeren Interruptstapel. Die Timertermine kommen aus dem
laufenden Modell. Die vier vorhandenen Spuren erlauben zusätzlich
den Abgleich der Fälligkeiten und Bytegrenzen.

## Zustand beim Wiedereintritt in den Vordergrund

| Merkmal | X1434 | X1464 | X1495 |
|---|---:|---:|---:|
| X-Position | 62 | 92 | 123 |
| Restschritte | 29 | 30 | 29 |
| Positive E-Schritte insgesamt | 15 | 19 | 23 |
| Vorhalt | 7 | 7 | 8 |
| E-Fehler | 26 | 28 | 27 |
| Abgeschlossene Rate | 3.111 | 3.468 | 3.567 |
| Energie für den Folgeschritt | 10.137.649 | 12.271.009 | 13.185.289 |
| Vorbereitete Rate | 3.183 | 3.503 | 3.631 |
| Vorbereitetes Intervall | 5.085 | 4.591 | 4.446 |
| Erledigte Lesungen | 1.102 | 1.124 | 1.168 |
| COMPB-Zähler | 258 | 298 | 338 |

Der Ring enthält jeweils 39 Einträge. Gegenüber dem früheren
Schnitt ist im aktiven Deskriptor nur die Restlänge um eins
gefallen. Der Nachfolger ist unverändert. `cadence(n)` berechnet
die Felder aus den [festen Rasterenergien](wait_rxrasterz.md).
Der Anstieg um 457.140 pro Schritt endet spätestens an der jeweiligen
Höchstenergie. Bei N18 ist sie bereits für den zweiten Schritt
erreicht. E-Saldo, Sperrmaske und Z-Korrektur sind null. TIMSK0
steht auf fünf. Neue E-Buchungen bleiben möglich.

Es liegt kein Byte in der Empfangs-FIFO. Das I-Bit ist gesetzt,
der Pflichtbefehl nach RETI ist erledigt. Die drei Stellen liegen
innerhalb von Vordergrundaufrufen. Für den Anschluss gilt die
Kurve für **beliebigen Anschnitt** mit dem Zuschlag von sechs
Takten. E0 ist bei 190 °C Ist und 210 °C Soll. Druckzähler und
Tick-Bits bleiben null. Seit dem früheren Schleifenkopf ist
vor B28152 kein weiteres Feature möglich.

Die Bedingungen des [früheren Schnitts](wait_rxjoincut.md) gelten
weiterhin, insbesondere das ungestörte G1-Profil mit belegtem Ring
und der Timer0-Kalender mit seinen Antwortzeitgrenzen. Die
Beobachtungen setzen die jeweilige Vorgeschichte voraus. Eine
neue gemeinsame RX-Frist folgt daraus erst zusammen mit der
Rechnung für die nachfolgenden Interrupts. Keine Hardwarefreigabe.

## Wiederholung

Mit aktiven Assertions und denselben sechs Eingaben wie bei der
[Referenzfahrt](wait_rxphase.md). Die zweite Zeile prüft optional
die vier vorhandenen Spuren.

```sh
python3 -B -m unittest joint.wait_rxrastercut_test joint.wait_rxrasterz_test joint.wait_rxjoincut_test joint.wait_rxjoinz_test
python3 -B -m joint.wait_rxrastercut_test "$W/observe4"
python3 -B joint/wait_rxrastercut.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXRASTERCUT ' | sha256sum
```

Der Lauf reproduziert zuerst `WAIT_RXJOINCUT`. SHA-256 der Zeile
`WAIT_RXRASTERCUT` samt LF
`a14ba4cfc276aa30a933a7fb70ae6ebf826fc4aef8ee28695bd690cbb38dc98d`.
