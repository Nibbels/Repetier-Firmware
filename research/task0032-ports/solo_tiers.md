# Solo X44 · Zweistufiger Zuschlag bei F5880 auf dem AVR

**Beide Halte bei 275 ms bleiben bestehen.** Der [Hostversuch](solo_tiers_host.md) mit 32er-Blöcken spart bei F5880 einen Halt. Schon das Verschieben der dortigen Pause um einen Befehl erzeugt stattdessen zwei zusätzliche Halte. Auf dem AVR prüfen wir unabhängig davon die bisherige serielle N238-Folge aus 256 G1. Der geänderte Zuschlag gilt nur bei einer Belegung von 32 bis 37. Ab 38 belegten Plätzen gelten wieder 12,5 %. Bei 32 bis 37 sind es 6,25 % mit ganzzahliger Abrundung des Zuschlags.

## Vier vollständige Fahrten

Der [Prüfer](solo_tiers_check.py) bindet die vier Protokolle an das X44-Bild, prüft die Geschwindigkeiten vor Veröffentlichung und rekonstruiert die geschützten Entscheidungen vor den Übergängen. X bezeichnet das mittlere Messfenster über 7.709 Schritte. Der kleinste Vorrat gilt vor dem geplanten Endauslauf. IRQ-freie Zeit und Abstände sind CPU-Takte.

| Zusatzpause in ms | X in mm/s | Kleinster Vorrat | E rückwärts | Größter X-Abstand | Zeit außerhalb IRQ |
|---:|---:|---:|---:|---:|---:|
| 0 | 30,2707 | 39 | 7 | 5.855 | 14.129.768 |
| 200 | 29,4319 | 14 | 7 | 5.855 | 14.825.139 |
| 275 | 28,6265 | 2 | 19 | 49.429 | 15.437.101 |
| 500 | 25,6869 | 0 | 15 | 3.618.025 | 17.736.444 |

Bei 275 ms sind vor N238 und N239 jeweils zwei Plätze belegt. Die geschützte Entscheidung lässt keinen durchgehenden Übergang zu. Gegenüber den zweimal 49.214 Takten der [Referenz](solo_margin.md) entstehen 48.884 und 49.429 Takte. Ein E-Rückpuls entfällt. Die längste nachfolgende Wartezeit einer anstehenden E-Forderung beträgt 39.114 Takte gegenüber 39.293. Bei 500 ms läuft die Queue leer.

Alle vier Fahrten erreichen nach M400 das erwartete Ergebnis mit 5.734 empfangenen Bytes, 9.174 positiven X-Flanken, Z-Endposition 254 und E-Saldo 896. Je Lauf gehören sieben Gegenproben an der Messung und zehn am E-Verlauf dazu. Die längste beobachtete erste RX-Latenz beträgt 948 Takte, die längste Überlaufquittierung 1.013. Die E-Prüfung verwendet die Dienstbedingungen der Referenz. Eine eigene allgemeine Zeitgarantie für das geänderte Bild bleibt aus.

## Wiederholung

Wie bei den [drei Begrenzungen](solo_margin.md#wiederholung). Der [temporäre Bau](solo_tiers_build.py) belegt für tiers 248.012 Byte Flash und 5.594 Byte statisches SRAM. Die unmodifizierte Timer1-Prüfung umfasst 38.254 Zustände. Für stable und cadence wurden lediglich Vergleichsbilder gebaut, die bereits am Host Gegenbeispiele haben. Sie benötigen 248.272 bzw. 248.290 Byte Flash und je zwei weitere SRAM-Bytes. Alle drei Varianten sind verworfen. `releaseProof=False`.

```sh
set -eu
export SOURCE_DATE_EPOCH=1798372800
python3 -B "$R/solo_booking.py" "$CURRENT" 2995.zip >"$g/booking.json"
for v in tiers stable cadence
do
    python3 -B "$R/solo_tiers_build.py" "$CURRENT" "$CLI" "$g/$v" "$v"
done
python3 -B "$R/solo_tiers_check.py" --inventory "$CURRENT" "$g/tiers"
pypy3 -B "$R/solo_tiers_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/tiers" "$g/tiers-run"
python3 -B "$R/solo_tiers_check.py" "$OBJDUMP" "$g/tiers" "$g/tiers-run" "$g/booking.json"
```
