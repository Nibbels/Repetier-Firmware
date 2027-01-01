# Früher PWM-Dienst in einer Empfangsfolge mit Heizfreigabe

**Vorbereitete Gegenprobe, keine nachgewiesene Druckstörung.**
Bei leerer Queue, ausstehendem Z-Schritt und Heizfreigabe führt
bereits ein COMPB mit 333 Takten zur Verdrängung eines Bytes,
auch wenn kein COMPA oder Sendeinterrupt konkurriert. Die
[ältere Gegenprobe](../../joint/wait_powered.md) kombinierte
zwei TX mit einem E-Puls. Dieses Beispiel liegt außerhalb der
10.196 Timer0-Phasen, in denen das nächste B spät genug ist.
Die ältere Schranke von 1.251 gilt unter ihren Voraussetzungen weiter.

## Gemeinsame Rechnung ohne Auswahl eines einzelnen Pakets

Null ist die letzte offene Grenze vor der CLI an `0xec26`.
Empfänger bis dahin frei, kein offener TX, kein COMPA, kein
weiterer Timer1 oder Überlauf vor der ersten RX-Auswahl.
CPU-Takte bei 16 MHz, UART mit 640 Takten pro Zeichen.
Der alte Timer1 kehrt zur Heiz-CLI `0xe438` zurück. Direkt nach
der Erneuerung gewinnt genau ein B. Nach B folgt ein POP von
zwei Takten. Vom RX-Eintritt bis Ende LDS sind es 33 Takte.

Mit R für den Rest des Timer1, G für die Erneuerung und P für
COMPB ist die erste Lesung bei L = R + G + P + 2 + 33.
Für das erste Byteende x ab eins in dieser Sperre genügt L < x + 1.280.
Bei lückenloser Fortsetzung und der [Modellannahme](../../joint/wait_overlap.md)
von 608 Takten vom erkannten Start bis zum Abschluss trifft der
vierte Start bei x + 1.312 ein. Zusätzliche Drahtpausen bis dorthin
verschieben diesen Punkt um ihre Summe g. Diese Rechnung setzt bei
den Varianten mit Pause voraus, dass die Auswahl bis RX unverändert bleibt.

| R | G | P | L | Streng ab x | Modell sicher ab x bei g = 0 |
|---:|---:|---:|---:|---:|---:|
| 595 | 392 | 258 | 1.280 | 1 | 1 |
| 595 | 392 | 264 | 1.286 | 7 | 1 |
| 595 | 392 | 333 | 1.355 | 76 | 44 |
| 593 | 381 | 333 | 1.342 | 63 | 31 |
| 593 | 379 | 333 | 1.340 | 61 | 29 |

Die ersten drei Zeilen sind Obergrenzen aus
[Z mit Zukunftstermin](../../joint/wait_vacant.md) und
[freier Heizprobe](../../joint/wait_grant.md). Die letzten beiden
sind ausgeführte Wege mit späterer bzw. früherer Wiederannahme nach
dem Schreiben von SREG. Der Prüfer variiert g vor Byte 21,
mit unveränderten ersten 21 Abschlüssen, Indizes ab null.

## Verknüpfter Ablauf auf Arduino #3000 und Native #1436

Die folgende Tabelle zählt ab dem CALL von
`Commands::serviceTemperatureTick` bei `0x9ed4`.
Alle Vektoren laufen auf derselben Uhr. Die 5 Takte Eintritt,
Vektorsprung, RETI und jeweils ein fortgesetzter Befehl sind
berücksichtigt. Zeitnull der Rechnung oben liegt bei **13.705**.

| Ereignis | Takt bei später Wiederannahme |
|---|---:|
| Erstes Startbit von N58, danach N59 bis N62 | 1.546 |
| Erste vier Timer1-Auswahlen | 1.262 / 4.262 / 7.263 / 10.264 |
| Ende UDR0-Lesung Index 17 | 13.099 |
| Timer1 vor Hotend-CLI, TCNT1 = 0 | 13.265 |
| Letzte offene Grenze im Timer1 | 13.705 |
| Ende Index 18, dann 19 und 20 | 13.706 / 14.346 / 14.986 |
| B-Flag, OCR0B = 192 | 13.906 |
| RETI des Timer1, Fortsetzung an CLI | 14.298 |
| Auswahl B nach Hotend-Erneuerung | 14.679 |
| Auswahl RX | 15.014 |
| Erkannter Start Index 21 bei g = 0 | 15.018 |
| Ende UDR0-Lesung Index 18 | 15.047 |

