# X44 · Welche Pakete nach der Pause eine neue Bewegungsrechnung brauchen

Der [Prüfer](wait_rxforkmodes.py) trennt 46 [beobachtete
Eingänge](wait_rxforkfgspan.md) von Arduino #2995 in drei Gruppen.
**28 Fenster haben eine konstante Schrittrate, 13 benötigen eine
eigene Rechnung für veränderliche Rate und fünf sind vor Timer1
gelesen.** Die Zuordnung ist an die jeweiligen Register-, Ring-
und Temperaturzustände gebunden.

| Pause | Pakete mit konstanter Rate | Schritte pro Sekunde |
|---:|---|---:|
| 200 ms | N259–261 | 5.405 |
| 200 ms | N263–273 | 4.306 |
| 275 ms | N260–261 | 2.455 |
| 275 ms | N262–265 | 2.533 |
| 275 ms | N266–268 | 2.947 |
| 275 ms | N269–270 | 3.503 |
| 275 ms | N271–273 | 3.710 |

In den 87 betrachteten Schritten dieser Gruppe liegen 14
Basisbuchungen und zwei Übergaben, beide bei 200 ms in N260
und N270. Bei 5.405 liegen beide ganzzahligen Advance-Werte
unter dem Vorhalt 13, bei 4.306 nur der Wert für den Faktor 147
unter dem Vorhalt 10. Das Halten des Bruchteils verlangt hier
gegebenenfalls einen Puls vor der Rundungsentscheidung.

## Veränderliche Schrittraten

| Pause | Pakete | Mögliche X-Schritte | COMPA |
|---:|---|---|---|
| 200 ms | N258 | 8148–8152 | Grundpuls X8149 und OFF, Bremsbeginn in X8151 |
| 200 ms | N262 | 8243–8247 | Keine Buchung |
| 275 ms | N244 | 8132–8135 | Keine Buchung, fallendes Profil mit maximalem Horizont |
| 275 ms | N245–247 | 8145–8147, 8156–8157, 8163–8164 | Keine Buchung |
| 275 ms | N251–252 | 8172, 8177–8178 | Advance-Puls X8172 und OFF |
| 275 ms | N253–255 | 8185–8186, 8193, 8197 | Nur geerbtes OFF in N254 |
| 275 ms | N258–259 | 8202–8203, 8207–8208 | Advance-Puls X8203 und Grundpuls X8207 mit je einem OFF |

Bei N254 liegt das alte A-Flag 7.049 Takte vor Timer1. Unter
der [Auswahlgrenze](wait_rxforkmovetime.md) von 1.251 Takten
zuzüglich 145 für OFF ist die Freigabe vor X8193 aufgehoben.
Der neue Saldo −1 bei positiver Richtung genügt nicht zum
Richtungswechsel. Bei N259 ist B am Eingang schon fällig.

## Abschnitt hinter der letzten Lesung

Bei 275 ms sind [N248–250 und N256–257](wait_rxforkclear.md)
bereits vor dem nächsten Timer1 gelesen. Im längeren technischen
Nachlauf kann X8167 einen negativen Puls veranlassen, X8199
zwei. X8169 und X8200 beginnen nach einem Stillstand mit einer
Basisbuchung in Gegenrichtung und zusätzlichem Vorhalt. Erst
der Saldo +2 erlaubt die Richtungswahl. Die möglichen Ketten
von 180, 231, 231 und 145 Takten sind für diese fünf RX-Grenzen
unerheblich. Bei N249 liegt selbst der erste Timer1 hinter dem
Nachlauf.

## Voraussetzungen der Projektion

Das Modell prüft die Geometrie, die [Z-Zuordnung](wait_rxforkz.md),
das Ratenquadrat, den Vorhalt, die Schrittreste und die
Bresenham-Phase. Die nächsten Energiegrenzen verwenden den
Zuwachs 457.140, das Quadrat der Höchstrate und die verbleibende
Bremsstrecke. Der Richtungswechsel ist an einen Betrag von
mindestens zwei gebunden. Bei positiver Basisbuchung mit
Bruchteilsrundung wird ein rechtzeitiger Puls vorausgesetzt.
Die tatsächlich aufgezeichneten A-Dienste müssen ein Anfang
der berechneten Folge sein.

Die [frühere Timer1-Rechnung](wait_rxforkmovetime.md) begründet
für ihre Pfade einen Abstand von mindestens der Periode plus
568 Takten. Die hier vorgenommene Einteilung verwendet diesen
Abstand als **Bedingung**. Für neue Maschinenpfade ist er erneut
nachzuweisen. Die kleinste Reserve beträgt 71 Takte bei N268
nach 275 ms. Die Einteilung allein liefert keine weiteren
gemeinsamen Fristen oder Hardwarefreigaben.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkmodes_test
python3 -B -m joint.wait_rxforkmodes "$W/observe4" "$FORKFGSPAN" "$FORKGRID" "$FORKZ" "$FORKCLEAR"
```

SHA-256 von `WAIT_RXFORKMODES` einschließlich LF
`2dfcb2e65dd7f16e2ce16574ee2c98201b8c006732d3a348c95fc8824a8e0d87`.
