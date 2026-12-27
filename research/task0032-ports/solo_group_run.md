# Solo · Schritte innerhalb desselben Timer1-Aufrufs

**Bei diesen drei Gruppengrößen kostet das Warten im Interrupt mehr Rechenzeit als die eingesparten Aufrufe.** Die hier gemessene Variante mit vier Schritten und E fährt den konstanten Teil der 20-mm-Strecke um 12,8 % schneller. Gleichzeitig steigt die Eigenzeit von Timer1 von 2.565.607 auf 2.861.578 Takte. Für alle Arbeit außerhalb der Interrupts bleiben dort 115.100 statt 798.231 Takte.

## Versuch

Der [Generator](solo_group_build.py) kopiert Repetier und tools des sauberen Standes `1b16d032` in ein neues Verzeichnis. Er baut mit dem vorhandenen Arduino-Bauweg einschließlich Recovery und LTO16 ausschließlich lokale RF2000-X44-Bilder. Die HEX-Summen stehen im [Beobachter](solo_group_run.py). Es gibt keine Änderung eines Produktivschalters und keinen neuen Parameter am Gerät.

- `1a` ist die unveränderte [Referenz](solo_ramp.md) aus #2995. `2a` bis `4a` sind die lokalen Wiederholungen mit `plain`. Die Obergrenze ist jeweils die erste Ziffer. Das Gegenstück mit `prefix` verwendet die [gesondert geprüften Vorlaufzeiten](solo_group_prefix.md).
- `plain` wartet frühestens bis zur abgelesenen Ankerzeit plus voller Periode. Erst danach beginnt der nächste Schrittpfad. `prefix` zieht bei der inneren Wiederholung 120 Takte ohne E bzw. 200 mit E ab. Auf dem äußeren Weg zieht es bei 1.024 bis 1.280 Takten Sollperiode 320 ab. Nach jedem ausgeführten Schritt gilt wieder der tatsächlich beobachtete Anker.
- Nur ein abgeschlossener X-Schritt im Inneren desselben Queue-Eintrags mit wiederverwendbarer Periode bis 1.280 Takte kann wiederholen. Keine Y- oder nominelle Z-Bewegung. Keine offene Z-Korrektur beim Wiederantritt. Die innere Wiederholung endet spätestens nach 128 Warteprüfungen je Übergang. Der Timer bleibt selbst maskiert, mit drei NOP zwischen SEI und CLI in der Warteprüfung.
- Jede Wiederholung durchläuft die Schrittzulassung, den E- und XYZ-Pfad, die Korrekturprüfung, die Vorhaltberechnung und die erneute Entscheidung über die Profilperiode. Die offenen Fragen zu Bremsen, Freigaben, Timerüberläufen und zu verschiedenen Ankunftsfolgen gelten weiterhin. Die [notwendigen Kosten auf #2995](solo_group_floor.md) werden nicht auf die veränderten Programme übertragen.

## Erster Vergleich ohne Vorlaufabzug

Geschwindigkeit in mm/s über die 2.070 Abstände der [drei Rampen](solo_ramp.md). Eigenzeit und verbleibende Zeit beziehen sich auf das **gleiche Zeitfenster zwischen zwei X-Flanken** der einteiligen E-Fahrt. Am Rand wird nur der überlappende Teil eines Aufrufs gezählt. Der letzte Wert gibt die größte Dauer eines vollständigen beteiligten Timer1-Aufrufs einschließlich verschachtelter Dienste an.

| Bild | Flash in Byte | Ohne E | E | E geteilt | Takte gesamt mit E | Timer1 eigen | Außerhalb aller IRQ | Längster Aufruf |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1a | 247.996 | 64,38 | 58,45 | 58,44 | 3.718.457 | 2.565.607 | 798.231 | 2.396 |
| 2a | 248.492 | 68,62 | 61,14 | 61,07 | 3.554.894 | 3.003.307 | 210.162 | 4.447 |
| 3a | 248.316 | 72,91 | 64,72 | 64,69 | 3.358.117 | 2.873.680 | 158.700 | 5.683 |
| 4a | 248.316 | 74,02 | 65,92 | 65,84 | 3.297.375 | 2.861.578 | 115.100 | 6.960 |

Alle vier verwenden 5.594 Byte statisches SRAM. Die separate Rechnung im bisherigen Rampenprüfer nimmt volle Aufrufe zwischen zwei Auswahlen. Für 1a ergibt diese Zählweise 130 eigene Takte weniger, weil der erste Vorlauf 590 Takte braucht und der letzte 720. Keine der beiden Messungen belegt eine maximale Antwortzeit.

## Kontrolle

Der [Prüfer](solo_group_check.py) rekonstruiert aus den GPIO-Flanken alle Positionen einschließlich der fünf negativen Z-Schritte, ordnet jede der 3.048 X-Flanken ihrem Timer1-Aufruf zu und vergleicht jeden Abstand mit dem unabhängigen ganzzahligen Profil. Beim geteilten Auftrag darf ein Aufruf die Segmentgrenze nicht überspringen. Die ursprünglichen Abfragen an festen Programmzählern für #2995 entfallen. Die Messung prüft die physischen Abstände, sie bestätigt nicht sämtliche internen Wurzelwerte in neuen Bildern.

Bei E prüft der Test die beiden Bytes jedes Schreibvorgangs auf Vorhalt und Saldo. Er verlangt 224 Basisbuchungen passend zum X-Raster, maximal 21 Schritte Vorhalt sowie 229 positive und fünf negative Motorpulse. Nach der Bewegung sind sowohl Vorhalt als auch Saldo null. Alle zwölf Fahrten erreichen M114 mit den erwarteten Endständen. Kein Abstand der geprüften Strecke unterschreitet die entsprechende Sollperiode. Die [Gegenproben](solo_group_controls.py) verändern unter anderem Einzelbytes, Schrittzuordnung, Vorzeichen, Positionsmeldungen und Aufrufgrenzen.

## Wiederholung

Die [Referenzfahrt](solo_ramp.md#reproduktion) mit den dort genannten Eingaben und beiden Quellständen vorbereiten. Ergänzend Arduino CLI als `CLI` samt denselben AVR-Werkzeugen und Arduino-Core wie in #2995 bereitstellen. Alle Zielverzeichnisse neu und außerhalb der Checkouts anlegen. Die erzeugten Firmwaredateien dienen nur der Offline-Messung.

```sh
set -eu
mkdir "$out/groups"
g="$out/groups"
for count in 2 3 4
do
    python3 -B "$R/solo_group_build.py" "$CURRENT" "$CLI" "$g/${count}a" "$count" plain
    pypy3 -B "$R/solo_group_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" \
        "$g/${count}a" "$g/${count}a-run"
    python3 -B "$R/solo_group_check.py" "$count" "$g/${count}a-run/"*.json
done
python3 -B "$R/solo_group_check.py" 1 "$out/ramp/dry.json" "$out/ramp/wet.json" "$out/ramp/split.json"
python3 -B "$R/solo_group_controls.py" "$g/2a-run/wet.json"
```

Der Beobachter verzweigt vor N15 aus demselben Kaltstart. Er vergleicht ELF, Symboltabelle, Disassemblierung und das neu aus dem ELF erzeugte HEX, begrenzt die Umordnung von SRAM-Objekten und ordnet die beiden beweglichen Beobachtungen über ihre Namen zu. `minSP` enthält auch Zwischenzustände beim Schreiben des Stapelzeigers. Keine Freigabe für einen Drucker. `releaseProof=False`.
