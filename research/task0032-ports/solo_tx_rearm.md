# Solo X44 · Erneute E-Freigabe während RX nach verschachteltem TX

**Für den planaren X-Schritt bleiben 10.196 gemeinsame Timerphasen für alle 2.661 TX-Rückkehrstellen.** Der alte Timer1 darf den E-Dienst nach dem ersten COMPA wieder aktivieren. Auch ein zweiter sofort fälliger Vergleich wird vollständig bezahlt. Die [frühere Rechnung](solo_tx_grid.md) ohne frühe Neuaktivierung gilt an einzelnen Stellen für mehr Phasen.

## Wann ein zweites COMPA vor RX eintreten kann

Zeit null ist die Auswahl von TX im alten Timer1. Zu diesem Zeitpunkt kann kein höher priorisierter A-, B- oder Überlaufdienst anstehen. Das erste Byte endet während TX, ohne älteres wartendes Byte. Die [Bedingungen für die ganze RX-Folge](solo_tx_phase.md) gelten einschließlich nominell 640 Takten je Byte, I = 36 ohne verkürzten autonomen Rest und höchstens sechs Vordergrundtakten je Auswahl nach Timer1. Bis zum Ende der Folge gibt es keine E-Neuaktivierung im Vordergrund. Für den alten und einen möglichen neuen Timer1 gelten die regulären Queue-Entscheidungen aus [solo_tx_queue.py](solo_tx_queue.py) bis einschließlich Vorschub und Belegung, zunächst auch mit nominalem Z. Die Zeitgrenzen für einen frischen Eintritt gelten weiterhin. Die Folge endet, sobald RX vor dem nächsten möglichen Byteabschluss zurückkehrt. Nach einer Lücke beginnt eine neue Prüfung.

Die erste A-Auswahl liegt frühestens nach den 61 Takten des kürzesten TX. Eine autonome Folgeauswahl ist daher frühestens bei 61 + 2.470 = 2.531 möglich. Bis dahin kann B nur einmal und der Überlauf nur einmal eintreten. Für ein früheres zweites A muss der alte Timer1 nach der ersten A-Auswahl OCIE0A bei 0x2ee72 neu setzen. Der [Prüfer](solo_tx_rearm.py) untersucht dafür 30.531 erreichbare Timer1-Zustände und 13 Kontexte der Freigabe.

- Vom frischen Eintritt bis zur ersten Freigabe liegen mindestens 34 sichere Gelegenheiten zur Bedienung eines wartenden RX. Ein neuer Timer1 kommt für die frühe Freigabe damit nicht infrage.
- Der Rückwärtslauf zählt ab der Fortsetzung nach TX jede sichere Auswahl einmal. Bei verzögerter Freigabe des I-Bits lässt er auch eine frühere Bedienung zu. Nur von 19 Befehlsadressen ist eine E-Freigabe mit höchstens sieben vorangehenden Auswahlen erreichbar. An 0x2d32c und 0x312c8 liegt keine dazwischen. An den übrigen 17 ist die Zahl je Adresse eindeutig. Ein zweites A setzt ein erstes A vor dieser Freigabe voraus.
- Zwischen zwei Freigaben innerhalb von sieben Auswahlen existiert nur der Weg vom Aufruf mit Rückkehr nach 0x2d45e zu dem mit Rückkehr nach 0x2d4fe. Der ganze Weg bleibt gesperrt. Damit kann kein drittes A in diesem Präfix auftreten. Geprüft werden ausschließlich Folgen, die vor Takt 2.531 und ohne achte Auswahl enden. Der Beweis über den ersten möglichen Verstoß setzt keine dauerhafte Grenze für längere Folgen voraus.

Für die erste Rechnung zählt der Prüfer bei jeder Auswahl die bisherigen A-, B-, Überlauf- und RX-Dienste. Unabhängig davon prüft er die 210 bisherigen Reihenfolgen und die zur jeweiligen Freigabe passenden unter 840 Anordnungen mit zwei A. Für beide A setzt er je 236 Takte an. Für TX gelten 84, für RX 86 einschließlich 33 bis zur Lesung und für den Überlauf 87. Bei RX Nummer n ab eins muss die Lesung strikt vor (n + 1) × 640 liegen. Die Phasenmengen beider Verfahren müssen für jede Adresse und jeden B-Preis übereinstimmen.

## Ergebnis für alle 16.384 Timerphasen

Es gelten das [normale PWM-Raster](solo_tx_grid.md) und die dortigen Betriebsbedingungen für B. Die erste Zeile je Fall erlaubt eine Synchronisierung ohne Wiederholung. Die zweite lässt unter den [warmen Timer3-Bedingungen](solo_adc_wrap.md) ein erneutes Lesen zu, auch bei beliebigem Stand des ADC-Probenzählers. B kostet dann je nach Rasterposition höchstens 739, 850, 808 oder 808 Takte. Der Prüfer berechnet sämtliche 2.661 Adressen neu.

| Fall | Timer3 erneut gelesen erlaubt | Alle Phasen | Teilmenge | Keine Phase |
|---|---|---:|---:|---:|
| Reguläre Queue einschließlich nominalem Z | nein | 2.557 | 100 | 4 |
| Reguläre Queue einschließlich nominalem Z | ja | 2.542 | 115 | 4 |
| Planar, Z bereit | nein | 2.567 | 93 | 1 |
| Planar, Z bereit | ja | 2.552 | 108 | 1 |
| Planar, X-Schritt | nein | 2.557 | 104 | 0 |
| Planar, X-Schritt | ja | 2.542 | 119 | 0 |

Für den X-Schritt genügt es an jeder Adresse, wenn B und der Überlauf ab TX jeweils frühestens nach 1.532 Takten fällig werden. Bei 1.531 reicht die Rechnung an 0x28454 nicht mehr. Die zulässigen Phasen an 0x2d328 sinken durch die erneute Freigabe von 13.352 auf 12.228, an 0x312c6 von 14.196 auf 13.244. Im Fall Z bereit bleibt 0x2d328 offen. In der allgemeineren Queue kommen 0x2d32c, 0xe7a8 und 0xec26 hinzu. Eine unzureichende Schranke belegt keinen Byteverlust.

Den Prüfer nach [solo_m400_timing.py](solo_m400_timing.py), [solo_timer_carry.py](solo_timer_carry.py) und [solo_adc_wrap.py](solo_adc_wrap.py) mit den drei Argumenten wie für [solo_tx_grid.py](solo_tx_grid.py) ausführen. Die Rechnung prüft keine Verteilung oder reale Einhaltung der Eintrittsbedingungen. `releaseProof=False`.
