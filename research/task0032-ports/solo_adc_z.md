# Solo X44 · ADC bei nominalen Z-Fahrten

**Die ADC-Frist gilt auch für nominales Z in der fortgesetzt aktiven Queue.** Im unveränderten Arduino-Bau #2995 sind damit alle 84.515 untersuchten Vordergrundadressen für jeden Probenzähler von 0 bis 31 abgedeckt. Im ungünstigsten Fall bleiben **10 CPU-Takte** bis zur nächsten ADC-Abfrage.

Es gelten die [Bedingungen für den Betrieb mit beliebigem Probenzähler](solo_adc_phase_free.md) einschließlich [fortgesetzter Fahrt](solo_adc_queue.md) und [regulärem Vorlauf](solo_adc_wrap.md). Nur die Beschränkung auf den Zweig ohne nominales Z bei 0x2d248 entfällt. Insbesondere gelten weiter E-Intervall 36 ohne geerbten Rest, normaler PWM-Start, freie Tasten, X24 aus, gültige Heizfreigaben und keine neue E-Freigabe im Vordergrund während der Wartezeit. Nach 64 vorherigen, bis zum Flag abgeschlossenen COMPB-Diensten mit durchgehend warmem ADC kann die erste Probe noch ausstehen. Ab der ersten erfolgreichen Probe ist jede folgende rechtzeitig bereit.

## Warum der lange Rückweg entfällt

Die [bisherige Abschätzung](solo_adc_grid.md) verbindet bei nominalem Z zwei für sich erreichbare Entscheidungen. Sie belastet dieselbe Timer1-Ausführung zuerst mit einer verschobenen Z-Bewegung und dann mit einer möglichen zusätzlichen Korrektur zwischen den Schritten. Der [Prüfer](solo_adc_z.py) trennt die beiden Rückwege zum erneuten Versuch vom übrigen Ablauf.

1. Auf jedem Weg zu 0x2d27c oder 0x2dc8c lädt Timer1 bei 0x313ce und 0x313d2 den aktiven Queue-Zeiger aus 0x168b und 0x168c. Nur ein Zeiger ungleich null passiert den Test in Richtung 0x313da. Über 0x3150a und 0x2d210 erreicht derselbe Wert das Registerpaar Y. Das Richtungsbyte bei Y+3 hat Bit 6 gesetzt, sonst führte 0x2d248 direkt zum Sprung bei 0x2d24a.
2. Bis zum Lesen des Richtungsbytes sind verschachtelte Dienste bei 0x2d214 und 0x2d216 möglich. Von den Vektoren 21, 22, 23, 25, 26 und 32 erreicht der Prüfer zusammen 1.218 Befehlsadressen. Kein direkter Schreibzugriff trifft den Zeiger. Die 21 indirekten Schreibstellen betreffen Extrusion und Heizung, eine lokale Zeitaufnahme auf dem Stack, ADC-Kanaldaten und den RX-Ring. Hier gelten die [Zugriffsannahmen](solo_m400_ownership.md) zu gültigen Objekten, Indizes, Stack und Registerwiederherstellung. Timer1 sperrt sich selbst.
3. Vom gesetzten Z-Bit über einen der beiden Rückwege bis zum Korrekturtest bleibt I gelöscht. Außerhalb des Stacks wird kein Speicher beschrieben. Wenn der Korrekturtest erreicht wird, liest er bei 0x30fb0 und 0x30fb4 erneut denselben Zeiger. In `cmpBetweenSlotsAllowed` bei 0x30f0a liefert nur ein Nullzeiger unmittelbar eins. Bei gültigem Zeiger liefern die frühen Ausgänge null. Der verbleibende Weg liest Z+3 und liefert Bit 6 XOR 1, hier ebenfalls null. Deshalb führt 0x30fbe nach 0x30f90. Diese Einschränkung gilt ausschließlich für Timer1-Ausführungen mit dem genannten erneuten Versuch. Eine tatsächliche Z-Bewegung und andere Korrekturwege bleiben erhalten.

## Zeit bis RETI

Der Prüfer betrachtet alle Anschnitte nach der ersten Öffnung, auch nach einem schon durchlaufenen Z-Test. Er zählt den aktuellen Befehl, die gesperrten Abschnitte und gegebenenfalls einen weiteren offenen Befehl nach COMPA. In den Graphen für erneute Versuche bleiben alle Vorgänger und Nachfolger der beiden Einstiege erhalten. Ausgeschlossen sind Abkürzungen vom Vorgänger- zum Nachfolgerbereich, die beide Einstiege umgehen. Die Zustandsmengen der Zeilen überlappen sich.

| Timer1-Pfad | Zustände | Ohne weitere Öffnung | Mit einer weiteren Öffnung |
|---|---:|---:|---:|
| Erneuter Versuch vor der Prüfung des Zeigers | 1.250 | 621 | 877 |
| Erneuter Versuch mit geprüfter Verzweigung | 1.046 | 393 | 649 |
| Übrige Wege einschließlich ausgeführtem Z | 30.276 | 676 | 681 |

Die ungekürzte Prüfung auf allen 30.284 Zuständen schließt weiter eine E-Freigabe auf einem Rückweg aus und begrenzt den aktiven Timer1 auf 1.140 Takte. Gegenüber dem planaren Fall kommen 45 Zustände hinzu. Sie schreiben keine Timer0-Maske. Keine Abschaltung erreicht den zusätzlichen Zweig, und zwischen einem der drei OCIE0A-Tests und der E-Freigabe tritt keiner der neuen Zustände auf. Damit bleiben auch die gemeinsamen Schranken von 326 und 528 Takten für angeschnittene Dienste und COMPA gültig.

Bei Rückkehr von Timer1 genügen somit 681 + 326 + 206 Takte zuzüglich Vordergrund. Je nach Timer3-Synchronisierung im aktuellen COMPB sind das höchstens 1.770 oder 1.669 Takte. Bei aktiv bleibendem Timer1 sind es 1.668, ohne alten Timer1 1.538. Die teuerste Kombination bis zum Ende von COMPB bleibt 1.669 + 850 = 2.519. Die Reserve beträgt 4.096 + 153 + 72 − 1.792 − 2.519 = **10 Takte**.

Den Prüfer nach [solo_adc_wrap.py](solo_adc_wrap.py) mit Python ab 3.11, aktiven Assertions und NetworkX 3.4.2 ausführen. Die drei Argumente sind die sauberen Checkouts `1b16d032` und `0e71ea8a` sowie das vollständige Arduino-Archiv #2995. Der Prüfer wiederholt [solo_adc_phase_free.py](solo_adc_phase_free.py). Für TX und RX gelten weiterhin gesonderte Bedingungen. Aussagen über Fehlerübergänge und eine allgemeine Freigabe bleiben offen. `releaseProof=False`.
