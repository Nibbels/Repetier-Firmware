# Solo X44 · Alle Rückkehradressen während fortgesetzter X-Fahrt

Für den [planaren ADC-Fall](solo_adc_grid.md) sind die 36 Restadressen in zwei Stufen prüfbar. Die Rechnung gilt ab B-Flag für dieselben Phasen und IRQ-Annahmen einschließlich keiner neuen E-Freigabe im Vordergrund. Der [Prüfer](solo_adc_queue.py) verwendet dieselben Argumente wie solo_adc_foreground.py und setzt dessen Prüfung und solo_adc_grid.py voraus.

1. Alle Zweigkosten werden auf den tatsächlichen Kanten berechnet, auch in den 60 komplett maskierten Aufrufen. Ein neuer regulärer Timer1 erreicht die drei Öffnungen in höchstens 378 Takten einschließlich 10 für den Eintritt und 4 für SEI und drei NOP. Der Vordergrund darf daher 398 Takte brauchen. **28 der 36 Adressen bleiben** ohne neue Annahmen offen.
2. Bleibt die Queue wie unten beschrieben aktiv, erreicht der neue Timer1 die Öffnungen in 206 Takten. Alle 84.515 Adressen bleiben im Graphen. Der teuerste Vordergrund ab Timer1-Rückkehr braucht 557 Takte bei 0xe438, unmittelbar davor 556 bei 0xe436. Alle übrigen bleiben bei höchstens 500. Damit genügen 111 + 681 + 236 + 557 + 206 + 724 = **2.515 Takte**, mit **14 Takten Reserve** bis zur nächsten ADC-Abfrage. Ohne alten Timer1 und ohne Rückkehr gelten die bisherigen kleineren Grenzen.

## Was fortgesetzte Fahrt hier voraussetzt

Beim neuen Timer1 werden ein Heizfehler bei 0xe604, ein gesetztes Fehlerbyte bei 0xe638, Stoppbremsung bei 0xe71c, Direktfahrt bei 0xe724 und Pause bei 0xe72e ausgeschlossen. Auch ein positiver Rest von stepperWait ist erlaubt.

Im Vordergrund zählen der fortgesetzte Befehl, ein weiterer offener Befehl nach A sowie alle dazwischen und danach gesperrten Abschnitte. Der Prüfer behält die Rückwege zu allen Aufrufern desselben Kontexts und alle EEPROM-Zuschläge. Die fünf Schreibstellen 0x116a0, 0x246e6, 0x246f2, 0x27830 und 0x3307e setzen den Fehlerzustand in Printer::printJob. Bis zu diesen Stellen wird jeder Präfix berücksichtigt. Auch der Aufruf finishPrintStop bleibt erhalten. Nur die Fortsetzung bei 0x27466 setzt eine positive Prüfung von stopBraking voraus und entfällt. Der Prüfer verwirft keine Rückkehradresse anhand ihres Funktionsnamens.

In checkHeaterLeases darf der Aufruf von failHeaterLease bei 0xdc16 nicht stattfinden. Pro gesperrtem heaterClockSnapshot gilt wie in [solo_short.py](solo_short.py) höchstens ein Aufruf der Synchronisierung bei 0xd13e, womit die Momentaufnahme höchstens 187 Takte braucht. Diese Bedingung ist separat zu sichern, etwa durch eine kurz zuvor erfolgte Prüfung und Quittierung von TOV3 vor dem betrachteten Abschnitt. Ein bereits beliebig lange gesetztes TOV3 und ein weiterer Überlauf während derselben Momentaufnahme sind dadurch ausgeschlossen.

Diese Bedingungen beschreiben die Fortsetzung einer Fahrt. Die bloße Existenz eines X-Schritts beweist sie nicht. Für Fehlerübergänge, nominale Z-Fahrten und eine allgemeine RX-Garantie bleibt der Nachweis offen. `releaseProof=False`.
