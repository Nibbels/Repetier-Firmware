# X44 · Welche RX-Abfragen tatsächlich ausgeführt werden

Die Messung betrifft die beiden lokalen Arduino-Bilder `first` (drei Abfragen) und `four` (vier). Jede Zeile umfasst die gesamte Simulation vom Start bis zum Abschluss der Folge mit 256 X/E-Bewegungen bei F5880. Die Sendepause liegt vor N238. Die vier Verläufe teilen sich ihren Anfang. Eine Summe über die Zeilen würde daher Ereignisse vor der Verzweigung mehrfach zählen.

**Die erste Abfrage läuft genau einmal pro Timer1-Aufruf.** Jeder ihrer Treffer führt direkt zu RX (Vektor 25). Nach jedem Treffer läuft die zweite Abfrage und ist jedes Mal negativ. Die dritte und vierte Abfrage werden nie erreicht. A, B, Überlauf und TX gewinnen in diesen Fenstern jeweils nullmal. Bei jedem ersten Treffer sind 33 Takte nach Interruptannahme die UDR-Lesung und nach 82 Takten der gesamte RX-Dienst beendet.

| Bild | Pause (ms) | Test 1 ausgeführt | Test 1 positiv / Test 2 ausgeführt | Eigene Takte | RX-Takte |
|---|---:|---:|---:|---:|---:|
| first | 0 | 18 922 | 6 | 113 574 | 492 |
| first | 200 | 18 920 | 6 | 113 562 | 492 |
| first | 275 | 18 920 | 7 | 113 569 | 574 |
| first | 500 | 19 997 | 8 | 120 038 | 656 |
| four | 0 | 18 912 | 15 | 113 577 | 1 230 |
| four | 200 | 18 908 | 12 | 113 532 | 984 |
| four | 275 | 18 910 | 12 | 113 544 | 984 |
| four | 500 | 19 982 | 17 | 120 011 | 1 394 |

Vor dem ersten Binärpaket entfallen in jedem Verlauf von `first` bereits 9 386 Aufrufe und ein Treffer auf die Startphase, in `four` sind es 9 382 und drei. Ohne Treffer kostet der Block sechs Takte. Bei einem Treffer sind es 13 eigene und 82 RX-Takte. Die vierte Abfrage kann die hier gemessenen Unterschiede zwischen den Bildern nicht durch ihre Ausführung erklären. Für mögliche andere Interruptreihenfolgen bleibt die [statische Pfadprüfung](solo_guard_paths.py) erforderlich. Die acht Läufe liefern keine allgemeine Freigabe.

## Zählung

[solo_guard_hits.py](solo_guard_hits.py) führt [solo_guard_run.py](solo_guard_run.py) mit einem zusätzlichen Beobachter aus. Er verfolgt die tatsächlich ausgeführte Folge ab dem ersten `CLI` bei `0xbdd4` bzw. `0x26902`. Maßgeblich ist Bit 7 des bereits geladenen r24 beim `SBRS`. Ein späterer Wechsel des Hardwareflags kann dieses Ergebnis nicht mehr ändern. Der gewählte Vektor wird bei Annahme unmittelbar vor dem jeweiligen abschließenden `CLI` aus dem Interruptstapel gelesen. Eine Unterbrechung vor dem allerersten `CLI` zählt nicht als Treffer.

Die eigene Laufzeit setzt sich aus einem Takt für das erste `CLI`, sieben Takten pro positiver Abfrage und fünf für eine abschließende negative Abfrage zusammen. Bei ausschließlich positiven Ergebnissen entfällt der letzte Summand. Der Prüfer gleicht für jeden Durchlauf die Summe aus eigener Laufzeit und tatsächlich eingeschobenen Interrupttakten mit der verstrichenen Zeit bis zum gemeinsamen Ausgang ab. Die unveränderten JSON-Verläufe bestätigen alle Timer1-Zuordnungen, Eintritts- und Rückkehrzeiten sowie die jeweiligen UDR-Lesezeitpunkte. Die Werte beschreiben den Prüfblock. Ein Vergleich der Gesamtlaufzeit mit #2995 müsste auch geänderte Befehlslagen, Interruptzeitpunkte und verdrängte Arbeit berücksichtigen.

## Reproduktion

Mit derselben Umgebung wie für [solo_guard_run.py](solo_guard_run.py), den beiden fertigen Build-Verzeichnissen und je einem neuen Zielverzeichnis ausführen.

```sh
"$PYPY" -Bu solo_guard_hits.py "$REF" 2992.zip "$BOOT" "$OBJDUMP" gate/first hits-first
"$PYPY" -Bu solo_guard_hits.py "$REF" 2992.zip "$BOOT" "$OBJDUMP" gate/four hits-four
```

Der Prüfer übernimmt aus [solo_guard_check.py](solo_guard_check.py) den erwarteten SHA-256-Wert über die vier verketteten binären SHA-256-Prüfsummen in Dateinamensreihenfolge. Erst bei Übereinstimmung gibt er `MATCH` und die Zählungen aus. Der Ablauf des vorhandenen CPU-Modells und die vier JSON-Dateien bleiben unverändert.
