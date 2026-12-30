# X44 · Bytefristen bei den zwei direkten Sperren

**Bei vollem Widerruf fehlt vor dem ersten Lesen die Unterbrechungsstelle.**
Für die verbleibenden Fälle aus [wait_activecut](wait_activecut.md) lässt
sich die nötige Ankunftsbedingung jetzt je Aufrufer beziffern. In jeder
Zeile genügt eines der beiden Paare aus Timer1-Frist und drittem Byteende.
Die tatsächliche gemeinsame Erreichbarkeit bleibt zu prüfen.

## Gültigkeit

Arduino #2995, langer innerer X-Schritt bei `0xe802`, ab TX-Auswahl
bis zur ersten Empfangslücke. Es gelten die [Bedingungen für den
X-Schritt](wait_activecut.md#geltungsbereich) einschließlich der 10.196
gemeinsamen Phasen, I = 36, intakter Objekte, Register und Stapel, warmer
Dienste, wacher CPU und unveränderter Uhren. Kein früherer RX-Rückstand,
erstes Byteende während TX, mindestens 640 Takte zwischen den Byteenden.
COMPB und Timer0-Überlauf frühestens ab 1.532. Beim kurzen Ausgang
genügen mit höchstens einem COMPA bis zur zweiten RX-Rückkehr 1.094 Takte.
Bei voller Abschaltung ist COMPA bei der ersten Öffnung gesperrt.
Keine Neufreigabe oder weitere Störung.

M zählt TX, alten Timer1-Rest und F1 einschließlich des Befehls nach der
SREG-Wiederherstellung. T und D3 bezeichnen Untergrenzen für nächste
Timer1-Auswahl und drittes Byteende. Alle Werte in CPU-Takten ab TX.
Die ersten vier Zeilen erlauben TX bis 84 und Rest bis 501.

| Aufrufer | F1 | M | T ab | D3 ab | D3 ab bei T ≥ 1.179 | TX-Rest bis bei späterem T |
|---|---:|---:|---:|---:|---:|---:|
| Einstellungen, `0x1168a` | 712 | 1.297 | 1.382 | 1.331 | 1.746 | 33 |
| Transport, `0x27812` | 718 | 1.303 | 1.387 | 1.337 | 1.676 | 27 |
| Diagnose, `0x27812` | 719 | 1.304 | 1.388 | 1.338 | 1.677 | 26 |
| HeatWait, `0x27812` | 795 | 1.380 | 1.464 | 1.414 | 1.753 | −50 |
| M116, Hotend entfällt | 783 | 1.340 | 1.424 | 1.374 | 1.713 | −20 |
| M116, Hotend entfällt, Bettfrist belegt | 756 | 1.313 | 1.397 | 1.347 | 1.686 | 7 |
| M116, Bett entfällt | 754 | 1.311 | 1.395 | 1.345 | 1.684 | 9 |
| M116, beide entfallen | 730 | 1.287 | 1.288 | 1.321 | 1.471 | 33 |

Die letzten vier Zeilen gelten am zweiten CLI mit TX bis 74 und Rest
bis 483. Sie benötigen eine belegte Queue sowie die [Dispatcher- und
Markerbedingungen](heatwait_marker.md), die zugehörigen Tastgrade und
ungeteiltes D unter 65.280. Für 756 muss zusätzlich die [Bettfrist](wait_cut.md)
gelten, insbesondere bei TX ein freies OCF3B ohne verdeckten Treffer,
10 bis 12.500 verbleibende Schritte und unveränderter Timer3 mit Teiler 256.

Unter den [CTC-Bedingungen](wait_resume.md) genügen für die jeweilige
Frist TCNT1 ≤ 2.996 − T und Z-Zeitbasis + TCNT1 ≤ 5.998 − T. Kein
verdeckter Treffer, beide Flagtests frei, TOP rechtzeitig wirksam. Selbst
bei 1.179 sind es an der Z-Probe höchstens 4.819 + 84 + 501 + 4 = 5.408
und damit weniger als 6.002. Wie bei der [Restzeitrechnung](wait_activecut.md)
bleiben 487 Takte, bei ungeteiltem D 483.

## Rechnung

* Bei späterem T genügen D3 ≥ max(1.280, M + 34) und die erste Auswahl
  spätestens bei M. RX liest nach 33 Takten. Die zweite Auswahl liegt
  vor T, sofern T ≥ M + 85 bzw. M + 84. Wenn selbst mit einem Timer1 nach
  RX1 die zweite Wahl vor 1.532 bleibt, genügt bereits T ≥ M + 1.
* Für das erste Byteende x genügt x + 1.280 ≥ D3. Bei durchgehenden
  Bytes und mit der für M eingesetzten TX-Dauer entspricht dies für die
  spätere T-Frist einem verbleibenden TX-Rest von höchstens
  1.246 − alter Rest − F1. Bei kürzerem TX kann M mit der tatsächlichen
  Dauer berechnet werden. Negative Werte erfordern im Modell zusätzliche
  Abstände oder kleinere Kosten. Daraus folgt kein beobachteter Verlust.
* Bei früherem T kostet der Folgedienst für [Terminalwert 7](wait_settings.md)
  bis zu 227 Takte, für [3, 5 und 6](wait_terminal.md) bis zu 149.
  Im zweiten Fall sperrt er sich. Im ersten Fall würden ohne Timer1
  drei RX-Auswahlen bis 1.465 genügen. Ein davor benötigter Timer1 endet
  vor 2 × 1.179 und schreibt TOP 3.000. Die gesamte Rechnung bleibt unter
  2.996. Kein zweiter Timer1 ist erforderlich.
* Mit den jeweiligen Befehlsabständen o aus [wait_settings.py](wait_settings.py)
  und Timerkosten K liegt RX1 spätestens bei M + K + o₁ vor 1.532.
  Für RX2 gilt zunächst M + K + 82 + o₂. Ab 1.532 den letzten Summanden
  durch max(o₃ + 740, o₄ + 654 + 85) ersetzen. Für D3 genügt das Maximum
  aus 1.280, erster Auswahl + 34 und zweiter Auswahl + 34 − 640. Der
  Prüfer kontrolliert auch die dritte Lesung und die Rückkehr des vierten
  RX vor dem fünften Byteende. Bei früherer Empfangslücke endet die Aussage.

## Wiederholung

Wie bei [wait_activecut](wait_activecut.md#nachprüfung), mit aktiven Assertions.

```sh
python3 -B -m unittest joint.wait_activewire_test
python3 -B joint/wait_activewire.py "$SOURCE" "$W/2995.zip" > "$W/wire.log"
tail -1 "$W/wire.log" | sha256sum
```

SHA-256 der letzten Zeile einschließlich LF
`ae4a31e5d359a02da09bbed3d72c600209e4958c04a0565d37586bfcfdc47466`.
Die Tests vergleichen 36 Kombinationen mit der Suche über Dienstfolgen
und gemeinsame Phasen einschließlich benachbarter Grenztakte.
Kein allgemeiner Ausschluss eines Paares, keine Gerätefreigabe.
