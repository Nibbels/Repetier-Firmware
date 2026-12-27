# Solo · Wann Advance einen unveränderten Wert überspringen darf

**Auf der langen X-Fahrt entfallen durchschnittlich 22 Timer1-Takte je Schritt.** Der gewonnene Spielraum geht überwiegend an den Hauptablauf. In Verbindung mit der [vereinfachten XY-Rechnung](solo_primary.md) bleiben selbst im günstigsten gemessenen Intervall 1.170 eigene Takte. Das Soll bei 98 mm/s liegt bei 1.072. Beide Versuche bleiben außerhalb der Entwicklungsfirmware.

## Vergleich am gesperrten Lesepunkt

[Der lokale Versuch](solo_lead_build.py) liest `leadSteps_` beim bisherigen gesperrten Zugriff. Stimmen der ganzzahlige Anteil der neuen Anforderung und der gespeicherte Vorlauf überein, bleibt der Wert erhalten. Alle übrigen Fälle durchlaufen weiter die Prüfung von Bruchteil und ausstehenden Schritten.

Eine gleiche Geschwindigkeit reicht für die Abkürzung nicht aus. Bei gehaltenem Vorlauf 4 und einem Ziel zwischen 3 und 4 kann ein neuer Grundschritt die Absenkung auf 3 aufnehmen. Hat Timer0 diesen Schritt bereits ausgegeben, bleibt der Vorlauf bei 4. Die beiden Reihenfolgen sind für 1.493 und 1.523 mit Faktor 163 im [regulären Test](https://github.com/Nibbels/Repetier-Firmware/blob/22defc3618ba3445c4eafe324529fe8e9aa73f17/tools/task0032/advance-potential-replay.py) festgehalten.

Der [Hostvergleich](solo_lead_host.py) prüft 6.914.053 Aufrufe je klassischem und geändertem Header, jeweils mit und ohne Aufzeichnung der Schreibvorgänge. Dazu gehören 1.540.377 Gleichheiten und 1.310.653 gehaltene Bruchteile. 512 Abläufe über 64 Phasen enthalten ein oder zwei Grundschritte, die Reihenfolge der Timerbedienung, vollständigen Abbau und eine Drucksperre mit erneuter Freigabe. Sieben fehlerhafte Varianten werden abgewiesen.

## Gemessene Schritte auf RF2000-X44

Der Vergleich verwendet je einen physischen Schritt pro Aufruf ohne Vorziehen des nächsten Vergleichstermins. `lead` ändert nur den oben beschriebenen Zugriff, `both` zusätzlich die XY-Rechnung. Geschwindigkeiten in mm/s im selben Fenster wie bei [plain](solo_primary.md#bewegung-mit-e). Auf 20 mm mit E sind es netto 224, auf 80 mm netto 896 Pulse. Der größte Vorlauf beträgt 21.

| Bild | 20 mm ohne E | 20 mm mit E | 20 mm geteilt mit E | 80 mm mit E | Timer1 eigen auf 10.190 Abständen | Kleinster Eigenanteil |
|---|---:|---:|---:|---:|---:|---:|
| #2995 | 64,38 | 58,45 | 58,44 | 58,46 | 12.627.262 | 1.229 |
| plain | 66,44 | 59,77 | 59,76 | 59,74 | 12.250.232 | 1.192 |
| lead | 64,38 | 58,54 | 58,44 | 58,48 | 12.403.082 | 1.207 |
| both | 66,44 | 59,74 | 59,71 | 59,74 | 12.026.052 | 1.170 |

Die Summe vom X-Anstieg bis zum Verlassen des Aufrufs fällt von 6.516.294 auf 6.292.114 Takte. Die Summe vom nächsten Eintritt bis zur X-Flanke bleibt bei 6.110.968, mit vereinfachtem XY bei 5.733.938 Takten. Die beiden Einsparungen addieren sich im beobachteten Abschnitt auf 601.210 Takte. Es fehlen noch 1.102.372 Takte allein für Timer1. Die Zeit außerhalb der Interrupts steigt beim Vergleich von `plain` und `both` von 3.945.636 auf 4.168.214 Takte.

Bei 256 kurzen Bewegungen steigt die Zahl der E-Rückschritte ohne Sendepause von sieben auf neun in `both`. Die zusätzlichen Pulse liegen kurz vor N45 und während N73. Der [Vergleich der Nachschubregeln](solo_growth.md) verwendet dieselben Messfenster.

## Reguläre IRQ-Prüfung

Der [Prüfer aus 22defc36](https://github.com/Nibbels/Repetier-Firmware/blob/22defc3618ba3445c4eafe324529fe8e9aa73f17/tools/task0034/timer1_path_budget.py) erkennt die bisherige und die vereinfachte Form des Y-Einstiegs. Die zuvor berichtete Ablehnung durch den älteren Prüfer bleibt reproduzierbar. Mit dem neuen Prüfer bestehen `plain`, `prefix`, `lead` und `both` mit 38.266, 33.458, 38.299 und 38.311 Timer1-Zuständen. Das ist eine Inventur und kein gemeinsamer Fristnachweis.

## Wiederholung

[Die beiden XY-Bilder](solo_primary.md#reproduktion) vorbereiten. `CHECKER` zeigt auf den Hauptzweig zum Commit `22defc36`. `CURRENT` bleibt bei `1b16d032`. Die Verzeichnisse der neuen Versuche müssen frei sein.

```sh
set -eu
for mode in lead both
do
    b="$g/xy/$mode"
    python3 -B "$R/solo_lead_build.py" "$CURRENT" "$CLI" "$b" "$mode"
    for job in ramp long 0 275
    do
        pypy3 -B "$R/solo_primary_run.py" "$job" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-$job"
    done
    python3 -B "$R/solo_primary_check.py" "$mode" "$OBJDUMP" "$b" "$b-ramp" "$b-long" "$b-0" "$b-275"
done
python3 -B "$R/solo_lead_host.py" "$CURRENT" "$g/xy/lead/source"
python3 -B "$R/solo_lead_inventory.py" "$CHECKER" "$g/xy/plain" "$g/xy/prefix" "$g/xy/lead" "$g/xy/both"
```

Der [Inventuraufruf](solo_lead_inventory.py) lädt die regulären Werkzeuge unverändert. [Ausführung](solo_primary_run.py) und [Auswertung](solo_primary_check.py) binden HEX, Maschinencode und beide Zugriffe auf die Belegung der Warteschlange. `releaseProof=False`.
