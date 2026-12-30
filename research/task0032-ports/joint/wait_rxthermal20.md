# X44 · Timer0 ab dem ersten Bewegungsvergleich

Der [Kalender](wait_rxthermal20.py) liefert 133 COMPB- und 34
Überlauffälligkeiten von C + 471.154 bis C + 1.016.537. C ist
120.474.342. `calendar(begin,end)` gibt zwei Listen mit Nummer,
Flagzeit relativ zu C und höchstens benötigten eigenen CPU-Takten
einschließlich Eintritt und RETI zurück. Beide Grenzen sind inklusiv.
Für laufende ältere Dienste muss der Aufrufer den Beginn vorziehen.
**Der Kalender allein belegt keine Antwortzeit.**

## Bedingungen für die Verwendung

Arduino #2995, [Vorlauf bis B27002](wait_rxwaiting.md) und die
[Timer0-Bedingungen](wait_rxpoll.md) einschließlich ungestörtem
Heizbetrieb, X24 aus, allen elf Tasteneingängen HIGH, letzter Aktion
null und keiner Bremsung. Der Temperaturdienst darf laufen. Der
nächste Timer3-Umlauf liegt erst bei 127.771.904. Die Rechnung
benötigt keine Aussage über den aktiven Timer1-Pfad.

B27002 ist bis +468.791 beendet. B27003 beginnt frühestens bei
+471.770 mit 26 Proben seit B26976, ADC-Index 0 und PWM-Zähler 244.
Für das weitere Raster genügt bis zur ersten Abweichung jeweils
**RETI bis Flag + 2.528 bei COMPB und Flag + 16.383 beim Überlauf**.
Der [verknüpfte Timer0-Graph](../solo_steady_timer0.py) liefert
mindestens 72 Takte nach dem ADC-Neustart und mindestens 153 bis
zur nächsten Abfrage. Damit bleiben 4.096 + 72 + 153 − 2.528 =
1.793 Takte für höchstens 1.792 Takte Wandlung. OCR0B ist vor
+4.032 fortgeschrieben. Für den ersten möglicherweise verspäteten
Dienst selbst genügt das bis dahin korrekte Präfix.

## Eigenzeiten

| Dienst | Flag ab C | Ruhiges Profil | Zusätzlich Bett null |
|---|---:|---:|---:|
| Gewöhnlich ohne Tasten | | 270 | 267 |
| Gewöhnlich mit Tasten | | 339 | 336 |
| B27008, ADC 0 → 1 | 492.250 | 493 | 491 |
| B27009, Heizrahmen | 496.346 | 379 | 366 |
| B27027 und B27066, 39er-Zähler mit Tasten | 570.074 und 729.818 | 345 | 342 |
| B27040, ADC 1 → 2 | 623.322 | 495 | 492 |
| B27062, Ausgleich mit Tasten | 713.434 | 404 | 401 |
| B27072, ADC 2 → 0 | 754.394 | 498 | 495 |
| B27104, ADC 0 → 1 | 885.466 | 495 | 492 |
| B27105, 39er-Zähler | 889.562 | 276 | 273 |
| B27125, Ausgleich ohne Tasten | 971.482 | 338 | 335 |
| O7380 bis O7413 | ab 475.802 | 80 | 80 |

Der Prüfer zählt vollständige Wege unter den [ADC- und PWM-Bedingungen](wait_rxpublish.md).
Beim [Ausgleich](wait_rxcomp.md) wird zuerst 63, dann 62 nachgeladen.
`bed_zero=True` setzt Bettanforderung und gespeicherten PWM-Vergleich
null voraus. Dafür genügt die [Nullanforderung](wait_activedirect.md)
seit spätestens B26881. Beide Rahmenwege speichern dann null.

## Warum B27009 in allen vier Fahrten 364 Takte kostet

Die ungekoppelte Rechnung mit 381 Takten lässt je Kanal gleichzeitig
eine steigende Flanke und Gleichheit mit PWM-Zähler null zu. Nach der
Maske `0xfe` schließen sich diese Wege aus. Damit genügen 379.
Bei Bett null ergeben sich für die rohen Hotend-Anforderungen 0, 1
und 2 bis 255 höchstens 354, 366 und 364 Takte. **Der Wert 1 verlangt
die Fristprüfung, wird anschließend aber auf null maskiert.** Nur
bei gesondertem Ausschluss dieses Werts darf für B27009 zusätzlich
`hot_not_one=True` gesetzt werden.

Erst nach der Rechnung vergleicht der Prüfer die vier Aufzeichnungen.
X4 steigt bei +496.578 im Dienst von +496.392 bis +496.756. Die
364 Takte passen zum dritten Fall. Die beobachteten Maxima vom Flag
bis RETI betragen 558 bei COMPB und 703 beim Überlauf.

Mit der unveränderten Ergebniszeile von `wait_rxwaiting.py` samt LF
als `WAITING` ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_rxthermal20_test
python3 -B joint/wait_rxthermal20.py "$W/source" "$W/2995.zip" "$WAITING" "$W/observe4" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`add3115d3048e53a3b42d680634ac2b0fd660474e1c5b00a0a95756e763eebfe`.
