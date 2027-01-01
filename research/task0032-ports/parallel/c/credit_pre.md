# Wenn die zweite FIFO-Position vor Ausführung des M105 belegt ist

Bei S = 144.024.319 ist die Quittung von N59 schon **vor dem
Aufruf von N58 veröffentlicht**. Das LF endet erst danach.
Der Temperaturbericht mit 66 Bytes und die 18 Bytes busy liegen
zwischen ACK59 und ACK60. Die [Aufnahme](current.md) zeigt folgende
Takte ab dem Startbit S von N58 auf X44 f37aed6b.

| Ereignis | Takte ab S |
|---|---:|
| Ende N59 auf dem Draht | 16.640 |
| TX-Kopf von ACK59, erste TX-Auswahl dafür | 25.986, 25.997 |
| M105-Aufruf, Ende LF59 | 27.856, 30.519 |
| Alle 84 zusätzlichen Bytes veröffentlicht | 59.264 |
| Start N64, Ende N64 | 65.280, 77.440 |
| Aufnahme N60 in die Befehls-FIFO, TX-Kopf von ACK60 | 73.525, 74.568 |
| Ende LF60, Start N65 | 88.759, 89.399 |

Bis LF60 fehlt ein Reglereintritt R. **Bei der Aufnahme von N60**
liegen noch 15 Bytes im TX-Ring und zwei in der Hardware. Die
letzten sieben Enden von N64 folgen bei +75 bis +3.915 ab dieser
Aufnahme. Dies ist ein Vergleichspunkt für die Drahtrechnung.

## Bedingtes Fenster für R nach ACK59

Im [Fünfermodell](credit_reg.md) gilt jetzt m = 59. N64 beginnt
bei max(Ende N63, LF59 + 640). Für N65 braucht es ACK60.
Ist es bei der betrachteten TX-Auswahl noch unveröffentlicht,
kann N65 frühestens weitere 5.120 Takte später beginnen.
Für R ≥ LF59 + g × 640 und g = 67 liefern die Kreditglieder
80, 80, 68, 56, 44, 32, 20 bei Bindung von N58 oder N59
höchstens 13 Enden nach R, bei Bindung von N60 bis N64 höchstens
eines. Keine zusätzlichen Hostpausen nach der jeweiligen Bindung.

Bei freiem Start von N59 und durchgehender Folge bis N64 gilt
die [Rechnung vor der ersten TX-Auswahl](credit_bound.md) mit
Zeitnull am Ende N59. Die [Grundkosten](current_floor.md) steigen
auf 18.709 − 16.640 = 2.069. Einschließlich dreier Folge-RX
früheste Auswahl bei +2.315. Für g = 65 bis 70 und höchstens
k = 16 bis 18 Enden genügen somit max(0, 558 × (88−g−k) − 2.029)
zusätzliche Takte vor der Auswahl. Bei g = 67 bleiben höchstens
18 Enden, für 17 genügen 203 und für 16 genügen 761 Takte.
Alternativ reichen für 16 bereits 843 Takte zusätzliche Sendezeit
nach dem ersten UDR-Schreiben bis Statusbyte 67.

Eine freie **Zusatzpause vor N64** erfordert eine neue Rechnung.
Bei unverändertem LF59 und Ende N63 der Tabelle wäre R frühestens
bei +73.399. Ohne Pause sind dann höchstens sieben Enden offen,
mit bis zu 6.199 Takten Pause höchstens 16. Bei 6.200 lässt die
Drahtrechnung 17 zu, bei beliebig spätem Start alle 19. Diese
Verschiebung setzt keine gleichbleibende CPU-Folge voraus.

[Prüfer](credit_pre.py) ab research/task0032-ports mit CPython und
Assertions. Die Datei 144024319 aus der Arduino-Aufnahme bindet
zusätzlich die Messwerte. Für den vollständigen Abgleich beider
UARTs dient [current_check](current_check.py).

```sh
python3 -B -m parallel.c.credit_pre /pfad/144024319
```
