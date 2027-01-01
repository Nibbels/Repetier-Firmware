# Nachschub mit noch laufendem N57

## Ablauf und Wiederholung

[Modell](refill.py) ab Reset mit beiden Heizkanälen, ein Hotend,
konstante ADC-Eingänge, RF2000-X44. Es nutzt die [gebundenen Eingaben und
Peripherie](../../joint/solo_native_contours.md) der bisherigen sechs
Konturen. Keine nachgebaute Firmware, kein Gerät. [Transportprüfung](transport.py)
und [Gegenproben](transport_test.py) mit aktiven Assertions. Für die
Prüfung ist NetworkX 3.4.2 erforderlich. Die Rohspuren bleiben außerhalb
von Git. Aufruf jeweils ab `research/task0032-ports` als Python-Modul.

1. `parallel.c.refill` unter Linux mit PyPy 3.11 v7.3.20. Erstes Argument
   `arduino` oder `native`. Danach in dieser Reihenfolge der Quellbaum
   357988099d0d52480b8ea785bb44b8549069eb46, ZIP #2992, Bootloader-HEX,
   avr-objdump mit avr-nm und avr-objcopy daneben, ZIP #3000, ZIP #1436,
   ein neuer Ausgabeordner. Die beiden ersten Eingaben dienen dem
   vorbereiteten EEPROM. Programm c48c392c aus den Originalarchiven.
   Ohne weitere Argumente sind die beiden N58-Starttakte 146001721 und
   144000000 vorgegeben. Eigene Takte danach ersetzen die Vorgabe.
2. `parallel.c.transport` unter CPython 3.12 erhält die entstandenen
   Zahlen-Dateien als Argumente, beide Bauwege zusammen. Es verlangt bei
   gleichem Start identische SHA-256. Der optionale Schalter `--events`
   erhält einen separaten Zielordner. Die einzelnen Beobachtungen dort
   sind zur Weiterrechnung mit B und D bestimmt.
3. `parallel.c.windows_ack` erhält den Quellbaum c48c392c und dann die
   Zahlen-Dateien. Der zusätzliche Prüfer rekonstruiert Drahtpausen und
   Folgebytes an den ersten beiden neuen Quittungen.
4. [Gemeinsame Nachprüfung](handoff.py) als Modul `parallel.c.handoff`
   erhält die beiden getrennten Ausgabeordner, zuerst Arduino und
   dann Native. Der Prüfer fordert je Start bytegleiche Rohdaten und
   den festgelegten SHA-256, prüft die drei Zuordnungen von Draht,
   Planung und Wiederanlauf und vergleicht den E-Zähler an jeder
   XY-Flanke. Er gibt die beiden ersten Übergänge samt RX-/TX-Lagen,
   die 176 Anschlussentscheidungen je Fahrt als Anzahl mit Liste der
   Ausnahmen und die lokalen Abweichungen kompakt in JSON aus.
   SHA-256 der Ausgabe mit LF unter CPython 3.12
   `2648e64b9daba260da1ab02fbf98807d753cb1860c724d59cd1a78aa99e51046`.

Die Arduino-Aufnahme schrieb zur Diagnose in Abständen eine zusätzliche
Kopie des Zustands außerhalb von Git. Sie lief ab Reset ohne Rückladen.
Die Native-Aufnahme lief unabhängig davon. Die Herkunft der Ordner ist
beim Aufruf des Prüfers sicherzustellen, da die Rohdaten absichtlich
keinen Bauweg enthalten. Die vollständigen Fahrten sind auf beiden
Bauwegen bytegleich. Die [elf kürzeren Aufnahmen](nearby.md)
zu einzelnen Entscheidungszeitpunkten sind auf Native beschränkt.

## Einzige Änderung am Ablauf

Bis einschließlich N57 gilt die [gepufferte V1-Folge](../../joint/solo_heated.md)
mit fünf offenen Befehlen. In diesem Modell erlaubt ein vollständiges
nummeriertes ok nach 640 Takten genau einen neuen Befehl. Ein wait,
ein Temperaturbericht oder busy erteilt keinen Kredit. Die nächste Zeile
beginnt frühestens nach dem letzten Bit der vorherigen. N58 M105 wäre
ab 124.379.000 möglich. Der Sender verschiebt das Startbit von N58 und
den bereits eingeplanten Block N59 bis N62. Alle späteren Befehle
folgen der ursprünglichen Regel mit den **neuen** tatsächlichen
Antwortzeiten. Der [PTY-Lauf](../../joint/solo_host_pty.md) belegt
das Format und die Befehlsfolge. Die Sendepause, die genaue Lage der
Temperaturanfragen und die Reaktionszeit sind Modellvorgaben.

