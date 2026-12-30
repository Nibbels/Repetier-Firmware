# X44 · UDR0 während N16 mit COMPA

**Die erste Lesung einer Folge erreicht UDR0 nach höchstens
1.217 Takten. Damit bleiben 62 Takte Reserve.** Das gilt für
die 88 Byteenden von N58 bis N61 im festen Sendekalender auf
Arduino #2995 unter den folgenden Bedingungen.

## Eintritt und Reichweite

Der [Vorlauf](wait_rxbrakeend.md) reicht bis zum letzten Ende von
N57 bei C + 4.364.786. C ist 120.474.342. Am
[Schleifenkopf in N16](wait_rxjoincut.md) bei +4.398.221 ist
der RX-Puffer leer. Das erste Timer1-Flag von N16 liegt bei
+4.404.346. Die [inneren Schritte](wait_rxn16.md) liefern
mindestens weitere 214.519 Takte bis zum Flag von X1433.
Der [Prüfer](wait_rxjoinrx.py) reserviert nach dem letzten
Byteende jedes Pakets 1.919 Takte.

| Paket | Erstes Byteende ab C | Letztes Byteende | Mögliches Paar |
|---|---:|---:|---|
| N58 | 4.409.339 | 4.422.779 | O7620 und B27964 |
| N59 | 4.465.302 | 4.478.742 | O7624 und B27980 |
| N60 | 4.532.120 | 4.545.560 | O7628 und B27996 |
| N61 | 4.598.089 | 4.611.529 | O7632 und B28012 |

Für N61 endet die Reserve bei +4.613.448. Bis zur frühesten
neuen Bewegungsklasse bei +4.618.865 bleiben 5.417 Takte.
Der Abgleich der vier Spuren zählt damit 1.034 V2-Bytes ab N15.
N62 beginnt erst bei +4.706.306.

## Gemeinsame Grenzen

Es gelten die Betriebsbedingungen für N16 und den belegten Ring.
Bei null bis fünf verdrängten Öffnungen kostet der Vordergrund
170, 171, 173, 175, 177 und 179 eigene Takte. Voraussetzung für
die RX-Rechnung ist zusätzlich, dass im selben durchgehenden
Wartefenster kein alter und frischer Timer1 zusammen auftreten.

Die [Auswahlrechnung](wait_rxsettle.py) verteilt die verdrängten
Öffnungen auf einen laufenden Timer1 einschließlich möglicher
Rückkehr und Vordergrund oder auf Vordergrund und einen neu
gewählten Timer1. Auch eine Auswahl vor der Rückkehr bleibt
möglich. Alle acht N16-Pfade sind zugelassen.
`costs(paths,curve)` nimmt die Pfade als Liste oder Wörterbuch.
Für null bis fünf Verdrängungen ergeben sich 385, 387, 388, 519,
576 und 578 eigene Takte. Die zusätzliche sechste Öffnung deckt
zwei frühere RX sowie COMPA, COMPB und Überlauf ab.

Mit `both=True` wären beide Timer1 im selben Wartefenster erlaubt.
Bei drei Verdrängungen stiege der Preis auf 734 Takte. Die erste
Lesung käme rechnerisch erst nach 1.432 Takten. Ohne die
Trennung reicht diese Abschätzung daher nicht.

Die Rechnung setzt die Antwortgrenzen 1.118 bis zur COMPA-Auswahl,
1.436 bis COMPB-RETI und 1.521 bis Überlauf-RETI voraus. Der
[Timer0-Kalender](wait_rxbrakegrid.md) enthält auch die vor dem
ersten Ende bereits fälligen Dienste. Selbst die breiteren N16-Grenzen
von 1.917 und 2.109 für COMPB und Überlauf ergeben dieselben
Paarpreise. Zusammen mit 1.919 − 33 = 1.886 Takten bis zur
letzten Auswahl bleiben die möglichen Flagzeiten mit 3.995 Takten
unter 4.096 − 64. Höchstens ein COMPB und ein Überlauf passen
in das Fenster. Bei gemeinsamer Störung liegen ihre Flags genau
64 Takte auseinander. Ein einzelner Dienst kostet höchstens
339 Takte, ein Paar höchstens 350.

Die letzte Auswahl liegt höchstens 1.246 Takte nach dem zugehörigen
Byteende. Das berücksichtigt bei einer Folgelesung die seit dem
ersten Ende verstrichenen 640 oder 1.280 Takte. Damit endet das
Auswahlfenster für N58 bei +4.424.025. O7621 und die
ADC-Veröffentlichung B27968 bei +4.424.346 und +4.424.410
liegen bereits außerhalb.

Zwischen zwei COMPA-Auswahlen liegen mindestens 2.470 Takte.
Auch bei einem bereits laufenden COMPA reichen 1.886 + 231 =
2.117 Takte für den Abstand der möglichen Auswahlen.
Der Prüfer lässt einen ganzen COMPA mit 231 Takten zu. Der
[Nachweis für N16](wait_rxn16.md) berücksichtigt auch die
Neufreigaben mit mindestens 2.574 Takten Abstand.

## Ununterbrochener Rückstand

Für einen älteren UART-Dienst oder den Anschnitt kommen 84 Takte
hinzu. Jeder frühere RX kostet weitere 82 Takte und verdrängt
eine Öffnung. Ab Auswahl bis UDR0 zählen 33 Takte.

| Lesung | Rechnung ab erstem Ende | Takte | Grenze |
|---|---|---:|---:|
| Erste | 84 + 519 + 231 + 350 + 33 | 1.217 | 1.279 |
| Zweite | 84 + 576 + 231 + 350 + 82 + 33 | 1.356 | 1.919 |
| Dritte | 84 + 578 + 231 + 350 + 164 + 33 | 1.440 | 1.919 |

Gleichstand von vorheriger Lesung und neuem Ende zählt als
Fortsetzung. Vor dem vierten möglichen Ende ist der Rückstand
abgebaut. Die [Grenztests](wait_rxjoinrx_test.py) prüfen auch ein
verschobenes N58 mit B27968 genau am letzten Auswahltermin.
Die Rechnung erteilt keine Hardwarefreigabe.

Ab `research/task0032-ports` mit aktiven Assertions und allen
vier Ergebniszeilen einschließlich LF.

```sh
python3 -B -m unittest joint.wait_rxjoinrx_test joint.wait_rxbrakehot_test
python3 -B joint/wait_rxjoinrx.py "$TRACES" "$BRAKEEND" "$JOINCUT" "$BRAKEGRID" "$N16" | sha256sum
```

SHA-256 von `WAIT_RXJOINRX` samt LF
`b016306d2d6abc8429bd4a687931e4261eeedec9664bf0be4053175cb8a8b028`.
