# Solo X44 · ADC bei leerer Queue nach dem letzten G1

**Im anschließenden Leerlauf bleiben bis zur nächsten ADC-Abfrage mindestens 15 CPU-Takte.** Das gilt auch dann, wenn M400 einen letzten Gegenschritt freigibt. Die Z-Korrektur darf weiterlaufen und `stepperWait` darf positiv sein. Zusammen mit der [Fahrt](solo_adc_phase_free.md) und der [Übergabe am letzten G1](solo_adc_rearm.md) bleibt die kleinste Reserve bei 10 Takten.

## Wann die Rechnung gilt

Die Bedingungen für den [regulären warmen Betrieb](solo_adc_rearm.md) gelten weiter, insbesondere 64 abgeschlossene warme B-Dienste als Vorlauf, das laufende Timer0-Raster, E-Intervall 36, freie Tasten und die dort abgegrenzten Betriebsarten. Der ADC-Probenzähler darf beliebig stehen. Die Queue bleibt jetzt leer, der aktive Zeiger und der E-Vorhalt sind null. Der offene E-Saldo darf von null verschieden sein. Kein anderer Befehl übernimmt die Bewegung oder die E-Ausgabe. Wenn der Vordergrund COMPA freigibt, geschieht das über den dort geprüften Aufruf `0xa046`.

Diese Bedingungen folgen beim stationären Abschluss eines einzelnen verbliebenen G1 ohne Nachschub aus zwei Schritten.

1. `finishQueuedSegment` ruft bei `0x2d0a2` die Advance-Aktualisierung mit Geschwindigkeit null auf. Bei aktivem Advance, freigegebener E-Ausgabe und ohne Fehler ist jeder Teil des Produkts bei `0x3bc44` null. Der Sprung bei `0x312f0` überspringt die Rundung. Damit setzt `0x31314` den Vorhalt auf null oder belässt ihn dort. Bei abgeschaltetem Advance wird wie beim normalen Start ohne Vorhalt vorausgesetzt, dass kein Vorhalt aus einem früheren Modus übernommen wurde.
2. Der Aufruf bei `0x2d0aa` übergibt das Queue-Kennzeichen eins. Über `0x2c97c` und `0x2ca4e` erreicht er `retireFront`. Unter CLI löscht die Routine bei `0x28472` und `0x28476` den aktiven Zeiger und verringert bei `0x28480` den Zähler von eins auf null. Für diesen letzten Timer1 gilt noch die [Übergaberechnung](solo_adc_rearm.md). Erst für die folgenden Timer1-Dienste gilt die Leerlaufzeile.

Der Nachweis setzt die bisherigen [Zugriffs- und Besitzbedingungen](solo_m400_ownership.md) voraus. Ein leerer Queue-Zähler allein belegt keinen dieser Übergänge.

## Alter und neuer Timer1

Ein **neuer Timer1** kommt innerhalb von 206 Takten zu seinen ersten drei Öffnungen. Das umfasst auch die positive Restzeit. Der [Prüfer](solo_adc_idle.py) kontrolliert 121 Zustände des Eintritts und die folgende Öffnungsfolge auf Schreibzugriffe. Vor der Auswahl eines wartenden B kommt der neue Timer1 bei höchstens zwei A nicht bis zur Leerlaufentscheidung.

Für einen **bereits geöffneten Timer1** führt der leere Queue-Test bei `0xebf0` nach `0xebf4`. Der Nullzeiger bestimmt die Zweige bei `0xebea`, `0x30e80` und bei beiden Aufrufen von `cmpBetweenSlotsAllowed` mit Test `0x30f26`. `onIdleTick` darf die Wartezeit des Extruders herunterzählen. Prüft es den Vorhalt, überspringt `0xed04` bei null den einzigen Aufruf, der COMPA neu freigeben könnte. Unter den verbleibenden 1.643 Zuständen gibt es keinen Schreibzugriff auf TIMSK0, E-Saldo, Vorhalt, Richtung oder verbleibende E-Wartezeit.

Der Prüfer zählt ab jedem Anschnitt den laufenden oder fortgesetzten Befehl und die gesperrten Abschnitte vollständig. Bis zur nächsten garantierten Auswahl oder bis RETI kann höchstens ein autonomes A eine weitere Öffnung belegen.

