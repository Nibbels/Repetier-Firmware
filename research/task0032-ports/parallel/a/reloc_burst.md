# Nach der ersten RX-Lücke bei neuem E und offenem Z

Anlass sind [127 mögliche Ankünfte](reloc_arms.md#verschobener-nachschub-in-pause)
vor der nächsten E-Freigabe in pause. Die ersten beiden Bytes bilden
bis einschließlich Gleichstand bei der ersten UDR-Lesung ein
zusammenhängendes Stück. Für das dritte und die folgenden Bytes
zählt die Ausführung nach der Lücke. Zeitachse wie bei der
[Nachschubprüfung](reloc_refill.md) im lokalen Pilotlauf auf f37aed6b.

Der [Ablauf](reloc_burst.py) verwendet dieselben Argumente wie
[reloc_refill](reloc_refill.py). Ab dem gemeinsamen Start und G28
bleibt der AVR bis 134.769.142 identisch. Nur der schon vorgemerkte
Hostblock wird zeitlich versetzt. Je Kindprozess beginnt N58 M105
in einem der 127 Takte ab 134.769.502. Hinzu kommen beide unmittelbar
benachbarten Starts. Der erste Byteabschluss folgt jeweils 640 Takte
nach Beginn. Die Fortsetzung verwendet die wirklichen Quittungen,
dieselben fünf offenen Zeilen und den ursprünglichen Byteabstand.

[Prüfer](reloc_burst_check.py) mit den vier Eingaben wie bei
[reloc_refill_check](reloc_refill_check.py). Der vollständige Lauf
verlangt alle 129 Dateien. Eine ausdrücklich angegebene Anzahl
dient der Diagnose. Der gemeinsame Teil prüft mit den
[Werkzeugen von C](https://github.com/Nibbels/Repetier-Firmware/tree/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c)
Draht, UART, Puffer, Entnahme, Saldo und beide Planerprüfungen.
Die hier betrachtete Fahrt wechselt an einer anderen Stelle zur
veränderten Eingabe als die beiden älteren Versuche. Deren
vollständige Prüfung wurde nach der Erweiterung wiederholt und
liefert bytegleich die beiden bisherigen Zeilen mit SHA-256
`b74338bb17aa1ef89046de2221acc937e2def36bc922ba6d48696023f75ea225`.

## Erste Grenze

Bei Beginn 134.769.501 wird das erste Byte bei 134.770.174
gelesen. Es liegt bei der nachfolgenden E-Freigabe im Ring.
Einen Takt später erreicht es die alte Auswahlstelle nicht mehr.
Bei der neuen Freigabe um 134.770.299 wartet es in der UART.
Die Lesungen erfolgen bei 134.770.908 und 134.770.992. Die erste
Lesezeit ist 766, die zweite 210 Takte. Das dritte Ende liegt
430 Takte hinter der zweiten Lesung. N59 erhält in diesem Verlauf
bei Belegung 26 beide Anschlüsse, N60 und N61 folgen. Die Messung
endet mit der Entnahme von N61 aus der Befehls-FIFO, vor Beendigung
der Bewegungen. Die Prüfung dieses Übergangs setzt die vollständige
Prüfung der übrigen Ankünfte nicht voraus.
