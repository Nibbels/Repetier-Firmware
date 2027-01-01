# Wenn der Host bereits geliefert hat

**Anschluss trotz laufendem G1 verpasst.** Im zweiten Versuch unten
lag N59 rechtzeitig für Aufruf und erste Prüfung vor. Erst während
der Berechnung ging die Möglichkeit verloren, die vorherige Fahrt
anzupassen. Damit ist dieser Halt von einem ausbleibenden Paket und
vom [späten N59](current.md#späte-sendung-während-der-letzten-bewegung)
zu unterscheiden. Beide Startzeiten enthalten eine zusätzliche
Sendepause. Sie belegen keine Häufigkeit im normalen Serverbetrieb.

## Zwei Nachbarn auf Arduino #3006

[Versuchsaufbau](current.md), Takte ab Reset. S ist das erste
Startbit von N58. Beide Antworten enthalten 66 Byte Temperaturstatus
und 18 Byte busy zwischen den nummerierten Quittungen.

| Ereignis | Anschluss | Neustart |
|---|---:|---:|
| S | 144.006.319 | 144.010.319 |
| N59 Drahtende | 144.022.959 | 144.026.959 |
| Letztes Byte im RX-Ring | 144.023.015 | 144.027.014 |
| In Befehls-FIFO | 144.074.280 | 144.078.451 |
| G1 aufgerufen | 144.077.137 | 144.081.234 |
| LF59 fertig | 144.083.351 | 144.087.945 |
| Erste Prüfung, Tiefe drei | 144.101.431 | 144.105.533 |
| Timer1 für N55 ausgewählt, I | 144.114.770 | 144.114.913 |
| Platz N55 entnommen | 144.115.967 | 144.116.110 |
| Zweite Prüfung | 144.111.017 | 144.120.519 |
| Resttiefe bei zweiter Prüfung | 3 | 2 |
| N59 als Bewegungsplatz veröffentlicht | 144.111.413 | 144.120.753 |
| Resttiefe nach Entnahme von N57 | 28 | 31 |
| Abstand der zwei X-Flanken | 4.873 | 49.900 |

Die S-Verschiebung beträgt 4.000 Takte oder 0,25 ms. I verschiebt
sich um 143 Takte mit. Der Fingerabdruck der Berechnung stimmt überein.
Beide Male werden 6.009 als möglicher Anschlusswert erreicht und
**8.989 Vordergrundtakte** zwischen beiden Lesungen verbraucht.
Im ersten Versuch liegen dazwischen nur 597 Takte COMPB. Ab zweiter
Lesung bleiben noch 3.420 Vordergrundtakte bis I. Die erfolgreiche
[zweite Prüfung](current_guard.md) beansprucht davon 19 Takte.

Im zweiten Versuch stehen bis I ab erster Lesung 9.380 Takte zur
Verfügung, darin 666 COMPB. Nach 8.714 eigenen Takten beginnt die
Entnahme. Bis zur zweiten Lesung sind noch 275 eigene Takte notwendig.
Im Abschnitt I bis zur zweiten Lesung vergehen 5.606 Takte.

| Verbraucher ab I | Takte ohne Doppelzählung |
|---|---:|
| Timer1 | 4.611 |
| COMPA | 376 |
| COMPB | 264 |
| Überlauf | 80 |
| Vordergrund | 275 |
| RX und TX | 0 |

N64 endet bei 144.100.745, N65 beginnt erst bei 144.134.579.
Bei beiden Lesungen und bei I sind N60–64 mit 95 Bytes im Ring,
die Empfangshardware und der TX-Ring sind leer. Kein UART-Interrupt
zwischen den beiden Lesungen. Die vorausgehende Statusausgabe
und die bis dahin verbrauchte Zeit bleiben Teil des Versuchs.
Aus diesem Befund ergibt sich weder eine alleinige Ursache bei M105
noch eine Aussage darüber, was ein anderer Dienstplan erreichen würde.

Die zweite Prüfung verwirft den Übergang. Der Neustart wird bei
145.998.420 ausgewählt. Bis zum nächsten Timer1-Vergleich liegen
ab dem zugehörigen Flag genau 47.339 Takte. Das ist der Anlauf aus
Ruhe. Die beiden X-Flanken liegen 3,11875 ms auseinander. Die
Bewegungsqueue ist zu keiner Zeit zwischen den beiden Flanken leer.
Der Abstand ist keine gemessene Materialpause. Die 275 sind keine
allgemeine Aufforderung, genau so viele Takte einzusparen.

## Wiederholung für A und D

[Prüfer](current_budget.py) als Teil von [current_check](current_check.py).
Die Kosten werden mit `solo_joint_cpu.partition` aus den verschachtelten
IRQ-Intervallen getrennt. Die Eingaben werden im [Ablauf](current.md)
definiert. SHA-256 der Einzelaufnahmen in Tabellenreihenfolge.

* `72208ea7491461b4fdc72be609eb06d558a0f295ba8873e6a7f055c79d39cd9f`
* `70894a410e9a21b9567624f2dd84940959fe68cac390c3bbf7428dc3ccaab0c8`

Die [optionale Ausgabe](current_events.py) mit `--detailed` liefert
pro S eine JSON-Zeile. Die Zahlen sind absolute Takte, außer den
ausdrücklich bezeichneten Dauern und Abständen. Die letzten Spalten
der Empfangszeiten enthalten eine leere Angabe, falls der Parser bis
zum Ende noch nicht gelesen hat.

| Feld unter events | Spalten je Zeile |
|---|---|
| credits | N, Ende Vorgänger, Kreditgeber, LF, Start, Ende, zusätzliche Pause |
| commands | N, Start, Ende, Annahme, ACK veröffentlicht, LF in UDR, LF fertig, Aufruf, Entnahme |
| rx | N, einbasierte Position, Byte, Ende, Auswahl, UDR, Ringkopf, RETI, Ringentnahme |
| tx | Byte, Veröffentlichung, Auswahl, unterbrochener PC, äußerer Vektor, UDR, Ringentnahme, RETI, Drahtende, Belegung vor Entnahme |
| cuts | Aufgezeichnete Zeitpunkte mit FIFO-Inhalten, Ringbytes in Lesereihenfolge, E-Saldo, Z, Timer0 und aktueller ADC-Nummer |

Die Detailausgabe umfasst N58 bis N64 auf RX, ab ok 58 durch ok 59
auf TX. `regulators` und `n57` enthalten zusätzlich die jeweiligen
lokalen Zeitfenster. `cuts` enthält den tatsächlichen PC des
Programmbildes, die kürzere Liste `plan.guards` verwendet für die
gemeinsame Entscheidungsprüfung die Ortsnummern der alten Prüfer.
