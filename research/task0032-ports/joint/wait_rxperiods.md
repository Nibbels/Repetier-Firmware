# X44 · Die drei ADC-Veröffentlichungen vor dem Temperaturtick

**Die Lesefrist ist bis zum Byteende C + 372.186 einschließlich
abgedeckt.** Bei den vier beobachteten Sendefolgen sind das die 286
V2-Bytes N15 bis N27. Im Anschluss ist die Temperaturverwaltung
wieder möglich. Der [Prüfer](wait_rxperiods.py) verwendet die
[gebundene Entnahme des ersten Warteeintrags](wait_rxcredit.md)
und deren Bedingungen für Arduino #2995. Keine nach C + 80.400
beobachteten Timer1- oder UART-Dienstzeiten gehen in die Rechnung ein.
Für spätere Eingaben gilt ein Abstand ab 640 Takten. Die Bewegung
bleibt regulär, ohne Abbruch, Neuordnung oder fremde Schreiber.

## Die vier Warteeinträge

Die erste Entnahme verlangt mehr als drei Plätze. Sie belegt damit
die vollständige Veröffentlichung aller vier Einträge. Nach k
Entnahmen stehen mindestens 4 − k Plätze im Ring. Der nächste
Schwellenwert ist 3 − k. Jeder reguläre Zugriff auf die nächste
dieser vier Positionen löst deshalb die Entnahme aus. Zusätzliche
Veröffentlichungen am Ende ändern daran nichts.

Es gelten die [Bedingungen für den Bewegungsring](wait_rxascii.md).
Insbesondere behalten belegte Warteeinträge ihre Felder. Das Flag
1 schließt die Sperre mit Bit 7 aus. Der Lookahead überspringt
Warteeinträge. Die Wiederholungsfunktion lehnt gesetzte Flags ab,
die Gruppierung erfordert passende Bewegungen und für die Fortsetzung
fehlt das Grid-Bit. Der verknüpfte Lauf umfasst die 440
Veröffentlichungsprüfungen und 40 × (37 + 38 + 39 + 40) = 6.160
Entscheidungen für alle Ringlagen, Schwellen und möglichen Belegungen.

Ab der ersten Entnahme bei +71.150 setzen die folgenden Timerabschnitte
[TOP 32.768, 32.768 und 34.462](wait_rxlate.md). Die erste Rückkehr
ist gebunden. Jede spätere Auswahl und Ausführung kostet zusammen
höchstens 10.778 Takte, selbst mit dem breiteren ADC-Preis von 517.
Damit liegt die Zählerprobe samt Zuschlag vor allen langen Vergleichen.
Weder der vorherige noch der provisorische TOP 61.000 können vorher
ein weiteres Flag erzeugen. Das gilt induktiv ab dem ersten langen
TOP und erlaubt die volle Anrechnung jedes Abschnitts.

| Warteeintrag | Auslösendes Flag relativ zu C | Erste Fortsetzung | Zweite Fortsetzung |
|---|---:|---:|---:|
| 1 | 71.150 | 103.919 | 136.688 |
| 2 | 171.151 | 203.920 | 236.689 |
| 3 | 271.152 | 303.921 | 336.690 |
| 4 | 371.153 | außerhalb | außerhalb |

Die vierte Ausführung darf an der Grenze noch laufen. Im untersuchten
Präfix bleibt der aktive Zeiger bei Wiederaufnahme des Vordergrunds
null. Bei unveränderten Versätzen bleibt auch das Korrekturziel am
Ort (1.432, 0, 256) null.

## Zeitfenster

Ab C sind genau 91 COMPB-Flags bis B26978 möglich. Die letzte
vollständige Probe vor C gehört zu B26887. Der Temperaturzähler
steigt von 299 auf höchstens 390. B26979 bei +373.466 bringt erstmals
den nächsten Temperaturtick. Bei den 23 Überläufen erreicht der
Bruchteil höchstens 116 und ein Überlauf kostet höchstens 80.
Für B26937 gilt weiterhin die [eigene Rechnung](wait_rxcomp.md).

Mit dem vollen [ruhigen ADC-Preis](wait_rxpoll.md) von 517 dauern
COMPB ab Flag höchstens 1.398 und der Überlauf höchstens 1.479.
Für die erste Lesung einer Folge genügen außerhalb der folgenden
Fenster weiterhin 1.276 Takte. Für die zweite und dritte reichen
1.625 und 1.709 ab Beginn der Folge. Die [Abgrenzung der
ADC-Fenster](wait_rxcredit.md) verwendet jetzt den größeren Preis
für alle drei Veröffentlichungen.

| Veröffentlichung | Mögliche Empfangsfolge ab C | Voriger Timer1 spätestens beendet | Nächstes Flag |
|---|---:|---:|---:|
| B26912 | 97.148 bis 102.351 | 71.976 | 103.919 |
| B26944 | 228.220 bis 233.423 | 214.698 | 236.689 |
| B26976 | 359.292 bis 364.495 | 347.468 | 371.153 |

In diesen Fenstern genügen ohne Timer1 **1.020, 1.103 und 1.189**
Takte bis zur jeweiligen Lesung ab Beginn der Folge. Für B26912
gilt daneben die engere Rechnung mit 495 Takten. Die beobachteten
Paketgrenzen dienen ausschließlich der Zuordnung. Kein allgemeiner
Nachweis für andere Vorgeschichten oder Hardware.

Mit dem unveränderten Bericht von `wait_rxcredit.py` samt LF als
`CREDIT` ab `research/task0032-ports` mit aktiven Assertions.

```sh
python3 -B -m unittest joint.wait_rxperiods_test
python3 -B joint/wait_rxperiods.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/observe4" "$CREDIT" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`06b9bc3c80d09618ad9f38f4e1159577d52baaf1053d7b6d316c2046aa5a46d5`.
