# Task0032 · E-Nachlauf und Empfang · Diagnosezweig

Die Integration bleibt auf [PR #301](https://github.com/Nibbels/Repetier-Firmware/pull/301) beschränkt. Dieser Zweig enthält zusätzliche Prüfprogramme. Er wird nicht in die Firmware integriert.

Ausgangspunkte sind [der integrierte Entwicklungsstand](https://github.com/Nibbels/Repetier-Firmware/commit/32aaa27be99367a2d2836580fc2b2e042d80c9e8), [der G1-Vergleich](Task0032-g1-admission.md) und der [neue Fehlerfall mit seriellen Empfangsdaten](https://github.com/Nibbels/Repetier-Firmware/blob/5cc702ee69c6d565bbd2a21b0ac8667c643df2d4/coordination/tasks/Task0032-queued-e-wait.md). [5cc702ee](https://github.com/Nibbels/Repetier-Firmware/commit/5cc702ee69c6d565bbd2a21b0ac8667c643df2d4) ändert gegenüber #2947 drei Produktionseinheiten. Der EEPROM-Zugriff prüft reale und gespeicherte E-Perioden vor der Veröffentlichung, der Schrittausführer prüft den noch ausstehenden physischen E-Nachlauf mit geänderter Interruptzulassung und erneutem TOP 1.280. Die Intervallrechnung vor der Übergabe bleibt unverändert.

- [Bereichsprüfung](../../tools/task0032-domain.py) auf allen 199 C++- und Header-Dateien mit GCC und den vier Boarddefinitionen erneut bestanden. Neue Gesamtbindung `2087ba365f9b8d3abca1def5d39139f55e806a900686e4005798649d5efe2e75`. Die frühere Referenzbindung bleibt aktiv. [Bisherige Tabellen](Task0032-domain-2946.md).
- [Y-Beispiel](Task0032-y-sample.md) mit dem [Host-Replay](../../tools/task0032-y-queue.py) erneut geprüft. Bei 40, 8 und 5 belegbaren Plätzen stimmen sowohl die Queue-Protokolle als auch die Ereignisfolgen mit #2946 überein. Je Durchgang 23.383.575 Primärereignisse, 18.450.182 Y-Schritte und 21.361 Y-Richtungswechsel. Alle 19 Fehlerkontrollen greifen. Die Nutzerdaten bleiben privat. Das Beispiel läuft mit Advance und simuliert unmittelbar bedientes E. Die tatsächliche Warteverzweigung bei ausstehendem E ohne Advance wird deshalb separat am AVR geprüft.

## Vom G1-Auftrag zur letzten E-Wartephase

Der [Hosttest](../../tools/task0032-real-pair.py) benutzt den RF2000-Planer mit dekodierten Feldern, absolutem E, Advance aus und einer wirksamen ECMP-Korrektur von 1/32. Zwei identische 6X/6E-Segmente aus dem präparierten Zeitversuch sind keine Begründung für die Erreichbarkeit. Bei Gleichstand wird E die Hauptachse. Deshalb werden zuerst zehn G1-Aufträge mit je zwei E-Schritten bei F60 eingestellt, dann X0,046 E0,17066 F1969 und X0,079 E0,21004. Der Host führt vier Vorlaufeinträge und den E-Vorlauf mit sofortiger Bedienung zwischen den Aufrufen aus.

Mit 152,35 E-Schritten/mm, 1.500,3 mm/s² und maximal 46 bzw. 41,5 mm/s bleiben zwei getrennte Queue-Einträge mit 7X/6E und 5X/6E, Hauptachse X bzw. E, A=228570 und vmax=5000. Der Übergang liegt bei 1.335, 1.344 oder 1.353 Schritten/s für XY-Jerk 1,50, 1,51 oder 1,52. Der Host prüft auch Gleichstand, zwei weitere Übergänge, beide E-Perioden und die Abrechnung bis zum leeren Ring. Der [AVR-Vergleich](../../tools/task0032-last-search.py) übernimmt alle 65 Bytes je Eintrag, die Indizes, die E-Richtung und den ECMP-Rest. Die zwei Einträge erzeugen insgesamt 12 X- und 13 E-Impulse. Die Port-, Timer-, Empfangs- und Nebenlastphasen außerhalb dieser Übergabe bleiben vorgegeben. Die Übertragung der RF2000-Einträge auf weitere Boards ist ein Belastungsvergleich. Sie belegt keine vollständige Vorgeschichte auf diesen Boards.

Auf #2947 verliert der RF2000 trotz anfangs leerem Empfangspuffer jeweils Byte 3 aus vier Bytes im Abstand von 640 Takten. Die drei Kontrollen halten Empfangs- und Timer1-Phase beim Wechsel des Programms fest.

| Übergang | Timer1-Phase | Erstes RXC | Takte bis zum Lesen | Empfangene Indizes |
|---:|---:|---:|---:|---|
| 1335 | 2481 | 262111 | 1594 | 0, 1, 3 |
| 1344 | 2681 | 262116 | 1681 | 0, 1, 3 |
| 1353 | 2881 | 262133 | 1691 | 0, 1, 3 |

Die Suche protokolliert je Timer1-Phase alle möglichen RX-Auswahlzeitpunkte vor dem ersten Byte. Nur der Abschnitt ab 617 Takten nach der letzten fallenden X-Flanke bis zum ersten Leerlaufeintritt ist abgedeckt. Im Vordergrund steht jeweils ein NOP nach RETI. Der ungünstigste Zeitpunkt wird pro Board, Profil und Last mit vollständigem Empfänger, FIFO, Ring und vier wirklichen Byteereignissen nachgespielt. Das Maximum für das erste Byte begrenzt keine beliebigen Folgebytes. Die [unabhängige IRQ-Auswertung](Task0032-H3-irq.md) dokumentiert weitere Grenzen.

Offen bleiben die zeitlichen Vergleiche der neuen Programme und die gemeinsame Last. Keine Hardwarefreigabe.