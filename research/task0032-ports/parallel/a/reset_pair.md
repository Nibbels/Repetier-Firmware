# X44 · Neustart und Watchdog bei veränderter Programmgröße

[reset_pair.py](reset_pair.py) verwendet die bisherigen
[Resetpfade](../../solo_pair_audit.py), [Marker](../../solo_pair_audit_marker.py)
und [Watchdog-Verläufe](../../solo_pair_audit_watchdog.py).
Die Lageänderung wird getrennt für main, Konstruktor, Fehlerspeicher,
Thermostop, Vektoren und Datenanfang ermittelt. Die Größen der
ausgewerteten Funktionen und die Datenlänge bleiben Prüfbedingungen.
Bootloader und Werkzeuge stammen aus dem alten Original #1436.
Der Paarlauf verlangt den identischen Bootloader auch im neuen
Native-Archiv, die passende Arduino-Summe im Bildvergleich,
dieselbe Build-ID sowie zwei extern vorgegebene ZIP-Summen.

**Kontrolllauf** mit #3000 / #1436 und `--reset-only` je Bauweg
16 Monitorzugänge und 16 WDRF-Rückwege, 23.475 Befehle bis main.
5.594 statische Bytes stimmen überein. Je elf Störungen des
Neustarts und elf der Markerprüfung werden verworfen. Die Marker
werden wie im ursprünglichen Prüfer über alle 32-Bit-Inhalte
und die betrachteten Ursachenklassen abgedeckt.

**Lokaler Probelauf** inklusive Z-Hub mit ELF
`dff63d08a51d25c4f616322ef746b878e3ede95bba787fe51f86640cdae01747`.
Das Modell erkennt in jedem Verlauf den Watchdog und sperrt die Ausgabe.
Alle 127 Bytes kommen ohne Überlauf an. Der EEPROM-Inhalt bleibt gleich.
Der neue Konstruktor liegt bei 0x3b288. Initial werden 352 Bytes
geschrieben. X44 wechselt von Off auf Auto. Der vorbereitete
EEPROM-Satz vor den drei WDRF-Verläufen hat SHA-256
`89cf95abae8575a674a2d9cdf9178e9f142b44c60f4a2d86cd9466761a173aa6`.

| Erste Eingabe | Erstes Byteende ab Start | Maximum des RX-Rings | Größtes Lesealter ab Byteende |
|---|---:|---:|---:|
| enable | 8.753.436 | 127 | 88 |
| check | 10.338.000 | 122 | 356 |
| loop | 10.342.953 | 122 | 340 |

Zeiten in CPU-Takten. Der Pilot verwendet die alten Timer1-Tore
als Strukturprüfung. Er belegt weder einen CI-Status noch eine
Rückkehr auf dem Gerät. Die gemessenen Fälle ersetzen keinen
Nachweis beliebiger Reset- und Drahtverläufe.

Für einen neuen Paarlauf unter Linux PyPy 3.11 mit aktiven Assertions
und NetworkX 3.4.2 verwenden. Zuerst Checkout 35798809 für die
EEPROM-Vorbereitung, #2992, #1436 und avr-objdump mit den benachbarten
Werkzeugen. Danach `--pair`, getesteter Commit, SHA-256 beider
Archive und die beiden Archive in der Reihenfolge Arduino, Native.
Ohne `--reset-only` erfolgt zusätzlich je ein vollständiger Durchlauf
aller drei Eingaben auf beiden Programmen. Der Diagnosemodus
`--pilot` erhält stattdessen #3000 und ein lokales Board-Verzeichnis.
