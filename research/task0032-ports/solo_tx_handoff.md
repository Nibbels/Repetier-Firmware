# Solo X44 · Empfang beim Wechsel des aktiven Queue-Eintrags

**Alle drei bisher offenen Paare der kurzen Übergabe sind für 10.196 Timerphasen abgedeckt.** Die Queue darf bei der Rückgabe noch belegt sein, ohne dass der Nachfolger vorbereitet ist. Bei längeren Perioden mit regulärem Vergleich bleiben zwei Paare in zusammen 256 dieser Phasen offen. Beide betreffen die Rückkehr zur Heizfreigabe bei 0xe438.

[solo_tx_handoff.py](solo_tx_handoff.py) wiederholt [solo_tx_print.py](solo_tx_print.md) mit denselben drei Eingaben und aktiven Assertions. Er setzt an der Zeile mit zwölf Paaren an. Es gelten insbesondere die dortigen Voraussetzungen für die Bewegung, den alten TX, die erste RX-Folge, die Z-Korrektur, die Motorfreigabe und die bei der Rückgabe sowie beim Wartetest belegte Queue. Die Prüfung umfasst 2.661 TX-Stellen und 84.515 Vordergrundadressen. Die 10.196 Phasen setzen erste Flags von Timer0-COMPB und Überlauf frühestens 1.532 Takte nach TX-Auswahl voraus. Nominell liegen 640 CPU-Takte zwischen Byteabschlüssen.

Zusätzlich gelten die [Bedingungen der Heizfreigabe](solo_tx_heater.md), einschließlich des aktiven und gültigen Timer3-Vergleichs bei positiver Anforderung auf Kanal 0. Die letzten 64 COMPB-Dienste sind im warmen ADC-Betrieb abgeschlossen. Damit kann der Vordergrund auch bei einer Synchronisierung nach Timer3-Überlauf spätestens nach 520 eigenen Takten ab 0xe438 eine Auswahl zulassen. Der Timer0-COMPA des Extruders bleibt mit 233 Takten zugelassen. TX darf 84 Takte benötigen.

## Kurze Übergabe

Wenn der alte Timer1 beim Test bei 0xe7c4 keine Restzeit hat und bei 0xe8f4 einen TOP unter 3.000 anfordert, bleiben zunächst die drei Paare bei der Rückgabe des vorderen Eintrags. Der [Aufrufkontext](solo_tx_null.md) entscheidet, ob ein frühes RETI möglich ist und welche Arbeit der **erste** neue Timer1 erledigt. Restzeit und aktiver Zeiger müssen bis dahin erhalten bleiben.

| Fall ab der Rückkehr aus TX | 0x28454 bis RETI | 0x2ca4e bis RETI | Erste drei Öffnungen des nächsten Timer1 | Offene Paare |
|---|---:|---:|---|---:|
| Zweiter Test frei, Heizfreigabe bis 525 | 187 | 192 | 172, 173, 174 | 0 |
| Zweiter Test gesetzt, Heizfreigabe bis 525 | 199 | 204 | 204, 205, 206 | 2 |
| Zweiter Test gesetzt, regulärer Vorlauf bis 520 | 199 | 204 | 204, 205, 206 | 0 |

An beiden Stellen erreicht der neue Timer1 sieben Öffnungen vor einem weiteren RETI. Der Prüfer lässt sogar einen sofortigen Eintritt zu. Die Freigabe mit gelöschtem Zeiger und die mit positiver Restzeit werden getrennt geprüft. Die zusätzliche Verkürzung bei gesetzter Markierung der Z-Uhr ist entbehrlich.

Bei 0x2ca4e und 0xe438 zeigt die erste Lesung, warum fünf Takte zählen. Der Extruderdienst kann die Auswahl nach dem CALL belegen. Die fünf Takte des CALL sind in den 204 Takten der alten Rückkehr enthalten. Für die UDR-Lesung ergibt die Rechnung dann höchstens **84 + 204 + 233 + 520 + 204 + 33 = 1.278**. Die strikte Grenze liegt bei 1.280. Diese zwei Takte Abstand gehören zu dieser Rechnung und sind keine allgemeine Reserve des Druckers.

Die drei Paare der Übergabe sind auch in der folgenden längeren Klasse erledigt. Ihr eigener früh zurückkehrender Pfad fordert immer 1.000 an. Für die übrigen neun Paare gelten die folgenden zusätzlichen Bedingungen.

## Längere Perioden und Fortsetzung einer Restzeit

Auf den Wegen über 0xe802 sei die Anforderung kleiner als 65.280, die Z-Korrektur beim Vergleich ausgeglichen und das alte Vergleichsflag bei beiden Tests 0xe858 und 0xe862 frei. Die bisherigen Bedingungen zu Timerbesitz, Überlauf der Addition und verspäteten Flags gelten weiter. Diese Einschränkungen betreffen die **alte** Timerprogrammierung.

Der [Prüfer des Rückwegs](solo_tx_slots.py) kontrolliert die Nullrückgabe ab 0x30f90, den Verzicht auf die Aufteilung bei 0xe816 und die Wahl bei 0xe82c. Timer1 verwendet damit das Maximum aus Anforderung und TCNT1 + 128. Die Rechnung ab 0xed10 sieht einen mindestens ebenso großen programmierten TOP wie angefordert. Sie löscht die Restzeit. Der erste neue Timer1 startet regulär mit null. Alle späteren Eintritte behalten beide bisherigen Möglichkeiten einschließlich eines erkannten alten Vergleichs. Nach der alten Rückkehr gelten mindestens 13 Takte bis zum ersten Vergleich.

| TX-Stelle | Auswahlen vor RETI | Alte Rückkehr höchstens | Offene Phasen bei 0xe438 |
|---|---:|---:|---:|
| 0xe7f4 | 1 | 220 | 0 |
| 0xe7f6 | 0 | 219 | 256 |
| 0xe802 | 0 | 213 | 232 |
| 0xe8f6 | 1 | 215 | 0 |

Die 232 Phasen sind in den 256 enthalten. Für die übrigen **9.940 Phasen** reichen die Bedingungen dieser Tabelle. Das sind genau die Phasen mit beiden Flags frühestens ab Takt 1.596. Bei der Heizfreigabe ohne Timer3-Synchronisierung genügen auch die bisherigen 1.532 Takte.

**Für die zwei verbleibenden Paare genügt alternativ ein erster Vergleich frühestens 521 Takte nach dem alten RETI.** Bei 0xe438 reicht die erste Vordergrundöffnung mit höchstens 520 Takten dann sicher für eine Auswahl vor einem neuen Timer1. Eine schon erfolgte Auswahl darf weitere Zeit verbrauchen. Alle späteren Eintritte behalten ihre bisherigen Grenzen. Das Ergebnis mit 520 statt 521 Takten enthält dieselben 256 offenen Phasen.

Ein hinreichender Test am alten Lesen von TCNT1 bei 0xe83c ist eine Anforderung von mindestens TCNT1 + 636 ohne Überlauf. Die [verknüpfte Rückkehrzeit](solo_tx_spacing.md) beträgt ab diesem Lesen höchstens 115 Takte. Das ergibt 636 − 115 = 521. Ob diese Bedingung, die betreffende Timerphase und die tatsächliche Byteankunft im Druck zusammentreffen, ist gesondert nachzuweisen. Die Zeiten sind Obergrenzen auf dem verknüpften Programm, keine Messung eines Byteverlusts. Andere Phasen und Übergänge bleiben offen. `releaseProof=False`.
