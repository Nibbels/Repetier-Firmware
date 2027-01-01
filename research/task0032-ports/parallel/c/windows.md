# H2 · Nachschub bis zur letzten XY-Flanke

**Im gepufferten V1-Modell endet für alle 209 G1 der nächste G1 oder
M400 spätestens 6.688 Takte vor der letzten Flanke des laufenden XY-Zugs.**
Bei einem Z-Wechsel dient die letzte XY-Flanke davor als Bezugspunkt.
Bei N57 ist selbst N59 hinter M105 mindestens 40.732 Takte früher auf
dem Draht fertig. Die Zahlen begrenzen weder die Parserzeit noch die
letzte sichere Anschlussprüfung. Ein Halt trotz rechtzeitigem Byteende
verlangt weiter den Abgleich beider Planerprüfungen.

## Voraussetzungen für A und D

RF2000-X44 Solo, `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`,
Arduino #3000 und Native #1436. 16 MHz, 250 kBaud, 640 CPU-Takte je
Zeichen. Die [aufgezeichnete Reihenfolge](../../joint/solo_host_pty.md)
im [aufgeheizten Modell](../../joint/solo_heated.py) enthält M105 an
N58, N109, N160 und N211, N229 M400 als ASCII und zusätzlich N232 M140.
Für die 214 vollen Fünferfenster genügen höchstens 95 Byte. Nach den
ersten fünf Befehlen beginnt Paket j zum späteren Zeitpunkt von
Leitungsende und vollständigem LF von ACK(j−5) plus 640 Takten.
Keine andere Pause, Wiederholung, Störung, fremder Auftrag oder
zusätzlicher Kredit. Die 640 Takte sind eine Modellannahme. Die
Messung am virtuellen Serveranschluss gibt keine USB-Frist vor.
Die Rechnung mit sechs dauerhaften Krediten ist eine Gegenprobe.
Der tatsächlich beobachtete sechste Befehl nach längerem Warten ist
ein eigener Fall. Für die früheren V2-Pakete gelten andere Längen.

* Unveränderte vollständige Bewegungen mit 152,38 Schritten/mm,
  normale Queue, ein produktiver Schritt je Timer1, kein Abbruch oder
  verlorener Schritt. Bei vorgegebener kleinster Innenperiode von
  1.072 Takten (beide Wurzeln höchstens 14.939) und den
  [Timer1-Bedingungen](../../solo_booking_scope.md) vergehen innerhalb
  eines X-Zugs mindestens 383 + 1.072 + 27 = **1.482**, bei Y
  mindestens 388 + 1.072 + 25 = **1.485** Takte. Beide verwenden den
  kürzeren Weg ohne Voraussetzung an das E-Bit. Der Zeitanker liegt
  hinter der Motorbuchung. Eine Unterbrechung darin verlängert den
  Abstand bis zur nächsten Flanke. Keine Zeitgutschrift über eine
  Befehlsgrenze, für Z, Bremsung, Planung oder erste Aktivierung.
* Für D bleiben die [Voraussetzungen der TX-Bedienung](../../joint/wait_xdrain.md)
  einzuhalten. Insbesondere nur die dortigen Vektoren, Selbstsperre
  Timer1, keine Verschachtelung der übrigen Dienste, durchgängiger
  UART-Betrieb, E-Intervall 36 bis 40 mit höchstens einem kurzen alten
  Rest im Buchungsfenster, intaktes COMPB-Raster, ADC- und PWM-Zustand
  einschließlich der Kosten 850 und bei kurzem E-Rest 467 für einen
  der zwei B-Dienste. Keine frühere Empfangslücke durch Verlust.
  Zu belegen sind diese Annahmen im selben Ablauf wie die Bewegung.
  Insbesondere folgt die obere Energierate nicht allein aus F5880.
* Der [Bildprüfer](windows_link.py) prüft in allen drei Kontexten pro
  Achse jeweils 14 aufeinanderfolgende offene Auswahlen ab SBI
  `0x2d65e` bzw. `0x2d79e` bis einschließlich der Auswahl vor CLI
  `0x2d688` bzw. `0x2d7c8`. Die 22 eigenen Takte dazwischen verändern
  nur Ausgang, Register und den richtigen Motorzähler. Damit gilt
  dieselbe Rechnung für Y. Höchstens 13 andere Dienste können die
  Auswahlen belegen, die Zeitreserven im Zählargument betragen
  174 bzw. 89 Takte. Ist UDR anfangs frei und muss der Sender bis zum LF
  aktiv bleiben, gewinnt TX mindestens einmal. Der Abstand zur nächsten
  Buchung übersteigt 640 Takte selbst ab der letzten Auswahl. Auch ein
  bereits belegtes UDR erklärt höchstens eine Buchung.

