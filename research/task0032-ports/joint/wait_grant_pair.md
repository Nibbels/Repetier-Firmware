# X44 · Heizfreigabe auf beiden Bauwegen und beiden Datumsständen

**Arduino #2995, Native #1431, Arduino #3000 und Native #1436 liefern
für die [vorbereiteten Heizfreigaben](wait_grant_trace.md) denselben
Bericht.** Je Programm wurden 960 Fälle mit 71.280 Lagen des ersten
Byteendes geprüft. Die 1.092 unterschiedlichen abgerufenen
Befehlsadressen stimmen in den verwendeten Operanden und Flashbytes
überein. Andere Abschnitte der vier Programme können abweichen.

Der [Vergleich](wait_grant_pair.py) prüft die vier archivierten Pakete,
die beiden Quellstände sowie ELF und HEX. Der [Datumsvergleich](../solo_auto_inventory.py)
erfolgt innerhalb jedes Bauwegs. Alle vier Bilder verwenden ihre
eigene Disassemblierung und ihre eigenen Startdaten im Interpreter.
Jeder abgerufene Befehl wird gegen das Arduino-Referenzbild geprüft.
Die unabhängige Kostenrechnung verwendet die Befehle des betreffenden
Bildes. Der Vergleich der Fallfolgen umfasst die Adressen und Zeiten
im Vordergrund und in den Interrupts, die Schrittflanken, den
tiefsten Stackstand, die Register und das Speicherabbild am Ende.

Die [Gegenproben](wait_grant_pair_test.py) prüfen unter anderem eine
fehlende Ausgabe, eine andere Befehlsfolge und geänderte Operanden
bei gleichen Adressen. Mit den [Referenzeingaben](../solo_auto.md#wiederholen)
aus `research/task0032-ports` ausführen. Für die serielle Kontrolle
`--jobs 1` verwenden.

```sh
python3 -B joint/wait_grant_pair.py "$W/source" "$W/2995.zip" "$W/1431.zip" \
    "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_grant_pair_test
```

| Ausgabe mit abschließendem Zeilenumbruch | SHA-256 |
|---|---|
| Je Einzelbild | `e973ad974123ac3cda02f198a6e90de5e277274ffc6cea791d3f47c70de3de0c` |
| Vier Bilder, seriell und parallel | `0c18403d6a32db8e4c436e5f629bc608930e2b02809133d9f1943a30dbeb66f7` |

Die [bisher beobachteten Timer1-Eintritte](../solo_pair_audit_timers.md)
und [Vordergrundstellen](../solo_pair_audit_foreground.md) bleiben
eigene Druckverläufe. Für den hier geprüften Aufruf sind der
Bewegungszustand, die Reservierung und die erste TX-Phase vorgegeben.
Die [statische Prüfung aller fünf Abschaltfälle](wait_finish.md)
bleibt auf die dort genannten Bilder und Voraussetzungen beschränkt.
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
