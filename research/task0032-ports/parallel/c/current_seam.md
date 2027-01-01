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

Die Detailausgabe umfasst N58 bis N64 auf RX, ab ok 58 durch ok 60
auf TX. `regulators` und `n57` enthalten zusätzlich die jeweiligen
lokalen Zeitfenster. `cuts` enthält den tatsächlichen PC des
Programmbildes, die kürzere Liste `plan.guards` verwendet für die
gemeinsame Entscheidungsprüfung die Ortsnummern der alten Prüfer.

## Gegenprobe mit zwei belegten Befehlsplätzen

Bei **S = 144.024.319** schiebt der Server N64 ohne Pause hinter
N63. Der Start liegt 65.280 Takte nach S. Die vorher beobachteten
84 Zwischenbytes fehlen zwischen ok 58 und ok 59 vollständig. Die
Statuszeilen werden diesmal hinter ok 59 und vor ok 60 gesendet.
SHA-256 `8c79cfd35a7c37b32a4e4f571a26fb16fcd4e3f2ea56bb6a9ca6c64119c6c42e`.

| Ereignis | Takte ab S |
|---|---:|
| Annahme M105 in den ersten Platz | 12.634 |
| Ende LF58 | 18.218 |
| Annahme N59 in den zweiten Platz | 24.923 |
| Veröffentlichung ok 59 | 25.986 |
| Aufruf von M105 | 27.856 |
| Ende LF59 | 30.519 |
| Entnahme von M105 | 55.560 |
| Ende N63 und Start N64 | 65.280 |
| Aufruf G1 N59 | 76.312 |
| Ende N64 | 77.440 |
| Ende LF60 | 88.759 |
| Auswahl I | 90.122 |
| Erste Prüfung mit Tiefe zwei | 107.089 |

Das ok steht vor dem Aufruf von M105 im TX-Ring. Sein LF endet
erst danach. Das ändert die **nächste** Sendefreigabe. Bereits
N65 benötigt ok 60. Die erste Prüfung wird trotz gelieferter und
aufgerufener Bewegung zu spät erreicht. Nach N57 liegen 31 Plätze vor.
Der Flankenabstand beträgt 48.924 Takte.

Von S bis zum G1-Aufruf wird in dieser Fahrt kein Regler betreten.
Die zusätzliche Freigabe ist bei anderen Eintrittszeiten zu
berücksichtigen. Insbesondere wäre die Annahme, alle Byteenden
seien mit N63 erschöpft, hier unzulässig. Der Prüfer fordert die
zweite Befehlsaufnahme vor M105 bei fehlenden Zwischenbytes und
prüft die vollständige Ausgabe bis zum LF von ok 60.

[Gebundener Kreditwechsel](credit_pre.md) bei der Befehlsaufnahme
von N60 mit 15 TX-Ringbytes. Sieben Enden von N64 stehen dort noch
aus. Mit denselben Zeiten für LF59 und Ende N63 und einem angenommenen
R nach 67 weiteren Zeichendauern erlauben 6.199 Takte zusätzliche
Sendepause vor N64 höchstens 16 Enden. Bei 6.200 sind 17 möglich.
