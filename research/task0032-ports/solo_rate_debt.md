# Solo · Richtungswechsel und Extruderwartezeit bei fünf Taktvarianten

**Die Variante mit dem kürzesten Übergang bei 275 ms hat die längste spätere Wartezeit am Extruder.** Bei `pairlead` folgen die beiden X-Flanken von N237 und N238 im Abstand von 7.099 Takten. Innerhalb von N238 wartet eine positive E-Buchung 59.988 Takte auf die zugehörige Flanke. Davon vergehen 56.841 Takte, bis eine zweite Anforderung vorliegt und die Richtung gewechselt werden darf.

## Buchungen und Flanken

Der [zweite Lauf](solo_rate_debt.py) erfasst anstelle der Planerwerte die Speicherzugriffe des Extruderausgangs. Abgesehen von diesen getrennten Beobachtungen müssen die vollständigen Daten mit den [gebundenen Fahrten](solo_rate.md) übereinstimmen. Der [Prüfer](solo_rate_debt_check.py) verwendet denselben [Abgleich von Grundschritten, Vorhalt und E-Ausgang](solo_feed_debt.md) wie für die Referenz. Die Grundschritte werden geometrisch nachgerechnet, der jeweilige Advance-Vorhalt wird aus den Schreibzugriffen übernommen. Im Terminaltext der Simulation verweist die pauschale letzte Debug-Zahl für `pairlead` noch auf die alte Adresse. Die verwendeten Zustandsproben lesen `UsbSerial::lossFlags_` am verschobenen Symbol `0x660`. Der Prüfablauf gleicht außerdem alle gelesenen Bytes mit den gesendeten Daten ab.

Jedes Feld nennt zuerst den Strom ohne Pause und danach den mit 275 ms vor N238. „Aufgehoben“ zählt Anforderungen, die vor ihrer Ausführung durch eine Gegenbuchung ausgeglichen wurden. Die Summe der Buchungsbeträge ist die Pulszahl plus der doppelten Zahl solcher Aufhebungen. Die letzte Spalte misst die Zeit zwischen Anforderung und Puls nach dem ersten Schritt einschließlich einer eventuellen Wartezeit auf die Richtungsfreigabe.

| Bild | E-Pulse beider Richtungen | Aufgehoben | Offene Schritte | Längste spätere Wartezeit in Takten |
|---|---:|---:|---:|---:|
| #2995 | 910 / 936 | 18 / 23 | −2…2 / −2…2 | 35.998 / 39.293 |
| cruise | 910 / 926 | 18 / 22 | −2…2 / −2…2 | 36.179 / 35.963 |
| triple | 912 / 934 | 19 / 24 | −2…3 / −3…3 | 36.408 / 51.772 |
| early | 910 / 934 | 19 / 24 | −2…2 / −2…2 | 36.339 / 39.384 |
| pair | 912 / 928 | 19 / 23 | −2…2 / −2…2 | 36.085 / 37.192 |
| pairlead | 912 / 918 | 20 / 25 | −2…3 / −2…3 | 36.076 / 59.988 |

Alle zehn neuen Fahrten erreichen 896 Nettoschritte. Bei `pairlead` steigt der höchste beobachtete Vorhalt von 22 auf 23 Schritte. Die erste Anforderung bleibt in den neuen Fällen bis zu 1.099.028 Takte offen. Ab tatsächlicher Bedienbarkeit vergehen maximal 5.466 Takte bis zum Puls. Der kleinste Pulsabstand ist 2.553 Takte, die kürzeste Zeit zwischen Richtungswechsel und Anstieg 2.753 Takte. Je zehn einzeln veränderte Daten müssen pro Fahrt abgewiesen werden. Die [Bediengrenzen von #2995](solo_booking.md) dienen bei diesen anderen Bildern ausschließlich dem Vergleich.

## Der längste spätere Fall

Bei Takt 148.677.087 steht die Richtung noch auf rückwärts. Für einen Richtungswechsel mit Advance vor dem Leeren müssen mindestens zwei gleichgerichtete Schritte ausstehen. Der Prüfer fordert die folgenden Ereignisse innerhalb der Bewegung N238. Beide Buchungen kommen aus Timer1. Zwischen ihnen ist kein Eintritt in Timer0 COMPA zu sehen.

| Takte seit erster Buchung | Ereignis | Offene Schritte nach der Buchung |
|---:|---|---:|
| 0 | Erster positiver Grundschritt | 1 |
| 56.841 | Zweiter positiver Grundschritt | 2 |
| 57.232 | DIR auf vorwärts | 2 |
| 59.988 | Erste steigende STEP-Flanke | 2 |
| 59.992 | Erste Abbuchung | 1 |
| 62.548 | Zweite steigende STEP-Flanke | 1 |
| 62.552 | Zweite Abbuchung | 0 |

Die 59.988 Takte entsprechen 3,74925 ms. Vom zweiten Schrittauftrag bis zum Wechsel von DIR vergehen 391 Takte, danach bis STEP weitere 2.756. Die ganze Wartezeit als Verzögerung des Timer0-Dienstes zu werten würde den Anteil der Richtungsregel übersehen. Für eine Änderung der Regel fehlt weiterhin ein belastbarer Vergleich von Vorlauf, Rückpulsen und Flankenabständen.

## Reguläre IRQ-Prüfung

Die [Kontrolle der drei weiteren Bilder](solo_pair_inventory.py) erwartet ausdrücklich die Ablehnung durch die unveränderte Inventur von `22defc36`. Bei `early` ist wie bei [`cruise` und `triple`](solo_cruise_host.md) der erste alte Anker `queuedOnRamp=false` nicht mehr vorhanden. Die Paarvarianten scheitern bereits bei der Analyse der Wiederherstellung des Statusregisters. Der Compiler speichert es an `Y+1`, ruft `revokeObservationLocked` auf und liest es anschließend mit LDD zurück. Der Prüfer kann den Wert beim OUT an `0x1b436` beziehungsweise `0x27806` nicht zuordnen. Das Skript kontrolliert die Bytes dieser Sequenz und separat die drei veralteten Quelltextanker. Es bescheinigt weder die Korrektheit aller Pfade noch eine geschlossene Zeitgrenze.

## Wiederholung

Die [Taktversuche](solo_rate.md#wiederholung) und [booking.json](solo_e_levels.md) vorbereiten. `CHECKER` bezeichnet den Stand `22defc36`. Die Ergebnisordner der früheren Läufe unverändert lassen.

```sh
set -eu
for name in cruise triple early pair pairlead
do
    b="$g/$name"
    pypy3 -B "$R/solo_rate_debt.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-debt"
    case "$name" in
        cruise|triple) set -- "$b-feed" "$b-ramp" "$b-long" ;;
        *) set -- "$b-suite"
           python3 -B "$R/solo_pair_inventory.py" "$CHECKER" "$b" ;;
    esac
    python3 -B "$R/solo_rate_debt_check.py" "$out/booking.json" "$b" "$b-debt" "$@"
done
```
