# Solo · Langsamer Nachschub bei wachsender Warteschlange

**Die Begrenzung greift einmal bei N44.** Sie verhindert den zusätzlichen E-Rückschritt nahe N45 auf der vereinfachten XY-Variante. Bei beiden Pausen steigt jedoch die Streuung der Geschwindigkeit, bei 275 ms bleibt jeweils nur ein Eintrag im Puffer. Die Referenz bleibt unverändert.

## Beobachteter Eingriff

[Die Messung der frühen Abschnitte](solo_primary_phase.md) zeigt sieben neu aufgenommene Linien während einer einzigen langen Bewegung. Der [Versuch](solo_growth_build.py) begrenzt den Abfall einer bestehenden Schätzung auf ein Achtel des letzten Werts, wenn die Belegung mindestens 14 beträgt und genau um die Zahl der Intervalle gestiegen ist. Ab 32 gilt weiter die Regel für den tiefen Puffer. Der Zwischenspeicher der Schrittzahl braucht höchstens 192, die vollständige Summe bis 256 bleibt 16 Bit breit. Das zusätzliche Byte für die Anfangsbelegung passt damit in das bestehende Objekt. Die [Hostprüfung](solo_growth_host.md) enthält die Grenzen sowie ein künstlich vorgegebenes Beispiel. Die [Versuche bei geringer Belegung](solo_slow.md) behandeln ein anderes Problem.

Am ausgeführten Zweig im AVR-Modell ergeben sich vor dem Einstellen von N44 folgende Werte. Der [Beobachter](solo_growth_probe.py) liest die beteiligten Register und die gespeicherte Anfangsbelegung, sobald der Prozessor den begrenzten Rückgabepfad betritt. Die beobachteten Läufe ohne Pause stimmen bis auf die zusätzliche Aufzeichnung vollständig mit den normalen Wiederholungen überein. Pro Bild gibt es genau einen Treffer. Die vor dem späteren Sendestopp gemeinsame Spur ist Teil der [vollständigen Prüfung](solo_growth_check.py).

| Bild | Zeitpunkt in Takten | Belegung | Alter Wert | Abzug vor Begrenzung | Abzug nach Begrenzung | Neuer Wert |
|---|---:|---:|---:|---:|---:|---:|
| growth | 123.983.896 | 22 → 29 | 8.522 | 1.701 | 1.065 | 7.457 |
| xygrowth | 121.806.209 | 22 → 29 | 8.811 | 1.747 | 1.101 | 7.710 |

## Gemeinsames Messfenster

Alle Versuche verwenden den gleichen V2-Strom auf RF2000-X44. Gemessen werden 7.709 Abstände vom ersten X-Anstieg von N17 bis zum letzten von N269. Die Streuung ist der Variationskoeffizient von 245 über jeweils acht Linien gemittelten Geschwindigkeiten. Die letzte Spalte zählt alle E-Rückschritte im vollständigen Drucklauf. Die Pause liegt vor N238. Je Spur kommen alle 5.734 Bytes an. In diesen beiden Pausenprofilen gibt es keinen vorzeitigen Leerlauf. Die Spalten enthalten jeweils das Ergebnis ohne Pause und mit 275 ms Pause.

| Bild | X in mm/s | Streuung in % | Kleinste Belegung bis N238 | E rückwärts |
|---|---:|---:|---:|---:|
| #2995 | 30,468 / 28,811 | 11,96 / 16,94 | 39 / 2 | 7 / 20 |
| plain | 31,147 / 29,282 | 12,88 / 18,08 | 39 / 1 | 8 / 19 |
| lead | 30,520 / 28,857 | 12,15 / 17,12 | 39 / 2 | 7 / 20 |
| both | 31,127 / 29,260 | 13,07 / 18,23 | 39 / 1 | 9 / 20 |
| growth | 30,818 / 28,983 | 13,44 / 18,50 | 39 / 1 | 7 / 18 |
| xygrowth | 31,550 / 29,594 | 14,50 / 19,53 | 38 / 1 | 7 / 18 |

`growth` ändert nur die Nachschubregel, `xygrowth` ergänzt die vereinfachte XY-Rechnung. Die [beiden Advance-Versuche](solo_lead.md) verwenden die bisherige Nachschubregel. Das Ergebnis in `xygrowth` trennt zwei Größen, die zunächst gemeinsam schlechter wurden. Ein ruhigerer E-Lauf an einer einzelnen Stelle garantiert keine geringere Streuung des X-Tempos über die Folge.

## Wiederholung

[Dieselben Eingaben wie bei den XY-Versuchen](solo_primary.md#reproduktion) vorbereiten. Die [Hostprüfung](solo_growth_host.md#wiederholung) läuft getrennt. Keine Ausgabe ist ein freigegebenes Druckerprogramm.

```sh
set -eu
for mode in growth xygrowth
do
    b="$g/xy/$mode"
    python3 -B "$R/solo_growth_build.py" "$CURRENT" "$CLI" "$b" "$mode"
    for job in 0 275
    do
        pypy3 -B "$R/solo_primary_run.py" "$job" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-$job"
    done
    pypy3 -B "$R/solo_growth_probe.py" 0 "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-probe"
    python3 -B "$R/solo_growth_check.py" "$mode" "$OBJDUMP" "$b" "$b-0" "$b-275" "$b-probe"
done
```
