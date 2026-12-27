# Solo · Erste Timer1-Öffnung auf 13 vollständigen Fahrten

**Alle 194.634 aufgezeichneten Timer1-Aufrufe müssen die erste Öffnung bei `0xe7a0` erreicht haben.** Auch beim Fehlversuch mit festgehaltenem X-Schalter war kein vorzeitiger Rückweg möglich. Damit ist die Eintrittsbedingung der [Timer0-Rechnung](solo_timer_carry.md) für diese Modellspuren geklärt.

| Modellfahrten auf RF2000-X44 | Timer1-Aufrufe | Eingeschobene Dienste | Kürzeste Eigenzeit mit Eintritt in Takten |
|---|---:|---:|---:|
| Sieben M400-Fälle einschließlich Gegenproben | 90.956 | 24.220 | 540 |
| ASCII mit einer und mit beiden Kalibrierkennungen | 26.980 | 7.942 | 550 |
| V2 mit 0, 200, 275 und 500 ms Sendepause | 76.698 | 46.644 | 550 |

## Wie sich der Eintritt feststellen lässt

Die [verknüpfte Analyse](solo_timer_carry.py) prüft in `pending_advance_gate` den Timer1-Kontrollfluss nach Entfernung des ersten SEI bei `0xe7a0`. Alle 280 dann vom Einstieg aus noch erreichbaren Zustände haben I gelöscht. Wer vorher zurückkehrt, kann daher keine anderen Dienste aufnehmen. Das betrifft sowohl die Notverriegelung als auch die mechanische Sperre im Timer1-Vektor von HAL.cpp. Für **alle** Rückwege ohne Öffnung weist der CI-Bericht höchstens 296 Rumpftakte einschließlich RETI aus. Mit zehn Takten für Eintritt und Vektorsprung sind das höchstens 306. Der Timer1-Vektor hat keine EEPROM-Steuerzugriffe.

[Der Beobachter](joint_start.py) protokolliert je Aufruf Fälligkeit, tatsächliche Auswahl und Rückkehr. Die Rechnung beginnt bei der Auswahl. Sie verwirft überlappende Aufrufe desselben Vektors und unvollständig eingeschlossene Dienste. Die Zeiten aller eingeschobenen Vektoren werden abgezogen. Selbst das kleinste Ergebnis von 540 Takten bei `level` liegt strikt über 306. Zwei Gegenproben erreichen genau 306 Takte, einmal unmittelbar und einmal erst nach Abzug eines RX-Dienstes. Der Prüfer lehnt beide ab.

## Wiederholung und Grenzen

[solo_timer_entries.py](solo_timer_entries.py) benötigt Python ab 3.11 mit aktiven Assertions. Das erste Argument ist das vollständige Arduino-Archiv #2995. Danach folgen die sieben JSON-Ausgaben der [M400-Fahrten](solo_endpoint.md) in beliebiger Reihenfolge und dann die [Druck- und Pausenspuren](solo_endpoint_print.md) in der Reihenfolge `hotend`, `both`, `binary`, Pause 0, 200, 275 und 500 ms. Der Prüfer wiederholt die vorhandenen Fahrtprüfungen. Die erste Binärfahrt dient als Referenz für den identischen Nullpausenlauf und zählt einmal. Eine gemeinsame Prüfsumme bindet die vollständigen Interruptfolgen an die ausgewerteten Fälle.

Die Laufzeiten erlauben eine Aussage zu den abgeschlossenen Aufrufen in diesen Modellläufen. Sie ersetzen weder den Nachweis für andere Phasen oder abgeschnittene Teilspuren noch die übrigen Voraussetzungen zur E-Uhr und zum Registerbesitz. Die Rechnung trifft keine Aussage über die Gesamtantwortzeit beliebiger Timer1-Aufrufe. `releaseProof=False`.
