# X44 V2 · Verschiebungen ganzer Sendefolgen

**Bei der vorgegebenen Pause und mindestens 640 Takten nach der
Quittung lässt sich kein ganzer Rahmen verschieben, wenn alle
IRQ-Auswahlen zu denselben Takten erhalten bleiben sollen.**
Der [Prüfer](reloc_slack.py) verwendet beide Bilder #3007/#1443,
die vier [Fahrten](reloc_short.md) und die
[Empfangsbedingungen](reloc_cruise.md). Alle Werte in CPU-Takten.

| Pause vor N238 | Folgen N15–273 | Davon ab N238 | Verschiebbare Byteenden von 5.666 | Höchstes Lesealter |
|---:|---:|---:|---:|---:|
| 0 ms | 253 | 36 | 464 | 835 |
| 200 ms | 248 | 31 | 458 | 815 |
| 275 ms | 248 | 31 | 435 | 784 |
| 500 ms | 248 | 31 | 427 | 784 |

Die 217 Folgen vor N238 sind gemeinsam. Dazu kommen die
[129 Folgen ab N238](reloc_resume.md). Für jeden Rahmen bestätigt
der Prüfer den frühesten Start aus Leitungsende und Freigabe.
Die ersten fünf Freigaben sind vorgegeben, danach gilt das Ende
des LF von ACK(N−5) plus 640. Die Pause wird erst nach dem Maximum
beider Grenzen addiert. **Jeder der 4 × 259 Rahmen enthält zumindest
ein Zeichen mit RX-Auswahl genau am Byteende.** Ein einziger Takt
zusätzlicher Verspätung des ganzen Rahmens verfehlt diese Auswahl.

Die Beweglichkeit einzelner Enden erfordert zusätzliche Pausen
innerhalb von Rahmen. Der Prüfer schneidet die oberen Grenzen der
RX-Auswahl rückwärts mit dem Folgeende minus 640. Davon sind 408
Enden vor N238 verschiebbar. Auch bei Rückstau bleibt die
Auswahlinduktion gültig. Ein späteres Ende kann die Zahl ungelesener
Zeichen nur senken. Für jedes einzelne Zeichen bleibt die Entnahme
strikt vor dem frühesten dritten Ende nach 1.280 Takten.

Bei **Verkürzung der Pause selbst** ergibt sich eine notwendige
Grenze für das Vorziehen der zusammenhängenden Folge N238–243.
Jedes Ende muss strikt nach der letzten vorangehenden TX-Auswahl
liegen, sonst hätte der noch ungelesene RX Vorrang. Damit verbleiben
höchstens 89, 57 bzw. 164 Takte bei 200, 275 bzw. 500 ms.
Schon 90, 58 bzw. 165 erzeugen einen Gleichstand. Ob die kleineren
Vorziehungen möglich sind, hängt auch von unprotokollierten freien
Befehlsgrenzen ab. Eine geänderte Auswahl bedeutet für sich keinen
Datenverlust.

Gleiche Eingaben und Reihenfolge wie bei [N45](reloc_cruise.md).

```sh
python3 -B "$A/reloc_slack.py" "$Z/3007.zip" "$Z/1443.zip" "$SHORT" "$V2" "$SHORT_NATIVE" "$V2_NATIVE"
```
