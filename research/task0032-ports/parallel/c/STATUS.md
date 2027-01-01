# 0032-C · UART, Server, Nachschub und Wiederanlauf

Übernommen am 01.01.2027 gemäß [Aufteilung auf 971deb03](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-parallel.md).
Forschungsbasis da1be9862c0d32691a700fae8f18ca82482cea24.
Nur Prüfer und Belege in diesem Verzeichnis. A integriert, D bewertet die Interruptkosten.

* H2 offen. RF2000-X44 Solo, c48c392c0f0d8cd2fa074e57079126c48d5ed70c.
  Die Originalarchive Arduino #3000 (18094033428) und Native #1436 (18094805850)
  stimmen in Größe und SHA-256 mit [den Eingaben](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich)
  überein. Simulation #1956 gehört zum selben Firmwarestand.
* Zuerst V1-Nachschub mit M105 vor dem Leerstand. Vom ersten Startbit über
  das letzte Byte, Annahme und Antwort bis zu beiden Planerprüfungen und
  Veröffentlichung verfolgen. Zeit in CPU-Takten bei 16 MHz, 640 pro Zeichen.
  Danach Restbytes, Sendekredit, Reparatur und Abbruch abgrenzen.
  V2 und verschobene Modellzeiten gesondert bewerten.
* Keine Freigabe, keine Geräteprüfung. Die am virtuellen Anschluss beobachteten
  Serverfolgen legen keine allgemeine USB-Latenz oder feste Zahl offener Zeilen fest.

## Für A und D