| Rückweg im alten Timer1 | Ohne weitere verdrängte Öffnung | Mit einer |
|---|---:|---:|
| Timer1 bleibt aktiv | 661 | 662 |
| Timer1 erreicht RETI | 675 | 676 |

## Zwei COMPA während der Wartezeit von COMPB

Nach der [Aufruferprüfung](solo_adc_rearm.md) ist nur eine neue Freigabe möglich. Bei zwei A muss das erste vor dieser Freigabe OCIE0A gelöscht haben. Die Abschaltung bei `0xd9de` verlangt eine Sperre, einen Fehler oder Intervall null. Diese Zustände verhindern auch den Neustart. Insbesondere bleibt ein Heizfehler bei `0x0809` bis zum Test bei `0x2edd6` gesetzt. Damit entfällt auch der 111 Takte lange Überhang von Vektor 32. Für die übrigen Überhänge genügen 90 Takte.

Es bleibt der erste A-Dienst mit Abschaltung bei `0xdaf8`. Alle 92 Befehlsadressen dieses Teilgraphen ergeben höchstens 170 Takte einschließlich Eintritt und RETI. Der Test bei `0xd95e` verlangt eine abgelaufene Wartezeit. Ist der Saldo null, kann `drain` bei Vorhalt null keinen Neustart auslösen. Andernfalls muss die Richtung bei `0xda34` vom Vorzeichen des Saldos abweichen. Diese Werte bleiben bis zum zweiten A gleich. Der Prüfer kontrolliert dafür auch die maskierten Aufrufe im Vordergrund. Auf dem Weg mit zwei A schreibt von 229 beteiligten Adressen nur `0x2ee72` einen der geprüften Werte, nämlich die Freigabe in TIMSK0. Der zweite A-Dienst kann daher keinen Puls bei `0xda44` ausgeben. Selbst mit Heizfehler genügen [202 Takte](solo_adc_phase_free.md).

Bei Vorhalt null kostet `setLeadSteps(0)` 14 Takte. Ist zusätzlich die Wartezeit null, führt `0x2ee36` unmittelbar nach `0x2ee68`. Dafür sinkt der Preis von `drain` von 171 auf 148. Wie bei der Übergabe bekommt jede Seite des Aufrufs unabhängig vier offene Vordergrundbefehle. Es ergeben sich 149 + 188 = 337 Takte oder beim A-Paar 149 + 165 = 314.

## Frist ab B-Flag

| Fall | Auswahl B spätestens | B höchstens | Ende B spätestens |
|---|---:|---:|---:|
| Alter Timer1 bleibt aktiv | 988 | 850 | 1.838 |
| Kein alter Timer1, keine Freigabe | 1.538 | 850 | 2.388 |
| Kein alter Timer1, Freigabe | 1.293 | 850 | 2.143 |
| Alter Timer1 kehrt zurück, keine Freigabe, B ohne Timer3-Synchronisierung | 1.765 | 710 | 2.475 |
| Ebenso, B mit Synchronisierung | 1.664 | 850 | 2.514 |
| Alter Timer1 kehrt zurück, Freigabe, höchstens ein A | 1.545 | 850 | 2.395 |
| Alter Timer1 kehrt zurück, Freigabe, zwei A | 1.658 | 850 | 2.508 |

Ohne Freigabe bleiben die [Vordergrundpreise](solo_adc_wrap.md) 557 und 456 für alle 84.515 Rückkehradressen erhalten. Bei Rückkehr des alten Timer1 kommen 676 + 326 + 206 hinzu. Bei zwei A ergibt sich stattdessen 676 + 90 + 170 + 202 + 206 + 314 = 1.658. Selbst 1.765 + 236 bleibt unter dem autonomen Mindestabstand 2.470. Bis zum ersten denkbaren Verstoß gegen die Wartegrenze kann daher kein weiteres autonomes A eintreten. Die kleinste Reserve beträgt 4.096 + 153 + 72 − 1.792 − 2.514 = 15.

Nach den bisherigen ADC-Prüfungen mit denselben zwei Argumenten wie [solo_adc_rearm.py](solo_adc_rearm.py) ausführen. Der Prüfer wiederholt die Übergabeprüfung. Die Zeit bis zur Bestätigung des gesamten M400, eine UART-Garantie sowie Fehler- und Moduswechsel bleiben gesonderte Fragen. `releaseProof=False`.
