# Solo · UART während der X-Rampe und Grenzen für Schrittpaare

**Bei beiden Fahrten mit E erreicht ein erlaubter neuer Paketanfang 1.130 CPU-Takte bis zum Lesen des UART-Registers.** Das lässt 150 Takte bis zur strikten Zweiplatzgrenze. Ein vorgeschlagenes Timer1-Paar mit durchgehender Interruptsperre zwischen zwei 1.072 Takte auseinanderliegenden X-Flanken kann diese Grenze bei aktivem COMPB grundsätzlich verletzen. Alle Zeiten gelten im Modell bei 16 MHz, 250.000 Baud 8N1 und ohne Empfangsjitter.

## Was während der 3.048 X-Anstiege läuft

[Auswertung](solo_ramp_guard.py) der [drei Rampen](solo_ramp.md) auf dem unveränderten RF2000-X44 aus Arduino #2995. Zwischen dem ersten und letzten X-Anstieg liegt in allen drei Originalfahrten keine USART-Auswahl. Die letzten Bytes von N19 sind gelesen und die Bestätigungen bis N17 bereits vollständig übertragen. Der Prüfer berechnet die Endezeiten der Bestätigungen aus den tatsächlichen UDRE-Auswahlen, UDR-Schreiben und der Belegung des Schieberegisters. Im Fünferfenster dürfen damit N20 bis N22 folgen.

| Fall | COMPA / COMPB / Überlauf | Größtes Alter OCR0B / Überlaufquittung | Größte Timer0-Belegung in 640 / 1.072 / 2.144 / 4.096 / 16.384 Takten |
|---|---|---|---|
| dry | 0 / 1.460 / 365 | 274 / 736 | 632 / 632 / 632 / 675 / 1.728 |
| wet | 463 / 1.584 / 396 | 475 / 809 | 639 / 713 / 799 / 944 / 2.371 |
| split | 463 / 1.583 / 396 | 480 / 872 | 639 / 796 / 799 / 944 / 2.344 |

Die Belegung umfasst die Schnittlängen aller drei Timer0-Dienste mit dem jeweiligen frei verschiebbaren Fenster zwischen den Anstiegen. Das Maximum liegt an einer Randlage oder dort, wo ein Fensterrand einen Dienstanfang oder ein Dienstende trifft. Die Werte hängen vom konkreten Ablauf ab.

## N20 an jeder möglichen ersten Ankunft

Der [Beobachter](solo_ramp_rx.py) prüft wie bei den [früheren Empfangsfenstern](solo_rx_windows.md) die Interruptfreigabe, deren Verzögerung, vorrangige Vektoren und Zugriffe auf die UART-Register. Endet das erste Byte nach der letzten Auswahlmöglichkeit und spätestens zur nächsten bei t, liest die unveränderte RX-Routine bei t + 33. Ab 558 Takten Wartezeit bis zur Auswahl kann der nächste Abschluss bereits bei oder vor RETI liegen. Für **jede** solche erste Ankunft spielt der Beobachter die engste Fortsetzung ab dem unveränderten Schnitt bis zur ersten freien Rückkehr. Der [Gegenprüfer](solo_ramp_rx_check.py) gleicht die Anzahlen mit dem Histogramm aller Öffnungen und der ganzen Fahrt einschließlich beider X-Ränder ab. Die drei Ausgangsspuren müssen bytegleich bleiben.

| Fall | Erste Zeitlagen | Davon mit zweitem Dienst | Davon mit drittem Dienst | Größtes Alter beim Lesen 1 / 2 / 3 | Erster Abschluss am Maximum |
|---|---:|---:|---:|---|---:|
| dry | 5.981.335 | 11.971 | 0 | 860 / 387 / – | 122.801.506 |
| wet | 6.486.959 | 17.923 | 155 | 1.130 / 745 / 244 | 122.539.180 |
| split | 6.481.928 | 15.558 | 155 | 1.130 / 745 / 244 | 125.684.971 |

Bei wet und split beginnt relativ zur Spitzenankunft der Timer1-Dienst bei +365. COMPB läuft von +530 bis +1.015 und der Überlauf von +1.016 bis +1.096. RX kommt bei +1.097 zum Zug. Die ersten drei Rückkehralter sind 1.179, 794 und 293. Damit ist der erste Empfang beim dritten Abschluss schon im Ring. Am jeweils ersten Maximum der drei Fahrten laufen zusätzlich drei ganze V2-Pakete M105 über den Empfang, zusammen 30 Bytes im Abstand 640. Die Prüfung umfasst Eingangsfolge, Ringinhalt und Verlustanzeige bis zur letzten RX-Rückkehr. Für die spätere Verarbeitung der zusätzlichen Befehle und deren Antworten folgt daraus keine Aussage.

