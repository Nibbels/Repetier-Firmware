# Solo · Was der Empfangspuffer über den Nachschub verrät

Bei derselben Pause von 275 ms vor N238 läuft der Bewegungspuffer in der Referenz #2995 nur dann leer, wenn der Sender jeweils höchstens einen unbestätigten V2-Befehl zulässt. Mit zwei offenen Befehlen bleibt der Puffer belegt. Trotzdem entstehen drei lange X-Abstände hintereinander.

| Höchstens offene Befehle | Unverbrauchte Bytes bei N233 bis N237 | Bewegungen bei Vorbereitung N238 bis N240 | X-Abstände vor N238, N239, N240 in Takten |
|---:|---|---|---|
| 1 | 22, 22, 22, 22, 0 | 0, 1, 2 | 115.059, 49.151, 48.965 |
| 2 | 44, 44, 44, 22, 0 | 1, 2, 2 | 49.279, 49.051, 49.875 |
| 5 | 88, 66, 44, 22, 0 | 3, 3, 3 | 49.214, 49.214, 7.376 |

Der [Beobachter](solo_credit_observe.py) liest die beiden Zeiger des UART-Empfangspuffers beim Eintritt in `prepareCheckedMove`. Der [Prüfer](solo_credit_check.py) berechnet die erwarteten Positionen unabhängig aus den empfangenen Bytes und den verbrauchten Paketen. Die Bewegungsspalte enthält die tatsächliche Belegung. Beim Wiederanlauf kann die Zahl für die Planung bereits vier vorgesehene Anlaufeinträge enthalten. Die [späteren Belegungsprüfungen](solo_dual_cost.md) können wiederum weniger Einträge vorfinden.

Ohne Pause stehen vor N233 bis N237 jeweils 22, 44 oder 110 Bytes bereit. Bei hohem Füllstand und aktiver Schätzung vor N233 gibt es schon bei laufendem Nachschub einen Stand von 19 Bytes mit einem offenen Befehl und 41 bzw. 42 mit zwei. Ein fester Bytegrenzwert oder ein einmaliger Rückgang würde die Sendefenster verwechseln. Die Firmware behält ihre bisherige Trennung von Transport und Bewegungsplanung.

Bei 0 und 200 ms läuft keine der drei Varianten vorzeitig leer, bei 500 ms jede. Alle 12 Folgen enthalten je 5.734 empfangene Bytes, 9.174 X-Anstiege und netto 896 E-Schritte. Die 3.072 Momentaufnahmen stimmen mit der unabhängigen Rechnung überein. Für fünf offene Befehle stimmen die gemeinsamen Felder mit den [vier Vorhaltspuren](solo_gain.md#wiederholung) überein. Die übrigen beiden Fenster sind zusätzliche Ausführungsbeispiele, keine allgemeine Zeitgarantie.

## Wiederholung

Dieselben Eingaben wie bei der Vorhaltprüfung und einen neuen Ordner verwenden. `releaseProof=False`.

```sh
set -eu
pypy3 -B "$R/solo_credit_observe.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/reference" "$g/credits"
python3 -B "$R/solo_credit_check.py" "$g/credits" "$g/gain"
```
