# Solo X44 · Welche Rückkehr von retireFront liegt vor?

**Bei unveränderten Bedingungen bleiben 1.772 statt 2.598 Adresspaare für den vollen Phasenbereich offen.** Mit der Schrittbedingung auch am benachbarten NOP und der getrennten Z-Wiederholung sind es 1.398. Der [Prüfer](solo_tx_retire.py) wiederholt die [gemeinsame Zeitrechnung](solo_tx_foreground.md). Eingaben und Argumente sind gleich. Es gilt weiter die dortige Einschränkung auf höchstens einen frischen Timer1 der aktiven X/E- oder Leerlaufklasse ohne Restwartezeit. Seine Rückkehr vor der letzten benötigten Auswahl ist in dieser Rechnung ausgeschlossen.

## Aufruf und Rückgabewert gehören zusammen

Die frühere Berechnung bestimmt zunächst alle erreichbaren Befehlsadressen. Für die Kosten einer solchen Adresse verwendet sie aber sämtliche Stapelkontexte der betreffenden Anweisung im ganzen Timer1-Graphen. Jetzt wählt der Prüfer die Startzustände nach dem **vollständigen** Pfad von der Eintrittsstelle aus. Der laufende Timer1 muss also auch vor TX die regulären Queue-Bedingungen erfüllt haben.

Für TX vor dem CLI bei 0x28454 bleiben vier verschiedene Rückkehrketten. Eine stammt aus der Aufwärmphase über 0x31468, die übrigen drei laufen über 0x2ca52 zu 0x2d0ae, 0x2d194 oder 0x2d23a. Die obere Zeit bis zur ersten Auswahl sinkt allein mit dieser Eingrenzung von 862 auf 854 Takte.

Ab 0x2d108 und 0x2d23a laden jeweils vier LDI den Wert 1.000. Der [Prüfer der Rückgabepfade](solo_tx_queue.py) verfolgt die Register über die Wiederherstellung des Stapels und die Rückkehr bis zum Vergleich mit 3.000 bei 0xe8f4. Die kurze Kante nach 0xe8f8 gilt nur ab einem vollständig durchlaufenen, geschlossenen Ladevorgang. Bei 0x28454 sinkt die erste Schranke auf 740, beim Aufruf an 0x2ca4e die zweite von 867 auf 464. Die Aufwärmphase mit 100.000 bleibt enthalten. Die Zahl der offenen Paare an diesen beiden Stellen sinkt von 844 auf 144 und von 143 auf 17.

## Zwei weitere Anschnitte

Bei 0x2d216 begrenzt die [Prüfung der Z-Wiederholung](solo_adc_z.md) den erneuten Versuch getrennt vom übrigen Ablauf. Das Maximum der beiden Zeilen ist 839, 850, 851, 853, 855, 1.258 und 1.264 Takte. Das spart 64 offene Paare. Nur für die letzte Zeile der Tabelle gelten die [Bedingungen von 0xe7a8](solo_tx_z.md) auch für TX beim NOP unmittelbar davor bei 0xe7a6. Auf den einen Takt bis zur nächsten sicheren Auswahl folgen die ersten sechs Werte der Zeile von 0xe7a8. Hier entfallen weitere 310 offene Paare.

| Eingrenzung | Zeitlich offen bei fortgesetzt belegter Queue | Davon ohne Phase | Mit möglichem Warten auf Ausgänge | Mit allen sechs möglichen Freigabestellen |
|---|---:|---:|---:|---:|
| Frühere Zeitrechnung | 2.598 | 824 | 2.837 | 3.784 |
| Erreichbare Kontexte und beide 1.000er-Rückgaben | 1.772 | 685 | 2.017 | 2.982 |
| Dazu Z-Wiederholung und Schrittbedingung beim NOP | 1.398 | 675 | 1.643 | 2.613 |

Jede Zahl stammt aus dem Produkt von 2.661 TX- und 84.515 Vordergrundadressen. Für die Zeitspalte muss die Queue beim maskierten Belegungstest belegt bleiben und die fünf Sonderbetriebe müssen ausgeschlossen sein. Die Ankunftshäufigkeit, das Erreichen der Phasen und die übrigen Eintrittsklassen bleiben offen. `releaseProof=False`.
