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