Der erste Timer1 umfasst 1.033 eigene Takte, 264 für B und
80 für Überlauf. Der dritte und vierte umfassen je 1.033 + 82
mit verschachteltem RX. Der fünfte dauert 1.033 ohne Verschachtelung.
Die beiden Überlaufquittungen folgen höchstens 414 Takte nach
dem Umschlag. Der ADC veröffentlicht die nächste Charge im **folgenden**
B. Die Freigaben für Hotend und Bett und der Timer5-Vergleich
sind bei Rückkehr erneuert. Es gibt keine STEP-Flanke.

Im Modell geht **Index 20, N59 Byte 13, Wert 0x00 im F-Feld** verloren.
UDR0 meldet beim Lesen von Index 21 DOR. Der Softwarering enthält genau
das 20-Byte-Präfix, `lossFlags_` an `0x629` ist 8. Bis zur Rückkehr
bei 30.813 werden 44 Bytes gelesen. Die übrigen gelesenen Zeichen
landen nach der Verlustmeldung nicht im Ring. Bei der Gegenprobe mit
30 Takten zusätzlicher Pause bleiben bis zur Rückkehr bei 32.558
alle 48 gelesenen Bytes im Ring. Der weitere Draht und die Behandlung
des Fehlers durch den Vordergrund liegen außerhalb des Ausschnitts.
Die strenge Altersgrenze für Index 18 bleibt auch bei gerettetem
Byte 20 verletzt. Im Modell tritt hier ein Hardwarefehler vor der
Paketprüfung auf. Eine bloße V1-Prüfsummenwiederholung folgt daraus nicht.

* Bei später Wiederannahme ergibt sich für x = 1 Verlust bis g = 28,
  Gleichstand bei 29, kein Verlust ab 30. Bei früher Wiederannahme
  sind es 26, 27 und 28. Beide Gleichstandsordnungen werden ausgeführt.
* Bei einem noch laufenden Entspannungszähler spart der Timer1 im
  untersuchten Zweig einen Takt. Die [separate Rechnung](early_b_window.py)
  mit R = 592 bezieht sich darauf. Ein langer Leerlauf spricht für
  Zähler null, daher hier R = 593.

## Was gemeinsam erreichbar sein müsste

* Die [Serverpakete](../../joint/solo_host_frames.py) sind die
  fünf Originalformate N58 bis N62 aus buffer, zusammen 83 Byte.
  Vor N58 gilt eine Modellpause, alle fünf Plätze sind frei.
  Ohne Pause reicht diese Herleitung nicht. Bei freiem Empfänger
  ohne vorherigen Zufluss und ohne weitere UDR0-Schreibung ab CALL
  müsste im [Fünfermodell](../../joint/solo_host_avr.py) für den
  Start S = 1.546 das LF von ACK53 bei S − 640 liegen. Schon
  `ok 54` mit CR/LF endet frühestens weitere 4.480 Takte später.
  Ohne Nachladen können die beiden alten TX-Register aber höchstens
  bis +1.280 senden. Das schließt diese lückenlose Paarung ohne
  zusätzliche Pause oder früheren Zufluss aus.
* Die Projektion übernimmt aus [joint_start](../../joint_start.py)
  den ersten B-Tick bei 629 × 256 + 65, Timer0-Start 36.236,
  Timer3-Start 10.331.524 und gemeinsame Vorteilerphase null.
  Vor CALL sind 33.627 B-Dienste erledigt, der 86. Temperaturtick
  wartet. Das nächste B ist +1.618, der nächste Umschlag +1.554.
  Timer3 und Timer5 laufen mit /256. Die Startdifferenz von 44 Ticks,
  die vorherigen Fristen, die ältere ADC- und PID-Geschichte und die
  Lage von Timer1 relativ zu CALL sind **vorgegeben**. Beide Kanäle
  sind zuvor aktiv. Hotend 190 auf 210 °C, Bett rund 23 auf 60 °C.
  Der erste ADC-Kanal hat bereits 27 Proben. Der Prüfer verwirft
  einen ADC-Start genau an einer Vorteilerflanke. Die alten
  Zeitstempel nehmen die publizierten Chargen ohne fehlende
  Wandlung, mit allen vorigen Überläufen gezählt und der
  TCNT3-Probe nach 212 bzw. 214 Takten in derselben /256-Stufe
  an. Der vorherige ADC-Neustart nach 192 Takten lässt bei
  2.478 Takten bis zum Schnitt Platz für höchstens 493 weitere
  Takte Auswahlverzug, wenn die Wandlung sicher vorher enden soll.
