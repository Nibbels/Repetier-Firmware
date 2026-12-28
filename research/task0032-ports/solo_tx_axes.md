# Solo X44 · RX nach verschachteltem TX für mehrere Achsen

**Bei der geprüften Schrittauswahl haben alle 2.661 TX-Rückkehrstellen mindestens 10.196 gemeinsame Phasen.** Es genügt, wenn das nächste COMPB- und das nächste Überlaufflag ab TX jeweils frühestens nach 1.532 Takten fällig werden. Bei 1.531 reicht die Schranke an 0x28454 nicht. Die [vier bisher offenen Stellen](solo_tx_rearm.md) sind für die folgenden Fälle abgedeckt. Es gelten weiterhin die dortigen Betriebs-, Eintritts- und Rückkehrbedingungen.

| Rückkehrstelle | Zusätzliche Bedingung im unterbrochenen Timer1 | Zulässige Phasen von 16.384 |
|---|---|---:|
| 0xe7a8 | Z-Wiederholung oder eine der [geprüften Schritt- und Bereitschaftsbedingungen](solo_tx_z.md) | 11.144 |
| 0xec26 | Keine, der Slot ist beim ersten Test leer | 10.336 |
| 0x2d328 | Eine der fünf nachstehenden Entscheidungen | 10.904 |
| 0x2d32c | Wie 0x2d328 | 11.752 |

Vor 0xec26 steht bei 0xec24 ein NOP. Der [Prüfer](solo_tx_axes.py) kontrolliert den einzigen Nachfolger und die dort garantierte Auswahl. Daher gilt die Zeile von 0xec26 auch für die nächsten sechs Auswahlen ab 0xec24 mit einem Takt Zuschlag. Das verbessert die gemeinsame Bedingung von 1.600 auf 1.532 Takte.

## Was nach der E-Rechnung folgt

Für 0x2d328 und 0x2d32c prüft das Skript die folgenden Alternativen. Die Bedingungen beziehen sich jeweils nur auf erreichte Tests. Der Schritt bezeichnet die Entscheidung der Schrittrechnung vor der Ausgabe.

| Alternative | Eigene Takte ab 0x2d328 bis zur dritten Auswahl | Ab 0x2d32c bis zur zweiten |
|---|---:|---:|
| X-Schritt | 423 | 421 |
| Y-Schritt | 475 | 473 |
| Nominales Z aktiv bei 0x2d802 | 737 | 735 |
| Reines E ohne XY- oder Z-Bewegung | 429 | 427 |
| Ausgeglichene Z-Korrektur bei 0x310f0 und kein Aufwecken bei 0x31100 | 737 | 735 |

Im letzten Fall führt 0x310f0 zur Folgeadresse und 0x31100 nach 0x31114. Damit ist zum Beispiel auch ein E-Schritt ohne gleichzeitigen X- oder Y-Schritt bei bereits wachem, ausgeglichenem Z erfasst. Eine beliebige XY-Bewegung mit E als Hauptachse und anstehender Korrektur ist nicht durchgehend abgedeckt. Die bloße Bereitschaft von Z genügt an 0x2d328 weiterhin nicht.

## Warum der erste von zwei A-Diensten kürzer ist

Ein zweiter früher Vergleich braucht eine neue Freigabe. Der erste COMPA muss daher ohne Puls enden. Es gelten die [Prüfung der Freigaben](solo_adc_phase_free.md) und ihre [Erweiterung auf nominales Z](solo_adc_z.md). Auch der lange Heizfehlerzweig kann nicht vor einer erneuten Freigabe stehen.

- Der Heizfehler setzt 0x0809 auf eins. Beide Schreibstellen setzen ausschließlich eins. Die bisherigen Objekt-, Register- und Stackbedingungen schließen fremde Schreibzugriffe aus.
- Der Prüfer verfolgt alle 13 Freigaben rückwärts bis zum Test bei 0x2edda. Die 819 Zustände bleiben gesperrt. Zum Start führt nur die Gleichheit von r18 und r1. Der Wert in r18 stammt von 0x0809. Die Prüfung von r1 endet auf allen 1.845 untersuchten Zuständen bei einer von drei Nullsetzungen ohne spätere Änderung vor dem Test.

Damit kosten die möglichen ersten Dienste eines Paares nach der vollständigen [COMPA-Pfadprüfung](solo_pair.py) höchstens 188 Takte. Für ein einzelnes A und für das zweite A bleiben 236. Bei 0x2d328 mit zwei unmittelbar aufeinanderfolgenden A ergibt sich bis zur ersten Lesung höchstens 84 + 188 + 236 + 737 + 33 = **1.278 Takte**. Mit künstlich 189 statt 188 bleibt eine Phasenmenge übrig. Bei 190 erreicht die Rechnung die verbotene Gleichheit mit 1.280 und keine Phase besteht an dieser Stelle. Die zwei Takte betreffen genau diese Reihenfolge.

## Gesamtprüfung

Mit höchstens einer Timer3-Synchronisierung ohne erneutes Lesen bestehen 2.557 Stellen in allen Phasen. Mit erneutem Lesen im warmen Betrieb sind es 2.542, die übrigen 119 bestehen in einer Teilmenge. Beide Rechnungen erlauben alle vier PWM-Positionen und einen beliebigen warmen ADC-Zähler. Wie zuvor werden alle Einzel- und Doppel-A-Folgen auf zwei Wegen geprüft.

Den Prüfer nach [solo_adc_z.py](solo_adc_z.py), [solo_adc_wrap.py](solo_adc_wrap.py) und [solo_tx_rearm.py](solo_tx_rearm.py) mit den drei Argumenten von [solo_tx_grid.py](solo_tx_grid.py) ausführen. Die Phasenmengen sind hinreichende Bedingungen. Reale Ankünfte, andere Eintrittsklassen, Fehlerübergänge und die Verkettung nach einer Empfangslücke bleiben separat zu prüfen. `releaseProof=False`.