**Zwei Nachschublagen ab Reset auf c48c392c.** Die
[frühe Fahrt](refill.md#frühe-ankunft--startbit-144000000) startet bei
144.000.000. Drahtende N59 bei +16.640, Annahme +70.349, LF +75.781.
Zweite Prüfung +110.862, Platz veröffentlicht +111.258, Timer1 für
die Entnahme N55 erst +149.042. N60 besteht trotz Belegungswechsel
4 → 3 zwischen den Prüfungen. Alle 176 inneren XY-Übergänge positiv,
kein innerer Leerstand. Längstes Lesealter 815 Takte. [Planer und
Wiederanlauf](planner_refill.md) mit Gegenprobe an 40 Ringanfängen.

**Spätere Verschiebung vor Leerstand.** [Native #1436, späte
Fahrt](refill.md#späte-ankunft--startbit-146001721). Letzte
Vordergrundgelegenheit vor Timer1 bei 144.146.698. N58 beginnt
146.001.721. N59 endet noch 8.473 Takte vor dem tatsächlichen
Leerstand 146.026.834. Bei Entnahme von N57 stehen noch 32 Bytes
im RX-Ring, 16 im TX-Ring und zwei TX-Bytes in Hardware. Der letzte
E-Rückschritt liegt **413 Takte davor**, Z ausgeglichen. N59 wird
erst bei 146.074.143 angenommen. N60 und N61 sind vor dem Neustart
vollständig im Ring, scheitern aber an den bei Veröffentlichung sofort
geschützten Vorgängern. 218 Quittungen, maximal 740 Takte bis UDR,
netto 842 E ohne Rest. Bildvergleich in Arbeit.

**Grenze am Formatwechsel N229 M400.** [Quelltest](recovery_fault.py)
und [Fälle](recovery_fault.inc) mit Nummern und Bytes der
[gepufferten Folge](../../joint/solo_host_pty.md) auf da1be986.
N228 V1 angenommen, N229 fehlt, N230 V1 trifft ein. Die Firmware
fordert N229 an, verwirft aber das intakte nummerierte ASCII-Original
selbst mit 64 Nullbytes in der binären Wiederholung. Drei Anforderungen,
danach bei abgelaufenem Antwortbudget Stopp mit Exhausted. Kein DOR.
Das erfüllt die bisherige Modusbindung. A muss den Geltungsbereich der
gewünschten Reparatur am Formatwechsel beurteilen. Ein solches Verhalten
des Pi bei der Wiederholung ist nicht gemessen. Keine Änderung der Firmware.

* [Alle Positionen einzeln](recovery.md#alle-positionen-der-gepufferten-folge)
  mit N14 M110 und ergänztem N232 M140 S0 im Quelltest. 215 von 218
  Prüfsummenfehlern und 213 von 217 Lücken mit bekanntem Folgebefehl
  wurden repariert. Ausnahmen nur bei N15 und um den Formatwechsel.
  Alle 218 unmittelbar wiederholten Duplikate blieben ohne Zweitannahme.
  Mit hypothetischem V2-M400 gelangen die sechs Gegenproben bei N228–230.
* [Sendeprüfung zum frühen COMPB](early_b_host.md) bei
  [D auf 9f3d6da9](https://github.com/Nibbels/Repetier-Firmware/commit/9f3d6da98c4aab4f1c8666d1d4fc0e952f5fb9a4).
  Alle fünf Freigaben vor 124.857.587. Bei Pause bis 148.082.040
  ist der Burst zulässig. Index 20 ist N59 Byte 14, erstes Byte
  des Vorschubfeldes. Keine sechste Zeile nötig. Im unveränderten
  Präfix passt die Z-Lage nicht. Gegenproben mit Pause innerhalb
  von N59 entsprechen nicht der regulären Senderegel.
* [Früher COMPB ohne TX](early_b.md) für
  [D auf e0847c53](https://github.com/Nibbels/Repetier-Firmware/commit/e0847c53e78f56ddedaf64a05ec986cbd7581c59).
  Bei den letzten 16 Byteenden von aligned, 6.698 Vordergrundtakten
  und gesunder RX-Vorgeschichte reichen zusätzlich 494 eigene Takte
  bis zur Sperre gegen das dritte Ende. Ohne diesen Zusatz bleibt
  der vierte Start ausgeschlossen. Für frühere Reglerlagen ist das offen.
* [Draht vor Schutz](planner_cut.md) bei regelmäßiger Fünferfolge.
  Bis zu 49 TX-Softwarebytes bei den Anker-ACKs genügen bedingt für
  alle 176 inneren XY-Übergänge. Bei 50 bleiben 175 nachgewiesen.
  Es folgt keine feste Zeit für den Vordergrund.
* [Früheste Aufnahme im verlinkten V1-Programm](binary.md). Ab
  erstem Startbit N58 liegen die Untergrenzen für M105 bei +4.480
  Drahtende, +5.474 FIFO und +10.016 Ende LF. Für N59 sind es
  +16.640, +17.791 und +22.333. 3.750 Zwischen- und 5.208
  Abschlussübergänge je Bild. Diese Untergrenzen begründen keine
  Höchstzeit bis zur Planung.
* [Beide Drahtrichtungen](windows_stream.md). Unter der Fünferregel
  sind alle 3.979 Byteenden **nach** dem allerersten gegen genau
  die vorbereitete Zwei-TX-Folge ohne früheren RX abgesichert.
  Entweder hätte ein RX Vorrang oder ein weiteres TX-Zeichenende
  müsste strikt zwischen Kredit-LF und LF + 640 liegen. Bei Pause
  vor N58 bleiben 3.978. Für das erste neue Byte ab I55 − 639
  ist die letzte alte Ausgabe bedingt längst beendet. Kein Ausschluss
  anderer Dienste, insbesondere mit vorgezogenem RX oder frühem COMPB.
* [Restbytes und vierter Start](windows_tail.md). Exakt der vorbereitete
  Heizpfad mit zwei TX vor dem ersten RX scheidet für innere Bytes einer
  lückenlosen Folge aus. Das vorhergehende Byte wäre bereits +33 bis +139
  nach Timer1 fällig und hätte bei +165 Vorrang. Bei TX74, Bett, Rest −15
  und x = 1 muss nach einem gesunden RX mindestens eine Lücke von 115
  Takten vorliegen. Drei Restbytes von N63 ohne neue Freigabe reichen im
  vorbereiteten Fall für eine Verletzung der strikten Frist, aber noch
  nicht für einen Verlust. Bei LF59 = TX2 + 640 kommt es auf den Beginn
  von N64 an. 2.368 USART-Vergleiche mit vorgegebener UDR-Zeit. Die
  Variante mit vorgezogenem RX und die erste Ankunft nach einer Pause
  bleiben offen.
* [Letzter Vordergrund vor N55-Entnahme](planner.md). Ab erstem
  N58-Startbit I − 639 oder später ist der Anschluss von N59 bei den
  genannten Voraussetzungen verpasst. I bezeichnet die Auswahl des
  letzten Timer1 von N55 ohne vorherigen Nachschub. Ab W − 639 bleibt
  sogar die Freigabe des Platzes bei W unverändert.
  [Zwei Modellzeiten](refill.md) für N58 vor dem Leerstand ab Reset.
  40 [vorbereitete Bildtests](planner.md#messpunkte-im-verlinkten-avr-programm)
  bestätigen auf beiden Bauwegen auch das Zurücksetzen des positiven
  Anlaufs beim zwischenzeitlichen Wechsel von drei auf zwei Plätze.
* [LF59 vor dem vierten Start](windows_ack.md). Die vorbereitete
  TX2-Dauer 74 verlangt ein weiteres bereits veröffentlichtes Zeichen
  hinter LF59. Bei leerem Ring dauert TX2 nur 61 Takte. Für das
  V1-Fünfermodell sind die Antwortfolge, das Ende von N63 und die
  Freigabe von N64 gemeinsam zu prüfen.
* [Bedingte V2-Gegenprobe](recovery.md#nur-als-gegenprobe-mit-größeren-v2-paketen)
  mit 381 zusätzlichen Quellfällen. Bei fünf G1 zu 22 Byte und voller
  Wiederholung genügen 255 Plätze nur mit mindestens sieben vorher
  verworfenen oder gelesenen Zeichen aus einem maximalen Altbestand.
  Keine solche V2-Folge am Server gemessen.
* [Regelmäßiger Nachschub](windows.md) auf beiden Bildern. Unter den
  genannten Zeitbedingungen und 640 Takten Modellreaktion endet der nächste
  G1 oder M400 mindestens 6.688 Takte vor der letzten XY-Flanke, bei
  N57 → M105 → N59 mindestens 40.732. Für Z gilt der davorliegende
  XY-Bezug. Eine längere Pause verlangt eine eigene Rechnung.
* [Planung](planner.md) braucht einen zulässigen Anschluss bei beiden
  Prüfungen und einen veröffentlichten Nachfolger bei der Reservierung.
  Beim normalen G1-Warten auf Platz wird keine weitere reguläre Zeile
  gelesen. Die FIFO kann schon vorher zwei Befehle enthalten.
* [Erste und weitere Nachforderungen](recovery.md) mit 570 Quellfällen.
  Erstes beschädigtes Fletcher-Endbyte bei zweistelligem N und gesunder
  Sitzung als Nullpunkt. Wiederöffnung frühestens +21.120 mit Diagnose,
  bei bloßer Lücke +7.040 ab deren Erkennung im Empfang. Die strikte
  Zwei-Platz-Frist bleibt eigene Voraussetzung. Für V1-N58 M105 bis N62
  reichen inklusive vorherigem Rest und sofortiger Vollwiederholung
  223 Softwareplätze selbst ohne Verwerfen oder Lesen.
* [Weitere 27 Quellfälle und zehn UART-Zeitlagen](recovery_fault.py)
  getrennt vom Ablauf ab Start. Die Folge N57, N59 mit fehlender N58
  lässt sich im selben Modus reparieren. Bei echtem Hardwarefehler bleibt
  der Stopp wirksam, auch während der Wiederholung.

Die drei push-Läufe auf c48c392c waren erfolgreich. Beide ZIPs aus #1956
(18090354435 und 18090253761) wurden auf CRC und checkout-sha geprüft.
Ihre SHA-256 stimmen mit den Angaben von B auf
[a81c0448](https://github.com/Nibbels/Repetier-Firmware/blob/a81c0448566898c3fdd00c91b1fc559a91215ad5/research/task0032-ports/parallel/b/STATUS.md)
überein. Das sind die gemeinsamen Eingaben. Die lokalen Zusatztests auf C
sind keine neue Firmware-CI.