Der Vorlauf ist je Bild bis zur ersten Befehlsgrenze ab 140.900.000
gemeinsam. Alle 43 nummerierten Antworten N15–57 sind verbucht.
Die Eingangsliste enthält exakt die fünf noch nicht begonnenen Pakete.
Jeder Zweig läuft im eigenen Prozess weiter. Es wird kein Zustand der
CPU, Peripherie oder Druckersteuerung aus einer anderen Fahrt übernommen.
Einzige geänderte Eingabe ist die Sendepause. Beim ersten Startbit S
wird noch kein Byte der CPU zugänglich. Das erste Ende ist S + 640.
Im ungestörten Block folgt der Abschluss von N58 bei S + 4.480 und
der von N59 bei S + 16.640. Ab da müssen Parser, ACK, Befehlsaufruf
und die [Planungsprüfungen](planner.md) getrennt betrachtet werden.

## Ereignisdatei

Alle Zeitpunkte sind absolute CPU-Takte ab Reset bei 16 MHz.
Die Beobachtung einer Schreibinstruktion liegt an deren Ende.
Nachstehend die Felder je Zeile der optionalen JSON-Ausgabe.

| Name | Felder in Reihenfolge |
|---|---|
| rx | Nummer, Byteindex ab 1, Wert, Startbit, Ende, Auswahl RX, UDR-Lesung, RX-Kopf, RX-Endindex beim Verbrauch |
| tx | Wert, TX-Kopf, Bewegungsbelegung und Zahl der Aufrufe bei Veröffentlichung, UDR-Schreiben, TX-Endindex nach Schreiben, Drahtende |
| commands | Nummer, Startbit, letztes Ende, Eintritt Befehls-FIFO, Veröffentlichung ok, UDR-Schreiben LF, Ende LF, Aufruf, Entnahme aus FIFO |
| lines | Text ohne CRLF, Veröffentlichung Anfang und LF, UDR-Schreiben LF, Ende LF |
| grants | Beginn Heiz-CLI, Bewegungsbelegung, Pufferstände, TIMSK0 |
| layers | Zahl positiver und negativer E-Flanken bis zum jeweiligen Ausgleich |
| sections | Dauer der 64 Seiten und 15 Z-Wechsel in zeitlicher Folge |

RX- und TX-Kopf sowie Endindex bezeichnen jeweils den Zeitpunkt des
Speicherns. Bei einer Abfrage genau zwischen UDR-Schreiben und Freigabe
des TX-Platzes kann dasselbe Byte in beiden Belegungen erscheinen.
Der RX-Ring hat 255 benutzbare Plätze, der TX-Ring 63. Die Prüfung
verknüpft jeden Eintrag mit dem passenden Interrupt und jede Annahme mit
dem letzten entnommenen Byte. Sie kontrolliert alle Quittungen auf dem
Draht, auch wenn der Befehl bereits vor dem Ende seines LF aufgerufen
wird. Das bedeutet noch keine abgeschlossene Bewegung.

## Späte Ankunft · Startbit 146.001.721

**N59 war vollständig im Empfangsring, bevor die Queue leer wurde.**
Die letzte Planungsgelegenheit lag erheblich früher. Die absolute
Zeit der maßgeblichen Timer1-Auswahl war 144.146.698. Nach der
letzten Y-Flanke von N55 fiel die Belegung bei 144.147.895 auf zwei.
Die Entnahme geschah bereits 1.853.826 Takte vor dem ersten Startbit
des M105. [Einzelheiten zur Planergrenze](planner.md).

Arduino #3000 und Native #1436 bytegleich, [Abgleich](transition.py) als Modul
`parallel.c.transition` mit der Zahlen-Datei 146001721.
6.402.719 Bytes, SHA-256 einschließlich abschließendem LF
`8c106bb72f0a25e410a53f772e35e8af23906d6c007177d299cbc309b20422e4`.
Alle folgenden Zeiten relativ zum Startbit, sofern nicht anders angegeben.
Die letzte alte Zeile wait war absolut bei 140.846.852 auf dem Draht
fertig. Ihr letzter leerer TX-Dienst kehrte schon bei 140.846.273 zurück.
Am neuen Start ist ein Bewegungsplatz belegt, beide UARTs, beide
Software-Ringe und die Befehls-FIFO sind leer.

| Vorgang | N58 M105 | N59 G1 |
|---|---:|---:|
| Erstes Startbit | 0 | 4.480 |
| Ende des letzten Bytes | 4.480 | 16.640 |
| Letzte UDR-Lesung | 4.513 | 16.673 |
| Letztes Byte im RX-Ring | 4.535 | 16.695 |
| Letzte Entnahme aus RX | 6.089 | 71.345 |
| Aufnahme in Befehls-FIFO | 7.170 | 72.422 |
| Veröffentlichung ok | 8.554 | 73.321 |
| Aufruf | 9.735 | 76.124 |
| LF der Quittung vollständig auf dem Draht | 13.087 | 77.854 |
| Erste Anschlussprüfung | entfällt | 107.349 |
| Bewegungsplatz veröffentlicht | entfällt | 107.606 |

