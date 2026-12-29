# X44 · Zwei RX-Dienste nach der unterbrochenen Heizfreigabe

**Der längste vorbereitete Ablauf liest die beiden Bytes 1.120 und
1.204 Takte nach der TX-Auswahl.** Der zweite RX-Dienst endet bei
1.253. Die [allgemeine Rechnung](wait_window.md) erlaubt dafür bis
zu 1.260. Das [Beispiel](wait_grant_trace.py) führt die Befehle
aus Arduino #2995 vom Eintritt in `HAL::setHeaterDuty` bis zur
ersten Lücke im Empfang aus. Die ADC-Probe und der Druckzustand
sind vorbereitet. Die Erreichbarkeit aus einem ganzen Druck bleibt
offen.

## Wo liegt der Vergleich von Timer1?

Timer1 läuft in diesem Beispiel ab TCNT1 = 2.961 mit TOP 3.000
und einem Zählschritt je CPU-Takt. Das IN bei `0xe436` beginnt
bei 3.000. Nach 40 Takten ab Funktionseintritt trifft der nächste
Vergleich genau bei der CLI `0xe438` ein. Die Auswahl erfolgt an
dieser Grenze mit Zähler null. Ein Takt früher würde bereits vor
dem IN unterbrechen. Die [isolierten Timer1-Beispiele](wait_example.md)
mit Zähler 100 setzen dagegen eine vorangegangene Verzögerung voraus.

Beim [doppelten TX](wait_train.md) mit negativer Z-Flanke dauert
es 674 Takte von der Timer1-Auswahl bis zur zweiten TX-Auswahl an
`0xec26`. Die Zeitbasis beträgt dann −585, die Summe mit dem Zähler
89. Ab dieser zweiten TX-Auswahl gilt die folgende Zeitachse.

| Takte | Schritt im längsten vorbereiteten Fall |
|---:|---|
| 0–84 | TX schreibt nach UDR0 und löscht den Resend-Marker |
| 84–695 | Timer1 führt die CLI, den Warteweg und die Rückkehr aus |
| 695–1.087 | Heizfreigabe auf Kanal 1 bei zwei aktiven Anforderungen |
| 1.087–1.169 | Erster RX-Dienst mit Leseabschluss bei 1.120 |
| 1.169–1.171 | POP im Vordergrund |
| 1.171–1.253 | Zweiter RX-Dienst mit Leseabschluss bei 1.204 |

Timer0 startet beim Funktionseintritt mit 213, Teiler 64 und OCR0B
null. COMPA bleibt aus. Der Überlauf wird relativ zur letzten TX-Auswahl
bei 2.038, COMPB bei 2.102 sichtbar. Der nächste Timer1 bleibt
ebenfalls hinter der letzten RX-Auswahl. Timer3 und die Fortschrittsuhr
laufen im Modell bei 2.000 mit Teiler 256 los. Die bisherigen
Heizfristen stehen bei 7.000 und die Fortschrittsfrist bei 9.000.
Andere Dienste und Neufreigaben werden in diesem Abschnitt nicht
eingeschoben.

## Welche Varianten werden geprüft?

Jede Z-Variante durchläuft die vier TX-Längen 61, 74, 78 und 84,
beide Heizkanäle, vier Masken der bisherigen Anforderungen und drei
Reservierungen. Die aktuelle und die aus der vorigen Zählerperiode
stammende gültige Probe erneuern die Freigabe um 12.500 Timer3-Schritte
und setzen die Leistung auf 144. Die zu alte Probe lässt die alte
Anforderung und die Frist unverändert. Die Prüfung kontrolliert auch
die Freigabebits und den Verbrauch der Reservierung.

| TX innerhalb von Timer1 | Z-Varianten | AVR-Ausführungen | Lagen des ersten Byteendes | Davon AVR-Fälle mit aktiver Resend-Sperre bei RX |
|---|---:|---:|---:|---:|
| [Ein TX](wait_tx.md) | 6 | 576 | 42.768 | 144 |
| [Zwei TX](wait_train.md) | 4 | 384 | 28.512 | 96 |

Je Ausführung prüft das USART-Modell zusätzlich alle ganzzahligen
Lagen des ersten Byteendes von 1 bis zur Dauer des letzten TX. Die
Byteenden liegen 640 Takte auseinander, der erkannte Beginn jeweils
608 Takte davor. Vor TX wartet kein älteres Byte. Das erste Byte
ist bei TX-Auswahl bereits auf dem Draht. Es ist keine Hostantwort
auf die gerade gesendete Resend-Zeile. Im eingeschobenen Abschnitt
liest kein Befehl den Empfangsstatus vor RX. Zur ersten Auswahl
liegen für alle geprüften Verschiebungen beide Bytes im FIFO.

Beide UDR0-Lesungen erfolgen ohne Überlauf. Bei 78 Takten TX bleibt
die Resend-Sperre aktiv. Der RX-Code verwirft beide Bytes. In allen
anderen Fällen stehen beide Bytes anschließend im Softwarepuffer.
Das Modell bildet UDRE0 ab und lässt TXC0 offen. Die Statusmaske
bei `0x29f88` wertet nur die Empfangsfehlerbits aus.

Mit den [Referenzeingaben](../solo_auto.md#wiederholen) aus
`research/task0032-ports` ausführen. Die [Gegenproben](wait_grant_trace_test.py)
betreffen Vergleichszeit, Frist, Messwert, Marker und Bytefolge.

```sh
python3 -B joint/wait_grant_trace.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.wait_grant_trace_test
```

`prepared=True`, `firstGapOnly=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