## Vom Sendering zum nächsten Start

Beim Speichern von `tx_.head` für ACK n stehen einschließlich LF n
höchstens 63 Softwarebytes an. Der Empfänger hat damit n vollständig.
Der Kopf allein beweist noch keine TX-Freigabe. Die [Aufrufsperre](../../joint/wait_job_e.md)
gilt jedoch bis zur Rückkehr von `tryWriteSpan` einschließlich
`armTransmit`. Erst danach kann der Vordergrund die Bewegung n
einreihen, auch als Wiederholung. Bei ausgeschaltetem UDRIE0 aktiviert
der einzige Erzeuger den Sender, sofern noch Daten warten. Bei aktivem
UDRIE0 darf nur der nicht verschachtelbare TX-Dienst bei leerem Ring
abschalten. Ab der ersten X- oder Y-Buchung sind damit bis zur
Übergabe des gesuchten LF entweder die Senderauswahlen aktiv oder das
Zeichen ist bereits an die UART übergeben. Wurde es schon vor dem
ersten Schritt entnommen, bleiben höchstens zwei Zeichenzeiten bis zum
Leitungsende, auch bei inzwischen abgeschaltetem Sendeinterrupt.

Liegt LF i für i ≤ n noch im Ring, müssen dahinter alle ACKs von i+1
bis n stehen. Zieht man deren Länge von 63 ab, bleiben d Plätze bis
einschließlich LF i. Temperaturausgaben, `busy` und weitere Antworten
können das LF nicht überholen. Bei d > 0 genügt die vollständige
Buchung w = d + 1 für den UDR-Zugriff, eine Buchung entfällt auf ein
anfangs belegtes UDR. Ein schon entnommenes LF erfüllt dieselbe
Obergrenze. Bei d ≤ 0 ist LF i zuvor entnommen.

Bei L Schritten mit Innenabstand g bleiben ab der ersten Flanke
(L−1)·g Takte bis zur letzten. Ab Buchung w < L verwendet der
[Prüfer](windows.py) nur (L−w)·g − 22. Auch bei einer erst vor CLI
gewonnenen Auswahl beginnt der Anker nach der Übergabe. Die letzte
Buchung selbst zählt nie als Sendegelegenheit. Vom verbleibenden
Abstand gehen höchstens 2·640 für die Hardware und 640 für die
Modellreaktion ab. Für jedes neue Paket gilt der kleinere Rest aus
dieser Freigabe und dem Ende des Vorgängers, dann geht die Paketdauer
ab. Nur ein positiver Rest zählt.

| Gültig für jeden Zug | X, 97 Züge | Y, 97 Züge |
|---|---:|---:|
| Mindestens so viele folgende Pakete vor letzter Flanke | 5 | 3 |
| Kleinste Reserve für diese Paketanzahl | 984 (N19 bis N24) | 188 (N21 bis N24) |
| Kleinste Reserve bis zum nächsten XY oder M400 | 40.732 (N57 bis N59) | 6.688 (N108 bis N111) |
| Dieselbe Rechnung mit sechs dauerhaften Krediten | 51.106 | 18.568 |

Beim 62-Schritte-Y von N108 folgen N109 M105, N110 Z und N111 X.
Für N111 gilt i = 106, d = 63 − 2·8 = 47 und w = 48. Es bleiben
14·1.485 − 22 − 3·640 − 19·640 = 6.688 Takte. Bei 6.688 zusätzlichen
Takten Reaktion reicht diese Rechnung nur bis zum Gleichstand.
Die Grenze beschreibt keine beobachtete Verspätung. Eine ausdrückliche
Sendepause vor N58 fällt außerhalb des regelmäßigen Modells.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions. Das Python-Modul
`parallel.c.windows` berechnet die Fenster. `parallel.c.windows_test`
prüft sie per unittest mit einer unabhängigen Rechnung in absoluten
Terminen für jede Achslänge, Kreditbreite und Ringbelegung sowie mit
Grenzgleichheit und ungedecktem vierten Paket. `parallel.c.windows_link`
erhält mit NetworkX 3.4.2 das Quellverzeichnis von c48c392c und die
Original-ZIPs #3000 und #1436 in dieser Reihenfolge. Die
[verwendeten Vektor- und Timerannahmen](../../joint/wait_xdrain.md)
sind eigene Voraussetzungen. Kein allgemeiner Nachweis der Interrupt-
oder Hostlatenz. `releaseProof=False`.
