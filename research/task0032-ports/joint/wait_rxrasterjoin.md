# X44 · Rasterwechsel von N16 bis N20

**Der erste Vorhaltspuls ist vor dem ersten X-Schritt der neuen
Linie abgeschlossen. Der Sperrdienst kann noch ausstehen.** Das
betrifft X1433 und X1494. Bei X1463 und X1524 bleibt der Vorhalt
gleich. Der [Prüfer](wait_rxrasterjoin.py) bindet die vier
Übergänge an Arduino #2995, die
[stabilen Rasterwerte](wait_rxrasterz.md) und die
[inneren Schritte](wait_rxrasterx.md). Es gelten die dortigen
Voraussetzungen und der normale Ablauf ab dem
[N16-Schnitt](wait_rxjoincut.md) bei C + 4.398.221 mit C = 120.474.342.

## Was Timer1 beim Wechsel übernimmt

| Schritt | Neue Linie | Tatsächliche Eintrittsrate | Vorhalt | Abstand ab Anker | Flag frühestens ab C |
|---|---|---:|---:|---:|---:|
| X1433 | N17 | 3.037 | 7 | 5.205 | 4.618.865 |
| X1463 | N18 | 3.402 | 7 | 4.658 | 4.778.793 |
| X1494 | N19 | 3.503 | 8 | 4.527 | 4.938.458 |
| X1524 | N20 | 3.825 | 8 | 4.151 | 5.082.249 |

Die E-Phase der alten Linie fällt auf null. X steigt um eins
und der Puls endet vor der Entnahme. Bei positivem Rasteranschluss
überspringt `0x2d130` die Umrechnung über den nominellen Startwert.
N17 und N19 übernehmen dadurch jeweils einen Schritt pro Sekunde
mehr als im Feld vStart gespeichert ist.

Die Reservierung entspricht in jedem der vier Fälle dem Quadrat
der Höchstrate. N17 und N18 reichen über den Bremshorizont hinaus.
Bei N19 und N20 reicht der Weg für den geforderten Energieanstieg.
Nach Abzug des Anstiegs bleibt die Hälfte des Spielraums größer
als ein Zweiunddreißigstel der Höchstenergie. Damit verzichtet
`0x316d4` auf die Sonderbehandlung kurzer Rampen. Die nächste
Energie liegt genau 457.140 über der erreichten. Es gibt keine
zusätzliche E-Basisbuchung im Wechsel selbst.

| Eigene Takte ab Auswahl | Ziel erhalten | Neues Ziel | Ohne Änderung |
|---|---:|---:|---:|
| Ankerbeginn | 572–622 | 572–622 | 572–622 |
| TCNT0 gelesen | 1.666–1.816 | 1.666–1.816 | entfällt |
| TIMSK0 fertig | 1.674–1.824 | 1.692–1.842 | entfällt |
| Letzte Öffnung spätestens | 4.116 | 4.134 | 4.046 |
| TCNT1-Probe spätestens | 4.216 | 4.234 | 4.146 |
| OCR1A fertig spätestens | 4.230 | 4.248 | 4.160 |
| RETI fertig spätestens | 4.331 | 4.349 | 4.261 |

## Enger Abstand beim Neustart von COMPA

Die [Timer0-Bedingungen](wait_activequota.md) gelten weiter,
einschließlich gültiger Uhren, freier Heizvergleiche bei der
A-Probe und gesunder E-Ausgabe mit Intervall 36. Es gibt keine
zusätzliche Freigabe im Vordergrund. Die folgenden Grenzen gelten
bis zum ersten möglichen Verstoß. Beim ersten Rasterwechsel ist
die letzte E-Folge von N16 mit großem Abstand beendet.

* Der erste Impuls und die nächste Auswahl derselben Freigabe
  liegen mindestens 2.470 Takte auseinander. Nach dem Sperren kann
  ein neuer Start beim positiven Grundschritt aber früher folgen.
  In einem kurzen Wartefenster sind deshalb **Sperren und Puls**
  mit 145 + 231 Takten und zwei verdrängten Öffnungen anzusetzen.
  Drei Dienste erfordern wieder mindestens einen Abstand von 2.470
  Takten. Jede hier betrachtete Freigabe beginnt mit einem Puls.
