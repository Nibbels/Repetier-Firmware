# RF2000 Solo · Sechs offene V1-Befehle bei voller Bewegungsqueue

**Alle vier lokalen Prüfungen am Empfänger von `1176b93e` bestanden.**
Der [Zusatzlauf](solo_server_window.py) verwendet die vorhandenen
`fullMotion`-Prüfungen aus
[serial-recovery.inc](https://github.com/Nibbels/Repetier-Firmware/blob/1176b93eb3ed29cd0c141d19b2d4592231b8991a/tests/serial-recovery.inc)
mit einer temporär geänderten Hosteingabe. Die Firmwarequellen bleiben
unverändert. Der Test führt den Empfänger und die Aufrufe bis zur
Übergabe an die Befehlsausführung aus. Die Bewegung ist nachgebildet.

Der frühere [Repetier-Server-Lauf](https://github.com/Nibbels/Repetier-Firmware/blob/1176b93eb3ed29cd0c141d19b2d4592231b8991a/coordination/tasks/Task0032-server-host.md)
mit 1.4.18 auf einem virtuellen Anschluss lieferte G1 mit X, E und F
als Binary V1. Das Versuchsprofil erlaubte sechs offene Befehle und
127 Byte. Sechs dieser Befehle zu je 19 Byte passen in das Fenster.
Bei den [V2-Druckzügen](solo_contour_wire.md) sind es fünf zu je
22 Byte. Kürzere Befehle können ein anderes Fenster ergeben.

* N1 und N2 sind bereits quittiert und belegen beide Befehlsplätze.
  N1 wartet auf einen Bewegungsplatz. N3 bis N8 treffen mit 114 Byte
  ein. Während der Wartezeit kommt nur `busy: processing`. Die
  nächste nummerierte Quittung folgt nach der Freigabe.
* Im Fehlerfall ist das letzte Prüfsummenbyte von N3 geändert.
  Der Empfänger fordert N3 erneut an. Das nachfolgende unnummerierte
  `ok` öffnet im Test keinen Platz. Der Sender wiederholt nach
  64 Nullbytes alle sechs Originale. Die gesamten 178 Byte liegen
  vor dem nächsten Empfangsaufruf im 255-Byte-Ring. Davon sind
  114 Byte wiederholte Nutzrahmen. Die Synchronisation erhöht den
  normalen Sendekredit nicht.
* Mit und ohne Wiederholung werden N1 bis N8 in Reihenfolge je
  einmal übergeben. Eine separate Gegenprobe mit Hardwareüberlauf
  DOR beendet den Transport vor der ersten Übergabe. In der vierten
  Probe folgt ein V2-M112 auf den V1-G1 N3 und wird beim ersten
  Wartebesuch erkannt. Das ist keine Aussage über M112 während
  einer bereits laufenden Wiederholung.

Ausführung ab `research/task0032-ports` mit einem unveränderten
Checkout des Integrationsstands als Argument.

```sh
python3 -B -m joint.solo_server_window "$integration"
```

Die [unveränderte Suite](https://github.com/Nibbels/Repetier-Firmware/blob/1176b93eb3ed29cd0c141d19b2d4592231b8991a/tests/serial-protocol.py)
bleibt für die V2-Variante maßgeblich. Die lokale Erweiterung
simuliert keine UART-Zeit. Das tatsächliche Format und Fenster
des konkreten X44-Profils am Server bleiben zu ermitteln.
