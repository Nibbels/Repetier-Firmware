# Solo X44 · ADC mit beliebigem Probenzähler

**Im fortgesetzten planaren Betrieb nach 64 warmen COMPB-Diensten entfällt die Ausrichtung des ADC-Zählers.** Die 84.515 Rückkehradressen bleiben für jeden Zählerstand von 0 bis 31 abgedeckt. Selbst wenn die Veröffentlichung mit einem neuen Heizrahmen zusammenfällt und COMPB die Uhr erneut liest, bleiben mindestens **10 CPU-Takte** bis zur nächsten ADC-Abfrage.

Es gelten die [Bedingungen der fortgesetzten Fahrt](solo_adc_queue.md) und der [reguläre Vorlauf für Timer3](solo_adc_wrap.md). Die erste Probe darf sogar noch ausstehen. Im durchgehend warmen Betrieb sind [zwei Fehlproben nacheinander ausgeschlossen](solo_steady_timer0.md). Ab der ersten erfolgreichen Probe beweist die folgende Rechnung die rechtzeitige Bereitschaft jeder weiteren. War die erste schon fertig, gilt die Aussage von Anfang an. Für TX und RX bleiben die jeweiligen gesonderten Annahmen bestehen.

## Welche Dienste tatsächlich zusammenfallen können

Der [Prüfer](solo_adc_phase_free.py) verwendet die vollständigen Pfade aus [solo_pair.py](solo_pair.py). Ein COMPA ohne Puls kostet höchstens 202 Takte, selbst mit dem Zweig bei Heizfehler. Für beliebige zugelassene COMPA gelten weiterhin 236. Zwei Beobachtungen begrenzen die Summe während der Wartezeit von COMPB.

1. Bei zwei COMPA muss der erste ohne Puls enden. Der autonome Mindestabstand von 2.470 Takten reicht über das Wartefenster hinaus. Eine frühere zweite Auswahl braucht die Freigabe bei 0x2ee72. Auf keinem Pulsweg verändert COMPA die Freigabe. Unter den 30.239 erreichbaren Zuständen des alten Timer1 führt von keiner der 16 Abschaltungen bei 0x1ec6e ein Weg zu einer der 13 Freigaben. Rückwärts von jeder Freigabe trifft der Prüfer auf den Test von OCIE0A bei 0x2d454, 0x2d4f4 oder 0x2eea4. Alle 1.040 Zustände zwischen Lesen und Schreiben einschließlich beider Grenzen haben I gelöscht. Ein COMPA kann hier auch keinen zuvor gelesenen, veralteten Maskenwert hinterlassen. Die bisherigen Ausschlüsse neuer Freigaben durch den Vordergrund gelten weiter.
2. Unter den niedriger priorisierten Diensten kostet nur Vektor 32 mehr als 90 Takte. Beginnt das Fenster in diesem nicht verschachtelbaren Dienst, kommt jedes konkurrierende COMPA erst nach seiner Rückkehr. Vektor 32 ruft zwingend bei 0xdb90 die Fehlerbehandlung auf. Sie setzt 0x0809 auf eins. Beide direkten Schreibstellen setzen ausschließlich eins. Der gesetzte Wert verhindert in COMPA bei 0xd934 den einzigen Zugang zum Puls bei 0xda44. Damit kann dieser Überhang von 111 Takten nur mit kurzen COMPA zusammentreffen.

Für den Überhang und höchstens ein COMPA zusammen genügen daher max(90 + 236, 111 + 202) = 326 Takte. Für bis zu zwei sind es max(90 + 202 + 236, 111 + 2 × 202) = 528. Diese Schranken verlangen keine zusätzliche Einschränkung von UART, E-Saldo oder Timer3-Phase.

## Gemeinsame Frist

Bleibt Timer1 aktiv, kostet die Auswahl höchstens 1.140 + 528 = 1.668 Takte. Ohne alten Timer1 genügen 1.006 + 326 + 206 = 1.538. Bei Rückkehr des alten Timer1 gelten 681 + 326 + 206 zuzüglich Vordergrund. Ohne Synchronisierung in B sind das höchstens 1.770, mit einer höchstens 1.669. Auch 1.770 + 236 bleibt unter 2.470. Damit kann bis zum ersten denkbaren Verstoß gegen die Wartegrenze kein weiteres autonomes COMPA eintreten.

| PWM-Ereignis | B ohne Synchronisierung | B mit einer | Ende ab Flag ohne | Ende ab Flag mit einer |
|---|---:|---:|---:|---:|
| Weder Rahmen noch Tasten | 599 | 739 | 2.369 | 2.408 |
| Heizrahmen | 710 | 850 | 2.480 | 2.519 |
| Tasten | 668 | 808 | 2.438 | 2.477 |

Der alte PWM-Zähler ist bei Rahmenbeginn null. Nach dem Inkrement auf zwei bleibt das Tastenscan-Bit gelöscht. Somit sind die drei Tabellenzeilen vollständig. Jede Zeile lässt eine Veröffentlichung zu. Es bleiben 4.096 + 153 + 72 − 1.792 − 2.519 = 10 Takte.

Den Prüfer nach [solo_adc_wrap.py](solo_adc_wrap.py) mit denselben drei Argumenten ausführen. Die Rechnung ist keine allgemeine UART-Garantie oder Freigabe für Fehlerübergänge. `releaseProof=False`.