* Die [Vordergrundkurve](wait_rxjoincut.md) und alle Timer1-Pfade
  einschließlich N16 ergeben 555, 557, 558 und 734 Takte für null
  bis drei Verdrängungen. Der [Kalender](wait_rxbrakegrid.md)
  erlaubt bis 563 Takte für B und 85 für den Überlauf. Damit
  reichen bis zur A-Auswahl 563 + 555 = 1.118, für B bis RETI
  85 + 558 + 376 + 563 = 1.582 und für den Überlauf bis RETI
  84 + 734 + 376 + 563 + 85 = 1.842. Auch mit angeschnittenem A
  bleibt 1.842 + 231 unter 2.470. Die Summe von B und Überlauf
  bleibt unter 4.096.
* Ab der TCNT0-Probe sind Flag und Freigabe spätestens nach 192
  Takten bereit. Der erste Puls endet nach höchstens
  192 + 1.118 + 231 = 1.541 Takten. Timer1 benötigt ab der Probe
  noch mindestens 1.905 eigene Takte. Für diese Untergrenze zählt
  der Prüfer bei der Horizontdivision genau 32 Rücksprünge.
  `0x3c278` lädt 33, `0x3c27a` überträgt nach r1. Bis zum
  Schleifentest ändert ausschließlich `0x3c2a6` diesen Zähler.
  Der erste Test liegt vor dem ersten Divisionsschritt.
* Bei der folgenden Basisbuchung kann der Sperrdienst schon
  beendet sein. Dann entsteht eine neue Freigabe. Andernfalls
  übernimmt die noch aktive Folge den neuen Schritt. In beiden
  Fällen reichen ab der Timer1-Rückkehr zwei ganze Intervalle
  mit jeweils 184 + 38 × 64 + 1.118 Takten und abschließend
  145 Takte. Diese 7.613 Takte überdecken auch ein schon wartendes
  Flag. Vor der nächsten Gruppe oder dem Wechsel liegen mindestens 27.822 Takte
  allein in den vollständig dazwischenliegenden X-Intervallen.

## Reichweite und Wiederholung

Bis Timer1 ausgewählt ist, reichen 739 Takte. Der Wechsel auf
TOP 61.000 braucht danach höchstens 163. Für ein Fenster von
14.700 Takten mit höchstens einer neuen A-Freigabe pro Timer1
ergeben die [Dienstzahlen](wait_rxsecondservice.md) 13.858 Takte
bis RETI ab Auswahl. Der Prüfer testet je Schritt den TOP-Bereich
und die verbleibende Zeit ab der Endprobe. Er lässt sowohl
die neue Freigabe als auch die noch aktive Folge beim ersten
Grundschritt zu.

Die Rechnung endet bei **C + 5.178.073**. Die fortgeschriebene
Untergrenze 5.226.551 für X1555 schließt diesen Schritt im
betrachteten Fenster aus. Sie setzt keine spätere Gültigkeit
des Kalenders voraus. Für die RX-Frist ist ein eigener Nachweis
erforderlich.

48 verknüpfte Übergangsproben ergänzen die inneren Schritte.
Die [Tests](wait_rxrasterjoin_test.py) prüfen auch die zweite
Verdrängung, einen veränderten Divisionszähler und Gleichstand
zwischen Pulsende und frühester Rückkehr.

```sh
python3 -B -m unittest joint.wait_rxrasterjoin_test joint.wait_rxrasterx_test
python3 -B joint/wait_rxrasterjoin.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$RASTERX" "$JOINCUT" "$N16" "$BRAKEGRID" "$N16SPAN" | sha256sum
```

SHA-256 der Zeile mit LF
`03b545e071f7fc31ce1f4426d11768bb84eb5081aadde03cee1ab71088912a9e`.
Keine Hardwarefreigabe.
