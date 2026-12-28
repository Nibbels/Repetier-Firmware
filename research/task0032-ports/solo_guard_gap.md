# Solo X44 · Zweites Byte im Versuch mit vier Abfragen

**Für den letzten Fall bei 0x30d86 reichen 264 zusätzliche Takte vor dem zweiten Byte.** Das sind 16,5 µs bei 16 MHz. Unter den bisherigen Bedingungen der [laufenden Queue](solo_guard.md) und der [Z-Bereitschaft](solo_guard_wake.md) deckt der lokale Versuch damit alle 2.653 TX-Stellen ohne zusätzliche Schrittannahme ab. Die Prüfung gilt für die lokale Variante mit vier RX-Abfragen. Für das unveränderte Programm gilt die [gesonderte Zeitrechnung](solo_tx_second_byte.md).

Die Zusatzbedingung betrifft nur den noch offenen Doppeldienst bei 0x30d86. Das erste Byte muss spätestens bei TX-RETI vorliegen, das zweite darf frühestens 640 + 264 = 904 Takte nach Auswahl von TX enden. Ab dann genügen wieder 640 Takte je Byte. Alternativ genügt wie bisher bei dieser Stelle COMPA frühestens bei +87, ECMP-Verhältnis null oder eine der bereits geprüften Schrittbedingungen. Die Sender garantieren keine Pause innerhalb eines Pakets.

## Auswahlen und Empfang

Der [Prüfer](solo_guard_gap.py) wiederholt die verknüpfte Analyse und betrachtet dann die noch offene Kombination mit abschaltendem COMPA am ersten Auswahlpunkt und späterer Wiederfreigabe. Bis zu fünf Auswahlen kosten auf dem längsten Weg zusammen höchstens 2, 881, 892, 893 und 895 eigene Takte. Für TX kommen höchstens 84, für die beiden COMPA höchstens 168 und 234, für jeden RX 82 Takte bis einschließlich RETI hinzu. Die erste Lesung kostet 33 Takte ab Auswahl.

| COMPB und Überlauf frühestens | Zusatz vor Byte zwei | Letzte benötigte Auswahl spätestens | Erste Lesung | Zweite Lesung | Dritte Lesung |
|---:|---:|---:|---:|---:|---:|
| 1.532 | 264 | 1.461 | 1.411 | 1.494 | entfällt |
| 1.546 | 132 | 1.545 | 1.411 | 1.494 | 1.578 |

In der ersten Zeile endet der zweite RX spätestens bei 1.543. Byte drei endet frühestens bei 1.544. In der zweiten Zeile gilt die strengere Voraussetzung für COMPB und Überlauf. Da RX bis RETI gesperrt bleibt, muss die letzte Auswahl vor diesen Konkurrenten liegen. Ein späteres Flag kann die laufende Lesung nicht unterbrechen.

Beide Zeilen werden über die möglichen Zeitpunkte des zweiten COMPA und separat über die Verzweigungen bei jeder Auswahl geprüft. Eine Verkürzung um einen Takt verfehlt jeweils die Rechengrenze. Das belegt keinen tatsächlichen Byteverlust. Die Eingaben entsprechen dem Vorgänger. Die 21 Stellen aus der übergeordneten Prüfung ohne Queue-Bedingungen bleiben getrennt. `releaseProof=False`.
