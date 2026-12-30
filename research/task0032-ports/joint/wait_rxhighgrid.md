# X44 · Timer0 von B28934 bis vor B29325

**Das ADC-Paar kostet in N94 höchstens 575 Takte und in N106
höchstens 638 Takte.**
Der [Prüfer](wait_rxhighgrid.py) berechnet für Arduino #2995 die
Eigenzeiten der Interrupts und die Flagtermine relativ zu
C = 120.474.342 CPU-Takten.

## Untergrenze für vollständige COMPB-Dienste

Jeder COMPB benötigt mindestens **65 eigene Takte**. Im verknüpften
Graphen hat jeder Zustand von Vektor 22 ab `0xde92` bis unmittelbar
vor `0xded8` genau einen Nachfolger. Die 30 PUSH benötigen 60 Takte,
vier IN und ein EOR weitere fünf. Diese Rechnung lässt die Annahme,
den Vektorsprung und den gesamten Rest des Dienstes weg.
Das Ergebnisfeld `minimumB` gilt auch für B29023 bei +8.745.690.
Wer einen bereits laufenden Dienst an einem Schnitt antrifft, kann
die 65 Takte nur für den vollständigen Dienst ansetzen.

Die Obergrenzen umfassen Eintritt und RETI. Der Prüfer berechnet
sie mit [demselben Graphen](wait_rxcruisegrid.md) über 17.013
Zustände und 20 Kombinationen ausgeschlossener Wege. Die vier
Referenzfahrten erfüllen für jeden Termin beide Grenzen.

## Fristen und Vordergrund

Die [Heiz- und Fortschrittsfristen](wait_rxlatelease.md) ab dem
Schleifenkopf bei +6.862.605 reichen bis +9.985.209. Das sind
2.528 Takte über das Kalenderende hinaus. Selbst mit den dortigen
Zielwerten verbleiben auf Timer3 noch 221 Zählerschritte und auf
Timer5 noch 263. Eine spätere erfolgreiche Verlängerung kann das
Ziel weiter nach hinten verschieben. TOV3 ist gemäß
[Vorgänger](wait_rxlategrid.md) spätestens bei +7.310.522 quittiert.
Der nächste Umlauf folgt bei +24.074.778.

| Termin | Zeit ab C | Höchstens eigene Takte |
|---|---:|---:|
| B28934 setzt Temperatur- und Feature-Bit | +8.381.146 | 349 |
| B29130 setzt das Feature-Bit zwischen N98 und N99 | +9.183.962 | 336 |
| B29250 mit Tasten, 39er- und 125er-Zähler | +9.675.482 | 413 |
| B29312 mit ADC und 125er-Zähler | +9.929.434 | 558 |
| B29313 beginnt einen PWM-Rahmen | +9.933.530 | 379 |

Der Kalender beginnt bei O7862 bei +8.372.890. B28932 und B28933
liegen ebenfalls im Überlapp. Die zusätzlichen 391 COMPB kosten
zusammen höchstens 122.658 Takte, die 98 zusätzlichen Überläufe
7.855. Die Funktion `calendar(begin,end)` schließt beide Grenzen
ein. B29325 folgt bei +9.982.682. Restarbeit früherer Dienste
und die Verarbeitung der beiden Meldungen im Vordergrund brauchen
eine eigene Prüfung.

## Fenster für N91 bis N106

| Paket | Teurer Termin | Einzeldienst höchstens | COMPB mit Überlauf höchstens |
|---|---|---:|---:|
| N93 | B29000 mit O7879 | 339 | 418 |
| N94 | B29024 mit O7885 | 495 | 575 |
| N97 | B29094 allein | 345 | 350 |
| N98 | B29120 mit O7909 | 495 | 575 |
| N102 | B29216 mit O7933 | 495 | 575 |
| N106 | B29312 mit O7957 | 558 | 638 |
| Übrige | | 339 | 350 |

Bei B29000 erhöht der Ausgleich des 125er-Zählers den Preis
von 270 auf 338. In N97 gehört der Aufschlag für den 39er-Zähler
zu B29094, das Paar dagegen zu B29096. Bei B29312 fällt eine
ADC-Veröffentlichung mit [Rest 62](wait_rxcomp.md) bei Division
durch 125 zusammen. Der alte PWM-Wert 254 lässt für die
Veröffentlichung 493 Takte genügen. Dazu kommen 65 für den
Ausgleich und 80 für O7957. B29152 mit O7917 erreicht 580
zwischen N99 und N100.

Wie [zuvor](wait_rxpostgrid.md) gelten höchstens 1.917 Takte
ab COMPB-Flag und 2.109 ab Überlauf bis zur Rückkehr, dazu
höchstens 1.886 bis zur letzten RX-Auswahl ab dem ersten
wartenden Byte. Die Flagdifferenz bleibt mit 3.995 unter
4.032 Takten. Die vier Spuren bestätigen je Paket 22 Byteenden
mit Abstand 640. Die Rechnung setzt das [ruhige Profil](wait_rxpoll.md),
reguläre Timer, eine warme ADC-Probe und gültige Freigaben voraus.
Sie liefert keine eigenständige Lesefrist oder Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und den beiden
Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxhighgrid_test joint.wait_rxlategrid_test joint.wait_rxlatelease_test
python3 -B joint/wait_rxhighgrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$LATEGRID" "$LATELEASE" | sha256sum
```

Die [Tests](wait_rxhighgrid_test.py) prüfen auch eine zusätzliche
Kante im COMPB-Eintritt, geänderte Befehle und Kosten sowie die
letzte zulässige Zeit der Heizfrist. SHA-256 von WAIT_RXHIGHGRID
samt LF ist `97abc16fb4f7a7891aa4c7fda76673688b1ee23abdc7eadc776d7808e7782b23`.