Vom Ende N59 bis zur leer werdenden Queue vergehen **8.473 Takte**,
von der Speicherung des letzten Bytes noch 8.418. N58 befindet sich
bis +42.966 in der Befehls-FIFO. Das erste Byte von N59 wird erst
bei +68.361 entnommen. Schon die erste Anschlussprüfung sieht null
Bewegungsplätze. Es gibt keine zweite. Bei N60 und N61 liegen die
letzten Bytes schon bei +28.924 und +41.053 im Ring. Die Prüfungen
sehen nur einen bzw. zwei belegte Plätze. Eine erneute Verspätung des
Senders erklärt diese beiden stationären Übergänge nicht. Beide
Vorgänger waren bereits bei Veröffentlichung geschützt.

### Letzter X-Schritt und Statusausgabe

T ist jetzt die **tatsächliche** Entnahme von N57 bei 146.026.834.
Gegenüber dem alten Leerstand beträgt die Verschiebung +1.113.
Die letzte X-Flanke liegt bei T − 1.569. Der letzte E-Rückschritt
liegt bei T − 413, COMPA-RETI bei T − 297. Beim Leerwerden stehen
X/Y/Z auf 5.134/194/717, E netto 163, Saldo und Vorhalt null, Z
ausgeglichen. Der E-Puls bei +355 **nach** dem alten Leerstand
ist hier kein zulässiger Bezugspunkt.

* Bei T sind vom neuen Block 39 Byteenden eingetreten. Die 32
  ungelesenen RX-Bytes entsprechen dem ganzen N59 und 13 Bytes
  von N60. Kein Byte wartet in der Empfangshardware. N60 Byte 12
  endet bei T − 793. Nach dem E-Dienst wird es bei T − 262 gelesen.
  Mit 531 Takten ist das die längste Latenz der ersten 102 Bytes.
  Byte 13 endet bei T − 153, das nächste bei T + 487.
* Zu diesem Zeitpunkt sind noch 16 Bytes des Temperaturberichts
  im TX-Ring und zwei in der UART. Die zwei Hardwarewerte sind
  Leerzeichen und B. Die 66 Berichtsbytes und 18 Bytes busy
  zwischen beiden Quittungen sowie 6.527 Takte Sendepausen auf
  der Leitung erklären den Abstand von 64.767 zwischen LF58 und
  LF59. Keine Heiz-CLI zwischen 32.000 Takten vor S und Aufruf N63.
  Die [vorbereitete Überlagerung](windows_ack.md) trifft hier nicht zu.
* LF58 erlaubt N63. Es endet bei +65.280, N64 beginnt erst bei
  +78.494 wegen LF59. Bei Aufnahme von N59 warten 76 Byte im Ring.
  Der erste neue E-Grundschritt wird bei 146.159.101 gebucht, die
  erste X-Flanke folgt bei 146.159.382. Der erste neue positive
  E-Puls erscheint bei 146.183.092. Keine obere Schranke für den
  Zeitpunkt einer neuen Vorhaltsanforderung aus diesem Einzelwert.

### Vollständiger Auftrag

Alle 218 Nummern ab N15 werden einmal bestätigt und aufgerufen.
179 Quittungen enden erst nach dem Aufruf. Vier M105 ergeben drei
Temperaturzeilen. Drei busy, ein wait. Höchststände 95 RX- und 27
TX-Softwarebytes, ein Befehl und 40 Bewegungsplätze. Längstes
UDR-Lesealter 740 Takte. Längste Zeit von Timer0-Überlauf bis
Quittung 812. Das längste Warten im Software-Ring betrifft das
erste Byte von N230 mit 18.401.961 Takten bis nach M400. Der
Sendekredit bleibt erhalten. Dies ist keine UART-Leselatenz.

Ein innerer Leerstand. 64 geprüfte Ecken über 16 Schichten.
Lage vier hat 71 Vor- und 18 Rückpulse, also netto 53.
Gegenüber [steady](../../joint/solo_focus.md) sind es sieben
zusätzliche Paare ohne zusätzlichen Nettoschritt. Nach M400
netto 842, davon 840 Grund- und zwei ECMP-Schritte. Kein Rest,
keine Verlustmeldung oder Terminalsperre, beide Heizkanäle aus.

## Frühe Ankunft · Startbit 144.000.000