* In dieser Projektion ergibt sich für S der absolute Takt
  148.082.040, also 23.703.040 Takte nach der frühesten Freigabe
  vor N58. Die Zahl liegt innerhalb des [Pausenbereichs](../../joint/solo_focus_admit.md).
  Die Gleichheit einer absoluten Drahtzeit beweist keine
  identische Vorgeschichte. Die bekannte Schranke von 1.070
  betrifft das erste veränderte Byte. Hier sind bereits 18 gelesen.
* Bei CALL sind Queue und E-Salden leer, der letzte E-Dienst
  abgelaufen, Z-Ziel −2 und angewandt −1, Z-Basis 2.507, Stufe
  14 mit negativer Richtung. Bis zum letzten Timer1 im Ausschnitt
  bleibt der restliche Schritt wegen der Bremsstufe gesperrt.
  Bei den [vier ursprünglichen Halten](../../joint/solo_restart_idle.md)
  war Z bereits ausgeglichen. Der hier gewählte Z-Rest braucht
  eine andere Vorgeschichte, etwa eine spätere Zieländerung.
  Die Uhrlage allein kann diese Änderung nicht erzeugen.

## Ausschluss im bisherigen N58-Präfix

Für die **konkrete Lage** der Gegenprobe gibt es einen Widerspruch
mit dem unveränderten V1-Präfix. Aus dem [Haltebeleg](../../joint/solo_focus_check.py)
und der [letzten E-Bedienung](../../joint/solo_restart_idle.md)
folgt in pause der ursprüngliche Leerstand bei
156.379.640 − 10.353.919 = **146.025.721**. Dort beträgt die
Motorposition wie die nominale Z-Position 717. Bis zum Startbit
156.379.000 gibt es keinen XYZ-Puls. Bis zum verschobenen Start
148.082.040 bleibt dieser Vorlauf unverändert. Ohne Referenzwechsel,
Skalierung oder Fremdeingriff kann die Motorposition bei CALL
148.080.494 daher **nicht 716** sein. Das gilt ebenso bei jeder
Verschiebung, die den kompletten alten Präfix bis CALL nach dem
Leerstand erhält. Ein reines Veröffentlichen des Z-Ziels ändert
den Motorzähler nicht. Der Befund schließt andere Z-Zustände und
andere Arten eines späten RX nicht aus.

Eine zweite, ebenfalls vorbereitete Ausführung hält Uhren und Draht
fest und setzt Motor und Nominalposition auf 717, beide Korrekturwerte
auf null, Stufe 15 und Z-Basis 2.000.000. Bereits die erste Heiz-CLI
liegt dann bei **11.379**. Alle 35 Lesungen bis Rückkehr bei 24.447
bleiben bei höchstens **354** Takten Alter. Die Änderung der
Vorgeschichte verschiebt den ganzen Aufruf. Es wäre falsch, nur die
Kosten der letzten Z-Prüfung bei festgehaltener Heizlage abzuziehen.

## Nachprüfung

Mit aktiven Assertions, Python 3.12 und den [Eingaben](../../solo_auto.md)
ab `research/task0032-ports`. `FW` bezeichnet den Quellbaum von
`c48c392c`. Das Modul lädt den vorhandenen Forschungsprüfer
`joint.wait_ack` und vergleicht die Kosten jedes ausgeführten
Befehlspaars im Ausschnitt mit dem IRQ-Kostenmodell.

```sh
python3 -B -m unittest parallel.d.early_b_window_test
python3 -B -m parallel.d.early_b_window
python3 -B -m parallel.d.early_b "$FW" "$W/3000.zip" "$W/1436.zip"
```

Je Bild 16 Fälle der offenen Z-Korrektur einschließlich zehn
Modellverlusten und vier Kontrollen mit ausgeglichenem Z.
3.637 abgerufene Befehlsadressen und alle Berichte stimmen überein.
SHA-256 der sortierten JSON-Zeile mit LF
`0e7ddaff17b7adf32eba97b9f92e161f92b36e6eb4e42301191889419310082f`.
