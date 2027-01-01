# Task0032 · Repetier-Server 1.4.18 am simulierten Drucker

## RF2000-X44 mit einem Hotend am 31.12.2026

**Ergebnis für das Testprofil.** Repetier-Server 1.4.18 wartet
auf Quittungen, wenn sein Fenster erschöpft ist. Die Firmware
kann bei belegten Befehlsplätzen mit der nächsten Annahme auch
die nächste Quittung zurückhalten. Noch offene Zeilen brauchen
weiterhin Platz. Eine zusätzliche Rückmeldung über die Zahl der
freien Bewegungsplätze ist für diese Abläufe entbehrlich.

Im [ersten vollständigen Durchlauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52994522534/job/164085186262)
und in der [Wiederholung mit den frühen Antworten aus #2995](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52995167975/job/164087385229)
sah der Linux-Server die RF2000-Solo-Kennung am virtuellen
Anschluss. Er übertrug jeweils alle 209 G1 der 16 Schichten
als Binary V1 mit insgesamt 3.903 Byte. Das Verbindungsskript
enthielt die Kontur. Vier M105 wurden währenddessen eingefügt.
M400 kam als nummeriertes ASCII. Der [Messaufbau](https://github.com/Nibbels/Repetier-Firmware/blob/2054cef8386cb0219b5964b617736eb7f7011904/research/task0032-ports/joint/solo_host_pty.md)
nutzte das mitgelieferte Projektprofil mit 127 Byte Puffer.

* Ohne Quittung für N48 blieb mit Ping-Pong ein Befehl offen.
  Bei deaktiviertem Ping-Pong und Parallelgrenze 0 oder 6 waren
  es hier fünf Befehle mit 95 Byte. In den je 120 ms vor und nach
  `busy: processing` wuchs das Fenster nicht. Aus diesem Versuch
  folgt keine allgemeine Grenze von fünf Befehlen.
* Die Gegenstelle forderte nach gemeldetem Prüfsummenfehler N48
  erneut an. Nach 64 Nullbytes lieferte der Server N48 bis N52
  bytegleich. Die erste vollständige Wiederholungszeile kam
  17,160 bzw. 17,262 ms nach Beginn der Anforderung an.
* Im [separaten AVR-Verbindungsversuch](https://github.com/Nibbels/Repetier-Firmware/blob/3a7574145e568bc1bc9062b3f26ddd0295e55cd0/research/task0032-ports/joint/solo_host_start.md)
  quittierte #2995 alle 18 Startbefehle. Die zwei frühen M105
  blieben ohne Temperaturzeile. N6 M355 ohne S **schaltet das
  Licht an X43 um**. Beim späteren Verbindungsversuch am Gerät
  das Licht vor und nach der Verbindung beobachten. Das Verhalten
  der Firmware blieb unverändert. Ohne Referenzfahrt bleibt die
  Bewegung im Modell gesperrt.

### Was ok, busy und wait beim Wiederanlauf bewirken

Ein nummeriertes `ok` quittiert bei regulären G1 die Annahme durch
den Befehlspuffer. Die Bewegung kann noch ausstehen. Ein
[G1 am Kopf der FIFO](../../Repetier/Commands.cpp) bleibt dort
bis zur Rückkehr aus der Ausführung, also auch beim
[Warten auf einen Bewegungsplatz](../../Repetier/Motion.cpp).
Bei voller FIFO hält der [Empfänger](../../Repetier/GCodeInput.cpp)
weitere reguläre Annahmen zurück und kann `busy: processing` melden.
Im normalen Empfangspfad setzt `wait` über eine Sekunde Ruhe,
keine wartende Quittung, leeren Softwareempfang und leere
Befehls-FIFO voraus. Die Bewegungsqueue kann dabei noch belegt sein.

Am 01.01.2027 lief [Repetier-Server 1.4.18 erneut am virtuellen Anschluss](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53128846559/job/164520533550).
Bei länger zurückgehaltenen Antworten ergänzte der Server ohne
Ping-Pong bei Parallelgrenze 0 die fünf G1 um M105. Damit waren
**sechs Befehle mit 102 Byte** offen. Drei `busy: processing` im
Abstand von je 1,10 s brachten keinen neuen Befehl. In beiden
[Betriebsarten mit fehlenden Antworten](https://github.com/Nibbels/Repetier-Firmware/blob/8918e507a9bf82530494b71e6682eff3e39b6a25/research/task0032-ports/joint/solo_host_pty.md#was-nach-fehlenden-antworten-passiert)
sendete er nach dem zweiten `wait` wieder. Eine feste Anzahl ist
daraus nicht ableitbar.

| Gepufferter Versuch | Nach dem zweiten wait | Ergebnis |
|---|---|---|
| N48 bis N53 empfangen, Antworten verloren | 86 Byte ab N54 | Die nächste Nummer passt. |
| N48 bis N53 fehlen dem Drucker | 98 Byte ab N54 | Auf `Resend:48` und das unnummerierte `ok` konnte der Server N48 bis N59 bytegleich wiederholen. |

Nach den 64 Nullbytes kam zunächst nur N48. Weitere 120 ms ohne
Quittung brachten keine zweite Zeile. Die 200 Byte der zwölf
Originale wurden in mehreren Schritten erneut übertragen.

Die [zwei getrennten AVR-Fahrten auf Arduino #3000](https://github.com/Nibbels/Repetier-Firmware/blob/b6981084a948d17048b49cc4fbddb12b29f57c7f/research/task0032-ports/joint/solo_window.md)
spielen diese gepufferten Fälle mit 40 µs Modellreaktion auf das
zweite `wait` nach. Die echte Firmware sendet die Nachforderung
nur bei fehlenden Nummern. Ihre Antwort endet schon 33.688 Takte
vor dem Ende der verworfenen 98 Byte. Die Synchronisation startet
im Modell 17 ms ab Ende des unnummerierten `ok`. Der Versuch deckt
damit auch die noch unterwegs befindlichen Bytes dieser Folge ab.
Der PTY selbst hatte die Nachforderung erst nach der ganzen Folge
gesendet. Die Zeitwerte sind keine gemessenen USB-Fristen.

### Wenn beide Sendefolgen zusammen ankommen

Der [Empfängerquelltest](https://github.com/Nibbels/Repetier-Firmware/blob/91bdf3a2f9bea079235cbc0295999eae77b9e931/research/task0032-ports/joint/solo_window_ring.md)
am Stand `abebf1fd` stellt beide Folgen vor dem ersten Lesen zu.
Bei intakter Reihenfolge werden N48 bis N59 genau einmal angenommen.
Die 200 Byte passen mit 55 Byte Reserve in den [Softwarepuffer](../../Repetier/UsbSerial.h).
Zwei gewöhnliche Sendefolgen zu höchstens 127 Byte würden bei
anfangs leerem Ring ebenfalls passen. Die Reserve ist kein zusätzlicher
Sendekredit.

Fehlt die erste Folge, braucht die Firmware die sieben Byte von N54,
um die Lücke zu erkennen. Höchstens 91 Restbytes der zweiten Folge
können nach Wiederöffnung des Rings eintreffen. Alle 92 möglichen
Restlängen wurden vor den 64 Nullbytes und N48 geprüft. Der höchste
Füllstand beträgt 174 Byte. Zwei Empfangsbesuche mit dem bestehenden
Limit von 127 Bytes genügten bis zur Annahme der Wiederholung.
Die Prüfung verwendet den Firmwarequelltext mit Testuhr. Sie begrenzt
keine Interruptlatenz.

Im [zugehörigen AVR-Lauf](https://github.com/Nibbels/Repetier-Firmware/blob/69a0be95943fc2b0d9e592fbd7841ddc62770be0/research/task0032-ports/joint/solo_restart_six.md)
sind bei Veröffentlichung der Nachforderung noch 70 Eingangsbytes
unterwegs. Bei jedem der 18 Sendeinterrupts liegen mindestens 160
Takte bis zum nächsten Byteende. Bis zum ersten neuen G1 ist die
Z-Korrektur ausgeglichen und der letzte E-Dienst vor dem ersten
Startbit beendet. In beiden Wiederanläufen beginnt in diesem
Abschnitt keine neue Temperaturregelung.

### Ausführung der drei Befehlsfolgen auf #2995

Die [AVR-Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/de42bd6eb2abc4232cf2fac324de171d53304227/research/task0032-ports/joint/solo_host_check.md)
verwendet den Vorlauf mit Referenzfahrt und Hotend sowie die drei
unterschiedlichen Befehlsfolgen ab N15 aus dem ersten vollständigen
Serverlauf. Der virtuelle Sender reagiert nach 40 µs auf ein
nummeriertes `ok`. Im Fehlerlauf kippt ein Bit der Fletcher-Summe
von N48. Erst auf die tatsächliche Nachforderung des AVR-Programms
folgt nach 17 ms Modellpause die Wiederholung. Der echte Server
und das AVR-Modell liefen getrennt.

In allen drei Fahrten erreichte die Queue 40 Zeilen und blieb bis
zur letzten Entnahme belegt. Von N15 bis N231 kamen jeweils 217
nummerierte Quittungen in Reihenfolge, darunter alle vier M105
mit insgesamt drei Temperaturzeilen. Bei 12.066 gelesenen Bytes
über alle Fahrten gab es keinen Verlust. Alle 192 Ecken und die
drei E-Endbilanzen stimmen. Die XY-Mittelwerte mit Schichtwechseln
liegen zwischen 16,8279 und 16,8295 mm/s. Das konkrete Pi-Profil,
Druckaufträge aus der Warteschlange des Servers und die USB-Strecke
bleiben offen. Die [Prioritäten für Solo](Task0032-abschluss.md#repetier-server-und-empfang)
sehen keine Mindestdatenrate vor.

## Früherer Versuch mit RF2000v2-Kennung aus #2935

Die drei [Hostprüfungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905193408) bestanden. [Messungen mit dem AVR-Druckkern](#durchsatz-auf-den-vier-avr-bildern) folgen unten. Der echte Linux-Server lief ohne externes Netz, reale Geräte oder Nutzerprofil. Sein Gegenstück war ein virtueller serieller Anschluss (PTY) mit modellierten Firmwareantworten und der RF2000v2-Kennung aus #2935. Die beobachteten Fehlerfenster wurden separat mit den Empfangsquellen aus [6c5ca6c2](https://github.com/Nibbels/Repetier-Firmware/commit/6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880) geprüft. Jeweils 64 Nullbytes gingen der bytegleichen Wiederholung voraus. Die Zeiten reichen von der Resend-Anforderung bis zur ersten vollständigen Wiederholungszeile.

| Versuch | Beobachtung | Dauer |
|---|---|---:|
| [Ein offener Befehl](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905193408/job/153802933959) | N5 M221 nach N4 M220. Je 120 ms ohne zusätzliche Bytes vor der Anfrage und vor dem regulären ACK. Erst danach kam N6. | 14,050 ms |
| G1 mit falscher Prüfsumme beim Verbindungsaufbau | N47 wiederholt, 4.947 angebotene und 4.864 eindeutig quittierte Bytes | 13,976 ms |
| [Fehlender G1 nach Verbindungsaufbau](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905193408/job/153802933595) | N48 am Gegenstück vollständig verworfen. Alle fünf offenen Zeilen N48 bis N52 in gleicher Reihenfolge wiederholt. 5.023 angebotene und 4.864 eindeutig quittierte Bytes. | 17,134 ms |
| [Überlauf des 16-Bit-Zählers](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905193408/job/153802934170) | Anfrage 65536, Antwort und ACK mit N0 | 14,062 ms |
| Erneute Verwendung von N15 | Der Server lieferte das aktuelle X0,5 statt des früheren X0,25. | 14,221 ms |

Beim Verbindungsaufbau standen die 256 G1 vor der IP-Anzeige im temporären Verbindungsprofil. Sie belegten N15 bis N270. Beim [vollständigen Wegfall von N47 in dieser Phase](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49903666669) erschien bis 750 ms nach dem ersten `wait` kein Nachfolger. Ohne ihn konnte der Empfänger keine Sequenzlücke erkennen.

Im Ereignisskript nach dem Verbindungsaufbau entfiel die IP-Anzeige. Ping-Pong war aus, höchstens sechs parallele Befehle und 127 Byte Kredit waren konfiguriert. Auf N15 M114 folgten N16 bis N271. Der Quelltest stellte die 64 Nullbytes und alle 95 wiederholten Bytes auch gemeinsam in den 255-Byte-Ring. Jede Zeile wurde genau einmal angenommen und zum Dispatch übergeben. Ein zusätzliches Duplikat wurde übersprungen.

**Grenze der Frischeprüfung.** Der Server lieferte im Zählerlauf 65.533 G1 und fünf eingestreute M105. In einer getrennten Gegenprobe erhielt der Empfänger absichtlich die alte, gültige N15 mit X0,25. Er nahm sie an. Im realen Serverlauf wurde diese alte Zeile nie gesendet. Eine passende Nummer und Prüfsumme können die Aktualität der Antwort daher nicht garantieren.

Die G1 kamen als Binary V1 mit 19 Byte je Zeile, M355, M360 und M539 als nummeriertes ASCII. Der nominelle Bedarf für 0,25 mm bei 60 mm/s mit 1/64 mm E beträgt 4.560 B/s. Für 0,0625 mm bei 75 mm/s mit 1/256 mm E sind es 22.800 B/s. Am virtuellen Anschluss gilt keine physische Begrenzung auf 250.000 Baud. Konkurrierende manuelle Befehle, USB-Puffer und Hardwareabnahme bleiben offen. FE, DOR, UPE und Ringverlust bleiben terminal.

[Reproduktion](https://github.com/Nibbels/Repetier-Firmware/blob/6f314737099d686e5d90033d2a92c1067188949a/.github/workflows/task0032-server-probe.yml) mit der [freien Debian-amd64-Version](https://www.repetier-server.com/download-repetier-server/). SHA-256 des Pakets `3fd242c33ca5a79b2b0f13f531f549806d0b976ff3cc9d4d9b39ea8d714cfb88`, der unveränderten Serverdatei `2e0f5e39e2c2982f75a4c28bb3d8bd2c2dd86c8b63771e24490f3d4aa9649950`.

## Durchsatz auf den vier AVR-Bildern

Für jede Kombination aus Board und Fenster wurden 48 Befehle mit je 19 Byte in das warme AVR-Modell eingespielt. Die SHA-256-Prüfung umfasst jeweils den gesamten G1-Datenstrom mit N15 bis N270 sowie den gewählten Ausschnitt. Die Prüfsummen stimmen mit dem [Verbindungsprofil](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905193408/job/153802933959) überein. Das Ereignisskript mit N16 als erster G1 ist ein anderer Versuch.

| Fenster | Zeilen | ΔX und ΔE in mm nach dem Einstieg | F in mm/min | Bedarf in B/s |
|---|---|---|---:|---:|
| Einstieg | 15–62 | 0,25 und 1/64 | 3.600 | 4.560 |
| Folge | 54–101 | 0,25 und 1/64 | 3.600 | 4.560 |
| Kurz | 166–213 | 0,0625 und 1/256 | 4.500 | 22.800 |

Bei 250.000 Baud 8N1 dauert ein Zeichen 640 CPU-Takte. Der simulierte Host beginnt frühestens nach 19 × 800 Takten einen neuen Befehl, sofern der Kredit reicht. Für die ACK-Rückmeldung sind 640 Takte angesetzt. Bei 127 Byte Kredit blieben bis zu sechs Zeilen bzw. 114 Byte offen. Drei vorbereitete X-Fahrten, eine definierte Binärsitzung, die Anfangskoordinaten, ein leerer E-Bruchrest und der Kalibrierzustand gehören zur Vorgeschichte. Messbeginn ist das erste Startbit. Im Einstieg kehrt die erste X-Fahrt die Richtung um. Die übrigen Fenster beginnen am gerundeten Vorgängerpunkt. Jedes Fenster startet eigenständig. Heizung, nicht ebene erste Schicht, Display, DMS, Parser, Planung und Interrupts laufen auf dem verlinkten Code.

Die Raten verwenden jeweils 912 übertragene Bytes einschließlich Rahmung. ACK endet beim Empfang der letzten Quittung im Hostmodell, Dispatch bei Rückkehr des letzten Befehls. Beide Zeitpunkte können vor dem letzten Schritt liegen. Die X-Geschwindigkeit ist der Abstand zwischen erster und letzter steigender Flanke in den Zeilen 2 bis 48 des jeweiligen Fensters, geteilt durch deren Zeitspanne. Die Spalten G1 und IRQ weisen getrennte CPU-Takte bis zum letzten ACK aus. G1 umfasst aufgerufene Hilfen und eventuelle Wartearbeit im Befehl. IRQ umfasst auch verschachtelte Interrupts ohne Doppelzählung.

| Fenster | Board und Lauf | ACK B/s | Dispatch B/s | X mm/s | G1 | IRQ | Queue max. | RX-Reserve in Takten |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Einstieg | [RF1000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997035) | 3.082,54 | 2.852,50 | 33,368 | 1.608.050 | 2.616.862 | 40 | 491 |
| Einstieg | [RF2000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997695) | 3.033,00 | 2.847,19 | 33,292 | 1.620.556 | 2.655.479 | 40 | 495 |
| Einstieg | [RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997435) | 3.098,37 | 3.053,01 | 32,768 | 1.566.141 | 2.611.172 | 31 | 529 |
| Einstieg | [RF2000-X44](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997456) | 3.057,57 | 2.849,47 | 33,343 | 1.607.424 | 2.648.619 | 40 | 441 |
| Folge | [RF1000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997449) | 3.658,24 | 3.580,53 | 33,206 | 1.615.605 | 1.840.444 | 27 | 421 |
| Folge | [RF2000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997431) | 3.564,67 | 3.486,40 | 33,235 | 1.627.451 | 1.910.116 | 26 | 462 |
| Folge | [RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997604) | 3.690,69 | 3.611,12 | 33,326 | 1.576.604 | 1.824.737 | 19 | 452 |
| Folge | [RF2000-X44](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997341) | 3.623,07 | 3.543,48 | 33,187 | 1.614.878 | 1.874.649 | 27 | 562 |
| Kurz | [RF1000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997320) | 4.726,17 | 4.649,60 | 11,529 | 1.635.761 | 943.687 | 31 | 547 |
| Kurz | [RF2000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997781) | 4.713,86 | 4.640,43 | 11,437 | 1.622.984 | 952.825 | 31 | 571 |
| Kurz | [RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997365) | 4.718,84 | 4.642,97 | 11,437 | 1.620.747 | 951.712 | 30 | 506 |
| Kurz | [RF2000-X44](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302/job/153802997722) | 4.665,34 | 4.598,81 | 11,555 | 1.638.810 | 975.862 | 31 | 670 |

**Entscheidung zum Durchsatz.** 912 Byte bei 20.000 B/s lassen 45,6 ms bzw. 729.600 CPU-Takte für sämtliche Arbeiten. Schon der Anteil der G1-Aufrufe im kurzen Fenster beträgt 1.620.747 bis 1.638.810 Takte. Auch die Interrupts allein verbrauchen in diesen konkreten Abläufen mehr als das Budget. Eine größere Queue oder schnellere ACK-Rückmeldung allein löst diese beobachtete Last nicht. Bei 20.000 B/s wären auf dem Draht für die kurze Geometrie rechnerisch 65,79 mm/s möglich. Die angeforderten 75 mm/s verlangen 1.200 Befehle/s. Die physische Leitung mit maximal 25.000 B/s lässt das rechnerisch zu. Die gemessene Verarbeitung blieb unter der angebotenen Last. Auch beim Folgefenster bleibt die gemessene Rate unter dem Bedarf von 4.560 B/s.

Die [zwölf Prüfjobs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49905210302) bestätigen vollständigen Empfang, Quittung, Ausführung und Bewegungsabschluss im jeweiligen Fenster. Der E-Saldo erreicht im Betrag höchstens zwei und endet jeweils mit Vorlauf null und Saldo null. Bei RF2000 im Folgefenster ergaben beide Reihenfolgen eines gleichzeitigen TX-Abschlusses und Registerzugriffs dieselbe Ergebniszeile. Die kleinste RX-Reserve beträgt 421 Takte. Diese Werte betreffen die endlichen Abläufe. Sie belegen weder ein universelles Maximum noch eine Messung mit einem per USB laufend rückgekoppelten Server. Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/29416ab659e4785ecbf4eb5e7d0ae326757bf8a0/tools/task0032-v1-bridge.py) führt die Messung vollständig aus und hält `releaseProof=false`. Der Ausgang des 20-kB/s-Vergleichs ist kein Erfolgskriterium des Messjobs.

[Zurück zur Bewertung von Punkt 5](Task0032-point5.md)
