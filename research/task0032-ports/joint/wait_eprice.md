# X44 · Dauer eines COMPA ohne E-Schritt bei der Heizfreigabe

**Ein leerer E-Auftrag nach vollständig abgelaufener Wartezeit kostet
145 Takte. Das Nachstellen des Vergleichs bei einer Restzeit von 36
oder 40 kostet 156.** Beide Zahlen gelten von der Auswahl des
Timer0-COMPA bis zum Ende von RETI auf Arduino #2995 bei wacher CPU.
Sie enthalten fünf Takte bis zum Vektor und drei für den Sprung.
Der nach RETI wiederaufgenommene Vordergrundbefehl zählt separat.

## Bedeutung für die erste Lesung

Bei `0xec26 × 0xe438` mit [freier Timer3-Probe](wait_grant.md)
und [Z-Frist](wait_deadline.md) darf COMPA an der ersten Öffnung
gewinnen, wenn sein Weg kurz genug ist. Für einen alten Timer1-Rest
L, einen COMPA mit Kosten K und RX an der zweiten Öffnung endet das
Lesen von UDR0 spätestens bei `84 + L + 394 + K + 33` ab TX-Auswahl.
Die Rechnung setzt die [Betriebsbedingungen](wait_window.md) voraus,
darunter einen leeren Empfänger bei TX und ein erstes Byteende während
TX. Zwischen TX und RX darf nur der genannte COMPA hinzukommen.

| Alter Timer1-Rest L | Leerlauf mit K = 145 | Warten mit K = 156 |
|---:|---:|---:|
| 618 | 1.274 | 1.285 |
| 611 | 1.267 | 1.278 |
| 584 | 1.240 | 1.251 |

Für den strengen Vergleich mit 1.280 reichen beim Warten höchstens
612 Takte Rest. Die [ausgeführte negative Flanke](wait_train.md)
liefert ein Beispiel für 611. Bei 618 müsste das dritte Byte für
diese Rechnung frühestens bei 1.286 enden. Eine verfehlte Schranke
belegt keinen Byteverlust. Weitere Auswahlen, eine erneute Freigabe
und die Vorgeschichte des E-Dienstes brauchen eigene Nachweise.

## Voraussetzungen im COMPA

Für alle Zeilen ist OCIE0A gesetzt. Die bei `0xd8f2` und `0xd8f4`
gelesenen Werte erfüllen `TIFR3 & TIMSK3 & 6 == 0`. Bei den
erreichten Prüfungen sind die E-Sperre, das Fehlerbyte der
Heizfreigabe und das Maschinenfehlerbyte null. Das sind zusätzliche
Bedingungen im COMPA, getrennt von den beiden Timer3-Tests im
Vordergrund. Es gelten die regulären Speicher- und Registerbedingungen
für die unveränderte Firmware.

| Name im Prüfer | Intervall I | Rest W | Weitere Bedingung | Takte |
|---|---:|---:|---|---:|
| `idle` | positiv | 0 | ausstehende E-Schritte P = 0 | 145 |
| `wait` | positiv | 1 bis 254 | beliebige Richtung und Schrittbilanz | 156 |
| `zeroUnknown` | 0 | beliebig | Richtung unbekannt | 133 |
| `zeroWaiting` | 0 | positiv | Richtung bekannt | 149 |
| `zeroArmed` | 0 | 0 | Richtung bekannt | 152 |

I ist `stepInterval_` ab SRAM `0x0a3a`, W ist `cooldownRemaining_`
ab `0x0a3e`. Das Richtungsbyte bei `0x0a42` enthält −1, 0 oder +1.
P ist das vorzeichenbehaftete Wort `pendingSteps_` ab `0x0a35`.
Bei einer getrennten Bilanz q = P − Lead verlangt Leerlauf also
q + Lead = 0. Die Richtung spielt dabei keine Rolle.

* Bei `idle` führt der Test bei `0xda22` zum Abschalten von OCIE0A.
* Bei `wait` wird P gar nicht gelesen. Der Zweig bei `0xd96e` führt
  direkt zu `0xd978`. Der Rest sinkt auf null. Der Dienst schreibt
  die Zählerprobe plus W + 1 modulo 256 nach OCR0A und quittiert
  OCF0A. Für die [autonome E-Uhr](../advance/interval.md) bei I = 36
  sind nur W = 36 und 40 als positive Reste angesetzt.
* Die drei Zeilen mit I = 0 sind getrennte Kontrollfälle. Sie führen
  zum Rücksetzen der Uhr und Abschalten von OCIE0A. Sie sind bei
  festem Intervall 36 ausgeschlossen. Ihre Erreichbarkeit mit
  gesetztem OCIE0A wird nicht behauptet.

## Nachprüfung

[wait_eprice.py](wait_eprice.py) verwendet die gebundenen
[Eingaben](wait_tx.md) von `wait_tx.inputs`. `check(root,archive)`
prüft zusätzlich die beiden Quellen für den E-Dienst. Für jeden
Zweig zählt der Prüfer die Befehle im verknüpften Vektor 21 und
vergleicht alle erreichten PCs und Einzelzeiten mit dem AVR-Interpreter.
Die 141 vorbereiteten Ausführungen prüfen auch die Timerfreigabe,
die Restzeit und das Ausbleiben von E-Pulsen. Der ältere Interpreter
setzt sieben Takte vor dem Vektorsprung an. Der Vergleich zieht
einmalig die zwei Takte gemäß [Eintrittsrechnung](timer.md) ab.

Sechs Gegenproben betreffen Rest 255, einen echten E-Schritt mit
231 Takten, die E-Sperre, den Heizfehler, den Maschinenfehler und
eine abgelaufene Heizfreigabe. Die [Einzeltests](wait_eprice_test.py)
prüfen die Auswahlbedingungen und den Grenzfall L = 613. Ein
unbekannter Schutzstatus liefert keine verkürzte Zeit.
`conditional=True`, `runHistory=False`, `releaseProof=False`.
