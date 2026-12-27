# 0032 H1/F · Startfenster und Erholung

**Entscheidung zu #2995** — Keine Übernahme. Bei `warm` steigen in keinem der sechs Anker die E-Rückpulse, Leerläufe oder inneren Nullraten. Auch die drei Zweitool-Mischprofile halten ihre bisherigen Grenzen. Im Raster gibt es trotzdem 15 Fahrten mit mehr Leerläufen. Bei einer davon lässt sich der zusätzliche Leerlauf allein auf die geänderte Nachschubschätzung zurückführen.

## Vier aufeinander aufbauende Versuche

1. **budget** verwendet für die [kurzen Hostbewegungen](solo_reserve.md) mit N = 2…64 Primärschritten die Dauer `max(t, (3T − 2048·N)/(q+1))` bei q = 0 oder 1. Der Abzug entspricht vier Mindestperioden je Schritt und ist ein Versuchswert. Bei T = 250.000 Takten beträgt die kleinste Untergrenze für q = 1 noch 309.464 Takte. Sie liegt über T. Die Ordnung gegenüber q = 2 bleibt erhalten und ein höheres F kann bei festem Weg und q die Dauer vor der Schrittquantisierung nicht erhöhen.
2. **restart** verwirft zusätzlich bei q = 2 ein erstes Intervall von 16…125 ms, wenn der Messwert nach Abzug der Achtelreserve die aktuelle Bewegung ohnehin zulässt. Dann beginnt die Messung neu. Ein niedrigerer Messwert bleibt im laufenden Fenster. Bei q = 2 entsteht daraus noch keine Startrate.
3. **warm** berücksichtigt auch einen tatsächlich leeren Puffer direkt vor dem Einfügen der vier Anlaufplätze. Für die erste Schätzung übergibt die Vorbereitung ihre vorhandene Entscheidung `warmup`. Die Belegung allein kann vier Anlaufplätze mit vier Bewegungen verwechseln. Die Wartezeiten bleiben erhalten.
4. **recover** übernimmt bei einem höheren Messwert die halbe Differenz statt eines Achtels, wenn alle acht Intervalle zusammen mindestens 125 ms dauern und 4…13 Plätze belegt sind. Die Anstiegsgrenze bei 32…39 Plätzen bleibt bestehen.

## Was die kurzen Kontrollen übersehen

| Versuch | Mehr / weniger Leerläufe im Raster | Mehr innere Nullraten | Mehr E-Rückpulse | Größtes Zeitplus | Mehr / weniger Leerläufe in den Startphasen |
|---|---:|---:|---:|---:|---:|
| budget | 16 / 76 | 76 | 147 | 30,95 % | 34 / 19 |
| restart | 16 / 76 | 72 | 146 | 30,95 % | 0 / 19 |
| warm | 15 / 236 | 69 | 131 | 30,95 % | 0 / 78 |
| recover | 15 / 236 | 69 | 133 | 24,90 % | 0 / 78 |

- **Zeitpunkt der Schätzung.** Bei 38 Schritten, F600, 20 ms Abstand und 150 ms Zusatzpause nach acht Befehlen erzeugt `budget` fünf Leerläufe gegenüber einem in der Referenz. `restart` verschiebt die erste positive Schätzung hinter die Pause. Bei Aufruf 11 ergeben 228 Schritte in 270 ms eine Rate von 844 Schritten/s. `warm` lernt schon bei Aufruf 9 aus 152 Schritten in 230 ms eine Rate von 660. Beide haben nur einen Leerlauf.
- **Isolierte Wirkung der Schätzung.** Bei 64 Schritten, F600, 20 ms Abstand und 150 ms zusätzlich nach vier Befehlen liefern Referenz und `budget` in allen acht Ergebnisfeldern identische Werte. Nur das Verwerfen des ersten Intervalls bei q = 2 kommt mit `restart` hinzu. Die Leerläufe steigen von eins auf zwei und die E-Rückpulse von 36 auf 37. Auch die beiden Folgevarianten haben zwei Leerläufe.
- **Erholungszeit.** Bei 16 Schritten, F3600, 4 ms Abstand und 80 ms zusätzlich nach zwei Befehlen dauern die Bewegungen mit `warm` 100.219.835 statt 77.587.914 Takte (+29,17 %). `recover` braucht 83.354.498 Takte (+7,43 %). Mit 64 ms Zusatzpause führt dieselbe Erholung zu einem E-Rückpuls statt null.
- **Andere Startphase.** Bei 30 Schritten, F5880, 12 ms Abstand und 64 ms zusätzlich nach 16 Befehlen genügt ein erster Abstand von 15 ms. `warm` erhöht gegenüber der Referenz die E-Rückpulse von 13 auf 17 und die inneren Nullraten von vier auf fünf. Beide Fahrten haben einen Leerlauf.

## Wiederholen

[solo_recovery.py](solo_recovery.py) nutzt die [Prüfung der Eingaben](solo_pacing.py) und das [bestehende Raster](solo_reserve.py) mit Python ab 3.11 und GNU C++. Die Änderungen betreffen nur temporäre Hostkopien.

```sh
python3 -B solo_recovery.py /pfad/zum/checkout-1b16d032 /pfad/zu/2995.zip --full
```

Ohne Option laufen die sechs Anker und drei Mischprofile in beiden Konfigurationen. Mit `--full` ergeben 936 Rasterfälle, 204 Startphasen, drei Solo-Mischprofile und neun Zweitool-Kontrollen zusammen 1.152 Fahrten pro Regel. Einschließlich Referenz sind es 5.760. Die X- und Netto-E-Bilanzen stimmen jeweils mit der Referenz überein. Die Zeilen `window` und `witness` zeigen Messfenster und Einzelfälle. Die Mischgrenzen gelten für die ursprüngliche Zweitool-Konfiguration. Der Test misst keine AVR-Laufzeiten oder Interruptreserven.
