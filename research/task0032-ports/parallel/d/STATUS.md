# 0032-D · Zeitgrenzen für RF2000-X44 Solo

Übernommen am 01.01.2027 gemäß [Aufteilung](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-parallel.md).
Forschungsbasis da1be9862c0d32691a700fae8f18ca82482cea24.
Nur Prüfungen unter `parallel/d`. Die Integration liegt bei A.

## Eingänge und Arbeitsgrenze

* Programm c48c392c0f0d8cd2fa074e57079126c48d5ed70c. Die beiden
  [Originalarchive](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich)
  aus Arduino #3000 (18094033428) und Native #1436 (18094805850)
  stimmen bei Länge und SHA-256. Simulation #1956 gehört zu diesem Stand.
* H2 offen. Die bisherigen [1.251 CPU-Takte ab TX](../../joint/solo_restart_idle.md)
  setzen einen höchstens leeren COMPA und bestimmte Timerstände voraus.
  Der [Verlust am Heizaufruf](../../joint/wait_powered.md) ist vorbereitet.
  Eine gemeinsame Vorgeschichte im Druck ist noch zu zeigen oder auszuschließen.
* In Arbeit sind der erste neue E-Auftrag mit Z-Rest, früherer Nachschub,
  die Priorität der Folgedienste und Überlauf bis Quittung unter 16.384 Takten.
  B liefert Saldo, Vorhalt und Richtung aus derselben Bewegung, C die
  möglichen RX-Ankünfte und noch sendbaren Bytes einschließlich Status.
  Kein Befund hier ersetzt die gemeinsame Zeitachse von A.
