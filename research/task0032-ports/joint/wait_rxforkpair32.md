# X44 · B33632 und O9037 bei verschobenem N238

Der [Prüfer](wait_rxforkpair32.py) erhält für die **Warteanfänge 115
bis 123** bei 275 ms und Arduino #2995 die folgenden Obergrenzen in
Takten bis zur UDR-Lesung. Die Indizes beginnen bei null. Alle 640
ganzzahligen Verschiebungen Δ von −320 bis +319 gehen ein.

| Möglicher A-Dienst | Rang 0 | Rang 1 | Rang 2 |
|---|---:|---:|---:|
| Keiner | 1.279 | 1.706 | 1.845 |
| Richtungswahl in X8107 | 1.220 | 1.359 | 1.443 |
| Folgedienst nach der Richtungswahl | 933 | 1.779 | 1.863 |
| Höchstwert | **1.279** | **1.779** | **1.863** |

Alle Zeiten zählen ab C + 27.547.637. Ein Byte endet bei
t = 640 i + Δ. Der Timer0-Kalender bleibt fest. Die [Bedingungen
für Bewegung, Dienste und Vordergrund](wait_rxforkwide.md) gelten
weiter. Für diesen Teil genügen drei absolute Zeitbedingungen.

| Ereignis | Voraussetzung |
|---|---:|
| Flag X8103 | ab 59.495 |
| RETI X8106 | bis 75.271 |
| Flag X8108 | ab 80.926 |

Die Rechnung prüft 17.280 Kombinationen aus Phase, Anfang und Rang.
Sie setzt keinen erneuten Start bei Index 115 voraus. Der Rang
bezieht sich auf den Beginn derselben zusammenhängenden Wartezeit.
Bei Rang null musste das vorherige Byte bereits gelesen sein. Ein
älteres B- oder O-Flag vor t − 640 konnte dabei keinen Vorrang mehr
beanspruchen. Gleichheit bleibt zugelassen. Bei höheren Rängen
gelten die vollständigen Dienstgrenzen.

## Frühester Folgedienst

Schon die Probe in X8100 liegt vor dem Flag X8101. Aus der Rückkehr
von X8106, den Mindestabständen X8101 bis X8105 sowie der
[Haltedauer ab der Probe](wait_rxforkmovetime.md) endet der frühere
A-Dienst spätestens bei 61.767. Der erste untersuchte Warteanfang
liegt bei 73.280. Von der Richtungswahl und ihren Folgediensten kann
höchstens einer eingreifen, weil 1.886 + 231 < 2.470.

Der Prüfer wendet die [offenen Befehlsgrenzen](wait_rxforkwide.md)
ab 59.495 viermal an. Die Grundabstände betragen 3.515, 3.539,
3.562 und 3.587. In den jeweils ersten 556 Takten zählt er bei
strikt innen liegender Fälligkeit einmal 66 für RX und einmal 232
für B. Für die Rechnung in Bytekoordinaten zieht er Δ auch vom
festen B-Kalender und von der ersten Untergrenze ab. Am Ende
addiert er Δ wieder. Zur Untergrenze für das Flag X8107 kommen
mindestens 1.683 bis zur Probe und 2.761 von der Richtungswahl zum
nächsten A-Flag. Je nach Δ ergibt das 78.274 bis 78.406.

## Zwei Grenzfälle für Rang null

Die letzte zulässige Auswahl liegt bei t + 1.246, die Lesung 33
Takte später. O9037 bei 76.453 und B33632 bei 76.517 können
gemeinsam genau für t von 75.271 bis 77.093 anfallen. Im gesamten
Auswahlfenster kommt höchstens X8107 in Betracht. Ohne A genügen
84 + 495 + 80 + 587 + 33 = **1.279**. Die Richtungswahl findet
innerhalb von X8107 statt und hat ihre eigene engere Kurve.

In allen 1.823 Paarfällen liegt der erste mögliche Folgedienst
strikt hinter der letzten zulässigen Auswahl. Der kleinste Abstand
beträgt bei i = 120 und Δ = +293 genau **einen Takt**. Hier liegt
die Auswahl spätestens bei 78.339 und das A-Flag frühestens bei
78.340. Eine Absenkung der Bedingung für X8103 auf 59.494 lässt
Gleichstand zu und der Prüfer verwirft den Nachweis.

Von 77.094 bis 77.157 bleibt nur B33632. In 63 Fällen genügt
der Vergleich mit t + 1.246 nicht. Angenommen, ein Folgedienst
könnte die Auswahl verzögern. Bis zu diesem Dienst kann dann
kein anderer A-Dienst eingreifen. Ohne A muss RX spätestens bei
t + 84 + 495 + 585 = t + **1.164** ausgewählt sein. Das A-Flag
kommt mindestens 20 Takte später, im engsten Fall bei i = 121
und Δ = −284. Damit scheidet auch hier der Folgedienst aus.

Für die höheren Ränge dürfen B, O und der Folgedienst gemeinsam
eintreten. Der Prüfer verwendet die Kurve für höchstens einen
Timer1 nur bei vollständig eingeschlossenem Auswahlfenster
zwischen RETI X8106 und dem nächsten möglichen Flag X8108.
Sonst verwendet er für die Klassen ohne A und mit Folgedienst
die breite Kurve.

## Reproduktion

Ab `research/task0032-ports` mit denselben Eingaben wie bei
[der festen Phase](wait_rxforkwide.md).

```sh
python3 -B -m unittest joint.wait_rxforkpair32_test
python3 -B -m joint.wait_rxforkpair32 source arduino2995.zip observe4 snapfg30c
```

Der Einzellauf berechnet eine bedingte Schranke. Ob die drei
Zeitbedingungen bei jeder Verschiebung tatsächlich gelten, die
übrigen Warteanfänge und die Hardwareabnahme sind getrennt zu prüfen.
