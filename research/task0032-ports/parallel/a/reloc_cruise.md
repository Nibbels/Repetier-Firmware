# X44 Solo · N15 bis N46 im V2-Präfix

**Der gemeinsame Schnitt liegt hier nach X458.** Die
[vier V2-Fahrten](reloc_short.md) mit 0, 200, 275 und 500 ms Pause
vor N238 und die [ASCII-Kontrolle](reloc_v2.md) mit 275 ms und
Formatwechsel erst an N271 haben bis einschließlich N47 denselben
aufgezeichneten Vorlauf. Das gilt auch für die fünf getrennt auf
Native ausgeführten Fahrten. Das sind zehn Dateien zu **einer** Zeitlage.
[Bildvergleich](reloc_v2_bind.md) auf #3006/#1442 und
[Übertragung](reloc_pair.md) auf #3007/#1443. Zeiten in CPU-Takten.

## Wo der alte Anschluss scheitert

Auf [#2995](../../joint/wait_rxcruisecut.md) waren X457 und B27436
am äußeren Schleifenkopf erledigt. Hier steigen X457 und X458 bei
122.717.152 und 122.718.898. Erst dann wird B27436 bei 122.719.744
fällig und innerhalb des Timer1 von X458 bedient. Bei dessen RETI
122.720.319 sind 32 Aufrufe und 728 Lesungen bis N44 registriert.
25 Bewegungsplätze sind belegt. X4 ist aktiv, die Heizfreigabe wurde bei
122.550.130 erneuert. Die beiden positiven E-Pulse sind beendet.
Von COMPA-RETI bei 122.520.097 bis zum nächsten COMPA-Flag bei
123.155.008 gibt es keinen weiteren A-Dienst. X702 steigt bei
123.154.983, noch 137.915 Takte nach Ende N46 plus 1.919.

C bezeichnet hier das Startbit N15 bei 120.479.245. Das erste Ende
N45 kommt bei C + 2.318.718, schon **vor** der alternativen
[alten Obergrenze](../../joint/wait_rxcruisespan.md) von +2.321.960.
Ab C bis zu diesem Ende sind 208 TX-Auswahlen gemessen. Keine
512-Annahme nötig. Der Schnitt belegt weder den damaligen
Vordergrund-PC noch SRAM-Inhalte, Tickbearbeitung oder Temperaturwerte.

Zwischen Rückkehr RX 6 und Ende 7 von N45 werden O7493 und 64 Takte
später B27456 fällig. Innerhalb desselben Timer1 gewinnt zuerst B
mit ADC-Veröffentlichung bei 122.802.112, dann O. Auf 494 und 80
Diensttakte folgt RX 7. Lesung nach 537 Takten ab Byteende, Maximum
N46 bei 259. Für alle 704 Zeichen ab N15 liegen Lesung und Rückkehr
binnen 553 und 602 Takten. Damit gibt es hier keine zweite anstehende
Lesung bei RETI.

## Welche anderen Zeitlagen bleiben im selben Ablauf?

Der [Prüfer](reloc_cruise.py) verwendet die
[Auswahlregel](../../joint/wait_rxwindow.md) ohne die alten Fenster.
Gleicher Zustand nach ASCII-Vorlauf, fehlerfreie Zeichen, fünf
Freigaben, gleiche Timerphasen, keine weitere Eingabeänderung.
Wie in `UsbSerial.cpp` gehört der USART dem Treiber. UCSR0A und UDR0
liest nur der gewählte RX, im Piloten bei 0x339a6 und 0x339aa.
RX bleibt aktiviert. Für die Übertragung wird vorausgesetzt, dass
kein fremder Zeiger diese Register adressiert. Das Modell prüft an jeder Befehlsgrenze
zuerst fällige Bytes, dann die IRQ-Auswahl. Eine spätere Ankunft
kann vor der bisherigen RX-Auswahl keine frühere auslösen. Liegt
das Byte spätestens bei der Auswahl vor, bleiben Lesen, TX, Quittung
und nächste Freigabe gleich. Damit gilt der Schritt induktiv.
Bei mindestens 640 Takten Abstand liegt jedes nächste Ende sogar
nach der vorigen RX-Rückkehr.

Für mindestens 640 Takte Hostreaktion nach dem LF von ACK(N−5)
sind die beobachteten Enden die frühesten. Rückwärts begrenzt
jeweils das kleinere von RX-Auswahl und spätestem Folgeende minus
640 die Verzögerung. N47 bleibt fest. Vorwärts summiert der Prüfer
für jedes zulässige Ende genau die bisher möglichen Folgen mit
ausreichendem Abstand. **33 der 704 Byteenden sind verschiebbar**,
insgesamt 5.452.265.715.236.159.484.397.423.380.480 Folgen
einschließlich der Referenz. Sie benötigen zusätzliche Pausen
innerhalb von Rahmen. Bei durchgehend 640 Takten innerhalb jedes
Rahmens bleibt nur die Referenz.

* N44 erlaubt vier Endfolgen. Von den letzten drei Zeichen kann
  ein Suffix um einen Takt später kommen.
* In N45 ist kein Ende verzögerbar. Auch die 504 Takte bis zur
  Auswahl von Zeichen 7 sind kein frei nutzbarer Puffer.
* N46 erlaubt beim letzten Byte 0 bis 132 Takte zusätzlich.

Bei **gesondert geänderter** Hostreaktion für N45 allein sind auch
605 bis 640 Takte nach ACK40 möglich, wenn Zeichen 2 wieder zum
ursprünglichen Termin endet. Das erste Ende liegt dann frühestens
genau bei der Auswahl des höherrangigen Timer1 bei 122.797.928.
Bis zur bisherigen RX-Auswahl bei 122.798.093 konnte RX auch in der
Referenz ab 122.797.963 nicht gewinnen. Für die 35 Takte davor
läuft der gesperrte Eintritt desselben Timer1. Der Prüfer bindet die ELF-Bilder
und die ersten 37 gesperrten Takte aus Eintritt, JMP, 13 PUSH, zwei
IN und EOR. Für den gesamten Rahmen ist das Vorziehen nicht gezeigt.
Andere IRQ-Auswahlen und reale Hostzeiten bleiben offen.

Mit Python ab 3.10, aktiven Assertions, beiden Archivbildern und den vier Rohspurordnern
aus den verlinkten Vergleichen, jeweils direkt mit den JSON-Dateien.

```sh
python3 -B "$A/reloc_cruise.py" "$Z/3007.zip" "$Z/1443.zip" "$SHORT" "$V2" "$SHORT_NATIVE" "$V2_NATIVE"
```
