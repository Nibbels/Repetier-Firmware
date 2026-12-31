# X44 Solo · Vier Modellfahrten auf Arduino #3000

**Alle vier vollständigen Rohspuren stimmen bytegenau mit [Arduino #2995](solo_focus.md) überein.** Der [Prüfer](solo_focus_pair.py) führt das verknüpfte X44-Programm aus #3000 aus. Damit gelten die beobachtete Reparatur von N91, die zwei Leerläufe vor N58 und die [CPU-Zeiten](solo_focus_cpu.md) auch für diese Fahrten auf #3000. Die Aussage umfasst weder Native #1436 noch einen physischen Druck.

| Profil | Letzter Takt | Einzelne Flash-Lesezugriffe einschließlich Vorlauf |
|---|---:|---:|
| steady | 214.081.517 | 127.453 |
| pause | 225.360.821 | 127.872 |
| fault | 214.064.339 | 127.495 |
| aligned | 225.026.195 | 127.873 |

Wie im [statischen Vergleich](transfer.py) unterscheidet sich im Flash genau ein Byte. In `Com::tFirmware` wechselt die letzte Tagesziffer von `Dec 27` zu `Dec 28`. Bei `0x1191` liegt kein vom Modell dekodierter Befehl. Die Instruktionen, Symbole und SRAM-Startwerte stimmen überein. Ab dem Einbinden des Bootloaders bricht der Versuch bei jedem indizierten Lesezugriff auf diese Adresse ab. Das trat weder im gemeinsamen Start noch in den vier Profilen auf.

Die Gegenprobe führte `LPM` bei `0x53ec` und `ELPM` bei `0x50de` aus #3000 einzeln mit drei Z-Adressen aus. Beide lasen die Nachbarbytes und stoppten auf der geänderten Ziffer. Auch ein übergreifender Ausschnitt wurde abgewiesen. Ein tatsächlicher Abruf der Datumszeile durch M115 ist vom Ergebnis ausgenommen.

## Wiederholen

Ab `research/task0032-ports` unter Linux mit PyPy 3.11.13 und aktiven Assertions. Die [vier Referenzspuren und Eingaben](solo_focus.md#wiederholen) weiterverwenden. `CANDIDATE` bezeichnet das Originalarchiv #3000. Die fünf EEPROM-Header aus `35798809` stimmen mit `1b16d032` überein und werden auch gegen #2992 geprüft. Beim gemessenen Vergleich teilten sich die vier Profile je Stand ihren Vorlauf bis Takt 120.503.505 unmittelbar vor N15. Bei #3000 liefen zuerst `steady` und `pause` parallel, danach `fault` und `aligned`.

```sh
set -eu
pypy3 -B -m joint.solo_focus_pair "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$ARDUINO" "$CANDIDATE" "$out" "$out/candidate"
python3 -B -m joint.solo_focus_cpu "$out/candidate" > "$out/cpu"
sha256sum "$out/cpu"
python3 -B -m joint.solo_focus_negative "$out/candidate"
```

Die [CPU-Auswertung](solo_focus_cpu.py) prüft alle vier Rohspuren per SHA-256 und ruft dabei den [Spurprüfer](solo_focus_check.py) auf. Ihre Ausgabe auf #3000 hat dieselbe Prüfsumme wie auf #2995. Alle 14 absichtlich veränderten Beobachtungen wurden abgewiesen.
