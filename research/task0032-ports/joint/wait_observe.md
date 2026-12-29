# X44 · Serielle Ausgabe und Bewegungszustand gemeinsam aufzeichnen

[Der Beobachter](wait_observe.py) ergänzt die vier [Fahrten mit
Sendepause](../solo_endpoint_print.md#sendepause-vor-n238) um eine
separate Datei je Fahrt. Der unveränderte Host mit fünf offenen
Paketen bestimmt die nächste Sendezeit aus dem Ende des letzten
Antwortbytes. Ein fünfter Lauf verwendet direkt den bisherigen
Binärhost ohne zusätzliche Beobachtung.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions. `FW` bezeichnet
den Quellstand von #2995, `NEW` das unveränderte Archiv #2992 und
`ARDUINO` das Archiv #2995. Bootloader und AVR-Objdump stammen aus
[demselben Arduino-Paket wie im Referenzlauf](../solo_endpoint_print.md).
Das Ausgabeverzeichnis muss neu sein und außerhalb des Repositorys liegen.

```sh
set -eu
mkdir "$out"
python3 -B solo_endpoint_audit.py prepare "$ARDUINO" "$out/app"
for mode in binary 0 200 275 500
do
    python3 -B joint/wait_observe.py "$mode" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out"
done
python3 -B solo_endpoint_pause_check.py "$out/binary.json" "$out/pause-0.json" "$out/pause-200.json" "$out/pause-275.json" "$out/pause-500.json"
python3 -B -m unittest joint.wait_observe_test
```

Der abweichende Eingabeweg betrifft allein die synthetische EEPROM-Bank.
Der Prüfer übersetzt [joint_bank.cpp](../joint_bank.cpp) gegen die vier
benötigten, mit #2992 archivierten Header. Ohne die jeweils erste
geprüfte `#line`-Zeile muss jeder mit der entsprechenden Datei aus
#2995 bytegleich sein. Der Compiler erhält die vollständigen Dateien aus
#2992. Die Eingangsbank nach der simulierten Bedienung, das Archiv,
das C++-Programm und die resultierende Bank sind über SHA-256 gebunden.
Die Firmware läuft aus dem geprüften #2995-Programm. Die EEPROM-Bank
bleibt im Arbeitsspeicher der Simulation.

## Bedeutung der Aufzeichnung

Jede Zeile im JSON-Array der `.obs`-Datei enthält Takt, Programmzähler,
Schreibadresse, Wert, TX-Kopf, TX-Ende, Belegung der Bewegungsqueue
und die beiden Bytes des aktiven Zeigers in Little-Endian-Reihenfolge.

* Bei Schreibzugriffen sind die letzten fünf Felder der Zustand vor
  dem Schreiben. Der Interpreter hat den Programmzähler bereits
  weitergestellt. Die neue Kopfposition bei `0x066a` veröffentlicht
  Zeichen. Erst ein Schreiben an `0x00c6` übergibt ein Byte an UDR.
  Schreibzugriffe auf `0x168b/c` zeigen die einzelnen Zeigerbytes.
* Die Adresse −1 kennzeichnet eine Befehlsgrenze vor der
  Interruptauswahl. Beobachtet werden der Eintritt in `keepAlive`,
  IN und CLI der Heizfreigabe sowie CLI im Timer1 bei `0xec26`.
  Eine Unterbrechung kann dieselbe Grenze zweimal sichtbar machen.
  Weder ein Aufruf noch eine zusätzliche Ausgabe dürfen allein aus
  der Anzahl dieser Zeilen abgeleitet werden.

Die Aufzeichnung misst Modellzeiten. Sie enthält keine elektrischen
Messwerte und gibt den Drucker nicht frei.
