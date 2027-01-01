# Welche RX-Latenz den letzten alten Puls noch verschieben kann

**Wenn sich die Rückkehr vom letzten E-Puls durch das erste neue
Byte verschiebt, ist dieses spätestens 403 CPU-Takte nach seinem
Ende gelesen.** Bis zum nächsten Byteende bleiben nach RX-RETI
mindestens 188 Takte. Das gilt bei den [vier verschobenen
V1-Starts](before.md) ab −771 bezogen auf den ursprünglichen
Leerstand. Alle dortigen Betriebs- und Besitzbedingungen bleiben
bestehen. Der Fall einer unveränderten Pulszeit braucht keine
obere RX-Latenz für den Ausschluss des alten Pulses an `0xec26`.

## Alter Empfang und Host

* Bei [pause und aligned](../../joint/solo_focus_check.py) ergibt
  der vorgemerkte Start 124.379.000 plus Pause plus 640 abzüglich
  des [Abstands zum ersten neuen Byteende](../../joint/solo_restart_idle.md)
  jeweils 146.025.721 als ursprünglichen Leerstand. N57 ist schon
  bei 124.239.670 gelesen. Für N58 gilt daneben die [erste
  Leseschranke von 1.070](../../joint/solo_focus_admit.md) auch
  bei unverändertem Puls, sofern die dortigen Hostregeln gelten.
* In [ack und gap](../../joint/solo_window_check.py) endet der alte
  Empfang vor dem letzten nummerierten `ok` für N53 bzw. N47.
  Beide `wait` folgen unmittelbar aufeinander vor der nächsten
  Antwort. Schon das erste `wait` mit CR und LF dauert mindestens
  3.840 Takte ab der vorigen Antwort und endet vor dem Leerstand.
  Selbst mit den vollen alten [Lesealtern](../../joint/solo_window.md)
  von 752 bzw. 747 bleiben bis zum Leerstand über 3.000 Takte.
  Der vorgezogene Start von N54 ist hier hypothetisch. Der
  Modellsender wartet eigentlich auf das zweite `wait`.

## Erster Unterschied bis zur Empfangslücke

Bei unverändertem Vorlauf und freiem Empfänger wirkt das neue
Byte frühestens ab −131. Bis zur ersten anderen Auswahl bleibt
der alte Ablauf erhalten. Nur RX1 kann diese Auswahl auslösen.
Das zweite Byte endet frühestens bei −131 + 640 = **+509**.
Im Original gewinnt COMPA spätestens bei +240 und läuft ohne
Unterbrechung bis höchstens +471. Bei Gleichstand hat COMPA
Vorrang vor RX.
Um den Puls zu verschieben, muss RX1 **vor** der ursprünglichen
Auswahl gewinnen. Eine Verschiebung des Leerstands erfordert
die Auswahl spätestens an der Entnahme-CLI selbst.

| Was sich ändert | RX1 gewählt bis | UDR0 gelesen bis | Alter höchstens | RX-RETI bis | Lücke mindestens |
|---|---:|---:|---:|---:|---:|
| Leerstand | −25 | +8 | 139 | +57 | 452 |
| Pulszeit | +239 | +272 | 403 | +321 | 188 |

Die [Dienstkosten](../../joint/timer.md) betragen 33 bis zur
UDR0-Lesung und höchstens 82 bis RETI. Der Abstand zum zweiten
Byteende übersteigt in beiden Zeilen null. Ein etwaiger Rückstau
am späteren kritischen TX muss bei verschobener Pulszeit neu
entstehen. Die erste Lücke garantiert keinen rechtzeitigen
Empfang der Folgebytes. Bleibt der alte Puls unverändert, liefert
die Tabelle für sich keine Leseschranke. Auch ein sehr spät
gewähltes RX1 kann dann den schon beendeten Puls nicht verschieben.

## Nachprüfung

[Prüfer](before_more.py) ab `research/task0032-ports` mit
aktiven Assertions. Das Modul `parallel.d.before_more` liest die
unveränderte JSON-Zeile von `parallel.d.before` über Standardeingabe.
Es bindet die Eingabe und fünf Quellen aus
`da1be9862c0d32691a700fae8f18ca82482cea24` per SHA-256.
Keine erneute Fahrt. SHA-256 der sortierten Ausgabe mit LF
`35a1fe107c5ab404ea664c7d775939214e42b1596b38b347a633eddd24a02f5b`.
Die [drei Gegenprüfungen](before_more_test.py) prüfen alle
ganzzahligen Auswahlen in beiden Fenstern und die Gleichheit
am Ende des Dienstes.
