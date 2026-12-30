# X44 · Der E-Puls kommt vor der Rundung des Vorhalts

**Bei X1830, X1901 und X1993 bleibt der Vorhalt bei 22.**
Eine isolierte Ausführung von Timer1 ohne den fälligen COMPA
würde bei X1830 einen Vorhalt von 21 ergeben und den neuen
Grundschritt verrechnen. Die [Maschinenprüfung](wait_rxlevelx.py)
auf Arduino #2995 entscheidet die Reihenfolge anhand der
garantierten Interruptöffnungen.

## Warum der Saldo schon null ist

Aus Rate mal Advance-Faktor ergeben sich bei Division durch
65.536 in allen vier Fenstern 21 und ein positiver Rest. In
`ExtrusionOutput::trackLead` bleibt ein Bruchteil beim Absenken
als ganzer Schritt erhalten, wenn der Saldo bereits null oder
negativ ist. Die drei Grundbuchungen beginnen mit leerem Saldo
und abgeschaltetem COMPA. Sie aktivieren einen einzelnen Puls.
Ohne neue Buchung ist auch beim noch ausstehenden Sperrdienst
der Saldo null.

* Nach der TCNT0-Probe bei `0x2ee12` stehen Flag und Freigabe
  [innerhalb von 192 Takten](wait_rxcruisea.md) bereit. Der
  Prüfer verlangt zusätzlich sechs Takte für den Anschnitt.
* Jeder zugelassene Weg zur Interruptsperre bei `0x312c8` führt
  über die drei aufeinanderfolgenden Öffnungen bei
  `0x312c2/4/6`. Schon die erste liegt mindestens 212 eigene
  Befehle nach Ende der Probe, bei neuem OCR0A mindestens 226.
  Jeder Befehl benötigt mindestens einen Takt. Ein laufender
  anderer Dienst hält die eigene Timer1-Arbeit an. COMPA hat
  bei der nächsten Auswahl Vorrang. Sein RETI ist damit vor
  dem gesperrten Lesen des Saldos garantiert.
* Die Vergleichsfolge ab `0x312fe` liest den Saldo und erhöht
  den abgerundeten Wert um eins. Der alte Vorhalt bleibt erhalten.
  Bei `0x2ee86` entfällt eine weitere E-Buchung.

## Zeitfenster und Graphen

| RX | Aktive Linie | Geprüfte X | Periode | E-Grundschritt |
|---|---|---|---:|---|
| N73 | N30 | 1830–1837 | 1658 bis 1630 | 1830 |
| N74 | N32 | 1898–1904 | 1704 | 1901 |
| N75 | N33, N34 | 1945–1951 | 1704 | keiner |
| N76 | N35 | 1990–1996 | 1704 | 1993 |

Die [vier Ausgangszustände](wait_rxlatecut.md) und die
[veröffentlichten Einträge](wait_rxrasterz.md) legen Phase,
Restweg, Energien und Vorhalt fest. Die normale positive
G1-Bewegung ohne Eingriff, unveränderte Skalierung, freie
Endschalter und ausgeglichene Z-Korrektur bleiben vorausgesetzt.
Die Rechnung gilt in den einzelnen Fenstern. Sie belegt keine
unbeobachteten Zwischenzustände.

In N30 wächst die Energie je Schritt um 457.140. Der aktive
Höchstwert ist 10.142, der für den Austritt reservierte Wert
9.390². Diese Größen sind getrennt zu initialisieren. Die
Bremsgrenze bindet bis einschließlich X1837 noch nicht. In den
anderen drei Fenstern genügen 9.390 Schritte je Sekunde. Bei
X1951 erreicht die Nachfolgerprüfung das Ende der Queue.
Beide Wege über `0x30de4` bleiben zugelassen, einschließlich
der Rückkehr zum Platz null bei `0x30e50`.

Der Prüfstand übernimmt aus [FASTX](wait_rxfastx.md) beide
TOP-Wege und wertet die Rückkehr über `0xe8f8` nochmals separat
aus. Die neue Messung für die [Dreifachverdrängung](wait_rxleveltail.md)
liefert 107 eigene Resttakte auf dem kurzen Weg und ab der ersten
Öffnung nach der Freigabe bei gleichbleibender Rate höchstens 833.

## Wiederholung

348 Maschinenproben vergleichen jede Kante und deren Kosten
mit dem zugelassenen Graphen. Der [eingeschobene COMPA](wait_rxlead.md)
wird im isolierten Test am Ende des offenen Abschnitts ausgeführt.
Seine Laufzeit zählt separat. Eine Gegenprobe unterdrückt ihn und
erwartet die abweichende Vorhaltänderung. Die
[Tests](wait_rxlevelx_test.py) prüfen auch falsche Startwerte.

Eingaben sind Quellverzeichnis, Arduino-Archiv #2995, Firmwarequellen,
die drei Ergebniszeilen gemäß `PINS` sowie das Speicher- und
Registerpaar aus [JOINCUT](wait_rxjoincut.md) oder dessen sechs
Simulationseingaben. SHA-256 von `WAIT_RXLEVELX` mit LF
`3dee42ced43554066b4abe4de29a89a1467ee2907569b2ff697107c28cd6ded1`.
Keine Freigabe am Gerät.
