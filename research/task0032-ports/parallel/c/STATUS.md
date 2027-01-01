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

## Für A und D · erster gesicherter Stand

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