Arduino #3000 und Native #1436, Datei 144000000 mit 6.385.196 Bytes und SHA-256
`43641a8784050942f293efcfbe9e39b27e676fb5d90878fd293ffc65fa2dbe64`.
[Prüfer](transition.py) als Modul `parallel.c.transition` mit beiden
Zahlen-Dateien. Die Eingaben sind durch ihre Prüfsummen gebunden.
Neben den Einzelprüfungen vergleicht der Prüfer die vor 144.000.640
abgeschlossenen Ereignisse beider Fahrten. Die vorgemerkten zukünftigen
Sendezeiten sind dabei ausgenommen. 857 Byteenden und Lesungen ab
Reset sind gleich. Das erste andere Ereignis am Empfang ist das Ende
von N58 Byte 1 mit Wert 0x83 bei 144.000.640 statt 146.002.361.
Der frühe RX-Dienst beginnt bei 144.000.737 und liest bei 144.000.770.
Die erste abweichende XYZ-Flanke folgt bei 144.008.157 statt
144.008.074, die erste abweichende E-Flanke bei 144.054.601 statt
144.053.620. Bereits vor N59 hat der Nachschub die Zeitachse verändert.

| Vorgang relativ zum frühen Start | N58 M105 | N59 G1 |
|---|---:|---:|
| Erstes Startbit | 0 | 4.480 |
| Ende des letzten Bytes | 4.480 | 16.640 |
| Letzte UDR-Lesung | 4.514 | 16.673 |
| Letztes Byte im RX-Ring | 4.536 | 16.695 |
| Letzte Entnahme aus RX | 6.178 | 69.272 |
| Aufnahme in Befehls-FIFO | 9.782 | 70.349 |
| Veröffentlichung ok | 11.169 | 71.248 |
| Aufruf | 12.434 | 73.092 |
| LF der Quittung vollständig auf dem Draht | 15.702 | 75.781 |
| Erste Anschlussprüfung | entfällt | 98.904 |
| Zweite Anschlussprüfung | entfällt | 110.862 |
| Bewegungsplatz veröffentlicht | entfällt | 111.258 |

**N59 ist anschließbar.** Beide Prüfungen sehen drei Plätze. Bei der
Veröffentlichung steigt die Zahl auf vier. Der letzte Timer1 von N55
wird bei +149.042 ausgewählt. Die positive zweite Prüfung liegt 38.180
Takte davor. Bei +150.804 werden aus vier Plätzen drei. Die Prüfungen
von N60 bei +146.647 und +172.096 sehen diesen Wechsel und bestehen
ebenfalls. Das zeigt, warum die betreffende Belegung mitzuführen ist.
Es ist keine maximal erlaubte Zusatzpause von 38.180 Takten bewiesen.

### Rest, Freigaben und Zeitlagen für D

* Vor N58 liegen drei Bewegungen vor, RX und TX sind leer. Das erste
  Byte von N59 wird bei +63.667 entnommen. Schon bei +65.280 ist N63
  vollständig auf dem Draht. Bei Annahme von N59 liegen 76 weitere
  Bytes im Ring. Zwischen LF58 und LF59 finden dieselben beiden Zeilen
  wie im späten Lauf Platz, jetzt mit 1.839 Takten Sendelücke.
  N64 beginnt bei +76.421. Höchstes Lesealter des ersten Blocks
  381 Takte bei N61 Byte 10. Kein Heizaufruf im Ausschnitt von
  32.000 Takten vor S bis zum Aufruf N63.
* Bei der Entnahme von N55 stehen 160 E-Schritte, ein offener
  Rückschritt und null Vorhalt an. COMPA ist ab +150.848 fällig,
  wird bei +150.962 gewählt und endet bei +151.193. Der Puls
  steigt bei +151.077. Die nächste Grundbuchung erfolgt absolut
  bei 145.422.769. Zwischen der Entnahme von N56 und der von N57
  liegen die zwei Z-Flanken 145.425.915 und 145.477.832.
* Bei der Entnahme von N57 bei 145.858.763 sind noch 28 Plätze
  belegt, E-Motor 169, Saldo null und Vorhalt sechs. Z ist ausgeglichen.
  95 Bytes stehen im RX-Ring, die UART und der TX-Ring sind leer.
  N92 war die letzte vollständig übertragene Zeile.
* Alle 218 Quittungen vollständig, 180 davon erst nach dem Aufruf.
  Höchstes UDR-Lesealter des Auftrags 815 Takte bei N129 Byte 5.
  Größte Verzögerung der Timer0-Überlaufquittung 903 Takte.
  Größter Ringbestand 95 RX und 26 TX. Der längste Aufenthalt im
  Empfangsring betrifft N230 Byte 1 mit 18.387.049 Takten über M400.
  Kein innerer Leerstand. Lage vier hat 64 positive und elf negative
  E-Flanken. Endsumme wieder 842. Beide Fahrten betreffen c48c392c.