Bleibt das zweite Byte trotz späterer Ankunft bis zur ersten Rückkehr fertig, ändert sich seine Auswahl nicht. Entsprechend darf das dritte bis zur zweiten Rückkehr fertig werden. Die Handler bleiben gesperrt und der erste Platz wird vor der dritten Ankunft frei. Für zusätzliche Verzögerungen j und k ab dem Mindestabstand müssen j ≤ erstes Rückkehralter − 640 und j + k ≤ zweites Rückkehralter − 640 gelten. So deckt die Rechnung 3.774.869 Zeitpaare und je E-Fahrt 632.710 Zeittripel ab. Direkt simuliert wurde die jeweils früheste Fortsetzung. Spätere Änderungen nach einer freien Rückkehr erfordern eine neue Vorgeschichte.

## Was ein Schrittpaar zulassen muss

Diese Rechnung gilt für einen **hypothetischen** Ausführer mit den unveränderten UART- und COMPB-Diensten. Zwischen zwei X-Anstiegen sei die Auswahl vollständig gesperrt. COMPB bleibe aktiviert, laufe mit 4.096 Takten weiter und habe Vorrang vor RX. Es gebe keinen anderen UDR-Leser. Ein Flag strikt zwischen den Flanken kostet vor der RX-Auswahl mindestens [206 Takte vor COMPB-RETI](solo_ramp.md#untergrenzen-für-den-unveränderten-ausführungsweg). Der #2995-Graph hat dort keine Öffnung. Ein freigegebenes N20 mit erstem Abschluss einen Takt nach dem ersten Anstieg wartet bei 1.072 Takten Abstand somit mindestens **1.072 − 1 + 206 + 33 = 1.310** Takte. Das überschreitet die Zweiplatzbedingung bei zwei weiteren dicht folgenden Bytes. Eine tatsächliche DOR-Meldung auf Hardware wird damit nicht behauptet.

Der Prüfer zählt für jede der 4.096 COMPB-Phasen die strikt innen liegenden Flags zwischen den 2.070 Anstiegen X[488] bis X[2557]. Die feste Paarung ab dem ersten Anstieg trifft 264 bis 278 solche Lücken, die ab dem zweiten 264 bis 277. Selbst bei bis zu 15 Takten absoluter Abweichung jeder Flanke vom Raster bleiben 256 bis 270 bzw. 256 bis 269 Treffer im sicheren Innenbereich und mindestens 1.280 Takte Lesealter. Gleichheit reicht bei der strikten Frist nicht. Wählt der Ausführer die Paarung frei, trennen diese Lücken den Weg in Teilfolgen. Jede Teilfolge der Länge n erlaubt höchstens abgerundet n/2 disjunkte Paare. Über alle Phasen sind das höchstens 987 Paare. Mindestens 96 Anstiege brauchen also eine andere Bedienung. Die übrigen Paare haben damit noch keinen positiven Nachweis.

Auch die Anzahl möglicher Auswahlen zählt. Für neun Paarperioden von je 2.144 Takten ab dem ersten Anstieg mit höchstens ±15 Takten absoluter Flankenabweichung reichen höchstens drei RX-Auswahlen pro Periode nicht. Die 30 freigegebenen Bytes können ab +1 bis +18.561 fertig sein und brauchen davor mindestens 28 Lesungen. Es zählen alle Öffnungen zwischen den Paaranfängen, auch außerhalb von Timer1.

**Getrennte Dauerlastannahme ohne Kreditnachweis.** In 963 Paarperioden bleiben mindestens 2.064.642 Takte. Ab +1 können 3.227 Bytes eintreffen, davon müssen 3.225 gelesen sein. Aus den Perioden und Fristen folgen zusätzlich mindestens 503 COMPB- und 125 Überlaufauswahlen. Zusammen sind das mindestens 3.853 Auswahlen gegenüber 3.852 bei vier pro Paarperiode. COMPA und TX sind darin noch gar nicht enthalten. Die Aussage setzt laufende Timer, den üblichen einzelnen UDR-Zugriff pro RX und lückenlose Sendung voraus. Sie ist kein zulässiger Hostverlauf während des hier wartenden M400.

## Wiederholung

Nach [der Rampenprüfung](solo_ramp.md#reproduktion) mit denselben Eingaben und aktiven Assertions. Der erste und letzte Prüfer enthalten zusammen 18 Gegenproben. Nur lokale Simulation, keine Freigabe. `releaseProof=False`.

```sh
set -eu
python3 -B "$R/solo_ramp_guard.py" "$CURRENT" "$ARDUINO" "$out/ramp"
rx="$out/ramp-rx"
mkdir "$rx"
for name in dry wet split
do
    pypy3 -B "$R/solo_ramp_rx.py" "$name" "$FW" "$NEW" "$BOOT" "$OBJDUMP" \
        "$out/app" "$ARDUINO" "$out/ramp" "$rx"
done
python3 -B "$R/solo_ramp_rx_check.py" "$ARDUINO" "$out/ramp" "$rx"
```
