# Task0032 · Exakte Perioden bei konstanter Geschwindigkeit

Die [Versuchsbilder](solo_cruise_build.py) behalten einen physischen Schritt pro Aufruf und die bisherige Vergleichszeit bei. `cruise` ändert allein die Prüfung im Warteschlangenprofil von `1b16d032`. `triple` enthält zusätzlich die [XY- und Vorlaufänderungen](solo_lead.md) aus `both`. Beide Bilder sind lokale RF2000-X44-Versuche. Die reguläre Timer1-Inventur weist beide zurück.

| Bild | Flash in Byte | Statisches SRAM in Byte | Timer1-Zustände | HEX SHA-256 |
|---|---:|---:|---:|---|
| #2995 | 247.996 | 5.594 | – | `20daeb0b74b0e431ee7d3003e095a37a9f29a55b68ad650d572967f8d2d4d16d` |
| cruise | 248.000 | 5.594 | 38.358 | `768ea8e524cce8476b96a1333644cdcfa9d27913d532c548bb654f0338a2452b` |
| triple | 248.026 | 5.594 | 38.415 | `953fbd40e878ca1a708e5ececaaf00fc224b6576c0dd11171e45258b6a794cfe` |

## Bedingung und ABI

`armQueuedEnergy` markiert `Cruise` nur bei positiver Zielrate, gleicher Eingangswurzel und exakt erreichtem Zielquadrat. Beide Wurzeln sind dann gleich und die Periode ist `ceil(16000000 / Rate)`. Eine gleiche abgerundete Wurzel genügt nicht. Beispielsweise ergeben 25.001.600 und 25.000.600 jeweils 5.000, doch bis zum Ziel von 25.000.000 muss noch Energie abgebaut werden.

`initializeQueuedEnergy` setzt die Phase bei Eintritt, Wiederholung, Übergang und Wiederaufnahme zurück. Die Bremsgrenze hat Vorrang. `Braking` bleibt bei Zielgleichheit erhalten und schließt die beiden abgeflachten Profile aus. Vor jedem Treffer prüft Timer1 weiterhin Restweg oder Ausstiegsenergie, aktuelle Druckskala und Bremsanforderung.

`QueuedPhase` hat den festen Basistyp `uint8_t`. Die nur in `StepExecutor.cpp` sichtbare Variable ersetzt das Timer1-eigene Bremsbyte. Im verlinkten Bild belegt `queuedPhase` wie zuvor `queuedOnRamp` genau ein Byte. Es gibt keine Änderung an Klassenlayout, Funktionssignaturen oder Warteschlangendaten. Die SRAM-Adressen können sich verschieben. Die Größe der statischen Daten sagt nichts über die Stackreserve bei verschachtelten Interrupts aus.

## Host und Gegenproben

Der unveränderte `current-direct-energy-replay.py` aus `22defc36` besteht für beide Varianten je auf RF1000, RF2000, RF2000v2 und RF2000-X44 als Hostmodell mit UBSan. Pro Konfiguration enthalten sind 732.160 XY-Schritte, 56 Bremsanfragen, 1.440 erneute Aktivierungen ohne Wegfortschritt und sechs stabile Spuren über je 600 Schritte mit Skalenwechsel und Bremsgrenze.

Der [zusätzliche X44-Vergleich](solo_cruise_host.py) prüft 749.469 Entscheidungen pro Variante gegen die bisherige Bedingung. Alle 5.096 Treffer liefern auch bei erzwungener Neuberechnung dieselben Werte. 22 weitere Fälle prüfen beide Primärachsen, Wurzel und Energie, Horizont, Druckwechsel, Bremsung, beide abgeflachten Profile und Ziel null. In zwei Fällen endet eine synthetische Bremsanforderung genau nach dem Erreichen des positiven Zielquadrats. Der alte Pfad hätte die Periode übernommen. Die Phase löst einmal eine Neuberechnung mit derselben Energie und Periode aus. Der [Vorlauftest](solo_lead_host.py) von `triple` weist alle sieben Mutationen ab. `cruise` behält den Originalheader. Die Hostfälle liefern keine Fahrzeitmessung.

## Offene Inventur

Der [Inventuraufruf](solo_cruise_inventory.py) erwartet die Ablehnung durch `irq-mask-cfg.py` aus `22defc36` bei `queuedOnRamp=false`. Genau drei alte Quelltextanker fehlen. Sie betreffen die Initialisierung, das Setzen an der Bremsgrenze und den Zugriff vor dem Abziehen des Energieabfalls. Eine künftige Prüfung der Enum-Variante müsste zusätzlich die Priorität der Bremsphase, die vollständige Trefferbedingung und alle Schreibstellen binden.

Am Graphen des abgewiesenen Aufrufs bestehen separat die unveränderten Helfer für Schleifen, die Grenze eines abgeschlossenen Schritts und die Pfadklassen einschließlich des vier Byte breiten Periodenzugriffs. Die reguläre Inventur endet vor der abschließenden kumulativen Auswertung. Es liegt keine Freigabe vor. `releaseProof=False`.

## Wiederholung

`CURRENT` ist der saubere Stand `1b16d032`, `CHECKER` der Stand `22defc36`. `R` bezeichnet dieses Verzeichnis, `CLI` das eingerichtete Arduino-CLI. `g` zeigt auf ein Arbeitsverzeichnis außerhalb des Firmware-Checkouts. Die Ausgabeverzeichnisse müssen neu sein.

```sh
set -eu
for mode in cruise triple
do
    b="$g/$mode"
    python3 -B "$R/solo_cruise_build.py" "$CURRENT" "$CLI" "$b" "$mode"
    python3 -B "$CHECKER/tools/task0032/current-direct-energy-replay.py" \
        --source "$CURRENT/Repetier" --candidate "$b/source/Repetier" --out "$b-host"
    python3 -B "$R/solo_cruise_host.py" "$CURRENT" "$b/source" "$b-host"
    python3 -B "$R/solo_cruise_inventory.py" "$CHECKER" "$b"
done
python3 -B "$R/solo_lead_host.py" "$CURRENT" "$g/triple/source"
```
