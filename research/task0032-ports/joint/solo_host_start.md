# RF2000-X44 · Verbindungsaufbau von Repetier-Server 1.4.18

Der [Empfänger im AVR-Modell](solo_host_start.py) verarbeitet alle 18
beim [Serverlauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52994522534/job/164085186262)
beobachteten INIT-Rahmen. Die 163 Eingangsbytes sind über eine gemeinsame
Prüfsumme an die Folge aus Binary V1 und nummeriertem ASCII gebunden.
Der Test startet #2995 mit dem [synthetischen EEPROM](solo_host_identity.md)
ab Reset und sendet jeden Rahmen einzeln bei 250.000 Baud. Die Abstände
zwischen Rahmen stammen vom Modell. Der Server läuft hier nicht nochmals.

## Was bis N15 passiert

* Beide N0 M110 geben jeweils nur `ok` zurück und setzen die Zeilennummer
  zurück. N1 M999 zwischen diesen beiden Befehlen erhält `ok 1`.
  Anschließend folgen alle nummerierten Quittungen von `ok 1` bis
  `ok 15` in Reihenfolge. Das ergibt 18 Quittungen und 16 Aufrufe
  der Befehlsausführung. Alle Zeilen enden mit CRLF.
* M999 hat hier keine eigene Aktion. Der [Empfänger](../../../Repetier/GCodeInput.cpp)
  behandelt [M112](../../../Repetier/GCodeCommands.h) als Notfallbefehl.
  [G21](../../../Repetier/GCodeCommands.cpp) bestätigt den Millimeterbetrieb.
  [M111 S6](../../../Repetier/GCodeSystem.cpp) enthält das abgewiesene
  Maskenbit 8 nicht. Nach beiden kommen die vollständigen Antworten auf
  M360 und M114. Keine Ablehnung, kein Reset und kein Empfangsverlust.
* Die beiden frühen M105 führen nur zur Quittung. Die erste
  [Temperaturausgabe](../../../Repetier/Commands.cpp) setzt mehr als
  1.000 ms voraus. Die virtuelle Gegenstelle im Serverversuch hatte
  Temperaturwerte geliefert. Umgekehrt meldet das AVR-Programm nach
  `ok 4` zusätzlich `SpeedMultiply:100` und nach `ok 5`
  zusätzlich `FlowMultiply:100`.
* N6 M355 ohne S **schaltet X43 um** und meldet hier nach `ok 6`
  die Zeile `M355: light 1`. Bei einem erneuten Verbindungsaufbau
  ohne Reset oder sonstige Lichtänderung würde derselbe Befehl das
  Licht wieder ausschalten. Der [Befehl](../../../Repetier/GCodeThermal.cpp)
  ändert den [laufenden Zustand](../../../Repetier/RF.cpp) ohne
  Speicherung. Bei Reset gilt zuerst die [gespeicherte Lichtwahl](../../../Repetier/EepromZoneLive.cpp).
  Das Umschalten ist unabhängig von der Bettkonfiguration.
* G92 E0, G90 und M82 setzen Extrusionskoordinate und absolute
  Positionierung. N14 M539 S1 hat keine eigene Ausgabe. Nach N15
  bleiben beide Positionsreferenzen ungültig und die Bewegung
  gesperrt. Es gab weder Homing noch Heizauftrag oder Motorimpulse.
  Die Verbindung allein stellt keine Druckbereitschaft her.

Zur Wiederholung ab `research/task0032-ports` die [Eingaben der
Konturfahrt](solo_contour.md) verwenden.

```sh
python3 -B -m joint.solo_host_start \
  "$src2992" "$zip2992" "$boot" "$objdump" "$prepared2995" "$zip2995"
```
