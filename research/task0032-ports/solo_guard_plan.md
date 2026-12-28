# Solo X44 · E als einzige Hauptachse bei aktiven X und Y

**Der reguläre G1-Planer lässt die Geometrie des [lokalen Gegenbeispiels](solo_guard_balance.md) zu.** Die Simulation ab Bootloader erreicht am unveränderten Vierer-Versuch die Schrittzahlen X = 1, Y = 1, Z = 0, E = 3 und bucht schon im ersten Slot den zusätzlichen ECMP-Schritt. Dazu genügen normale ASCII-Befehle in der [Drucksimulation mit synthetischem Mesh](solo_endpoint_print.md). Die Probe setzt keine Bewegungs- oder Kompensationsfelder im RAM ein.

Nach G28, Aufheizanforderung, Z0.2 und X35 E0.5 folgt eine Fahrt auf Z0.3. Nach `G1 E0.714 F400` und M400 stehen X, Y, Z-Motor und Netto-E auf 5.333, 0, 379 und 200. Der entscheidende Befehl ist `G1 X35.006 Y0.006 E0.725 F400`. Der [Prüfer](solo_guard_plan.py) kontrolliert alle 15 Bestätigungen und die empfangenen Bytes. Er liest den tatsächlich aktiven Queue-Eintrag an 0x30ca2 vor dem Kapazitätstest.

| Simulationstakt | Stelle | Beobachtung |
|---:|---|---|
| 131.012.014 | 0x30ca2 | Primärachse 3, drei Slots, XY und E aktiv, ECMP 139.810 Einheiten |
| 131.012.099 | 0x30d86 | E-Saldo 0, ECMP-Rest 8.388.600 |
| 131.012.317 | 0x30f3e | E-Saldo 1, ECMP-Summe 8.528.410 über der Schwelle 8.388.608 |
| 131.248.479 | 0x30ca2 | Zweiter Slot, normalisierter Rest 139.802, beide XY-Pulse folgen hier |

Nach M400 sind es netto vier E-Schritte und je ein X- und Y-Schritt. Die Z-Kompensation ist eingeschaltet. Ziel und Ist liegen während aller drei Slots bereits bei −5. Damit bleibt die Gleichzeitigkeit mit einem fälligen Z-Korrekturimpuls und der kritischen Interruptfolge offen. Die Eingabe prüft die Zulässigkeit im Planer. Druckqualität und Hardware sind nicht Gegenstand der Probe. `releaseProof=False`.

Mit den [lokalen Eingaben](solo_margin.md#wiederholung), FW auf 35798809 und NEW als Archiv #2992, im Verzeichnis der Prüfer ausführen. Das letzte Argument muss ein neuer Pfad sein.

```sh
pypy3 -B solo_guard_plan.py "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/four" "$g/four-plan"
```
