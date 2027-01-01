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

## Anschluss bis zur Entnahme von N61

**Alle 127 Starts und die Nachbarlagen bestehen.** Bis zur
Entnahme von N61 werden je 159 weitere Zeichen fehlerfrei gelesen.
N59, N60 und N61 schließen bei beiden Planerprüfungen an. Der
Bewegungsvorrat läuft nicht leer. Innerhalb der 127 Lagen gelten
folgende zusammengehörige Bereiche in Takten ab Reset.

| Beobachtung | Kleinster Wert | Größter Wert |
|---|---:|---:|
| Erstes Byteende bis UDR | 640 | 766 |
| Zweites Byteende bis UDR | 84 | 210 |
| Erstes TX ab letztem Ende N58 | 9.853 | 9.979 |
| Erste Anschlussprüfung N59 | 134.900.834 | 134.901.120 |
| Zweite Anschlussprüfung N59 | 134.919.023 | 134.921.141 |
| Veröffentlichung N59 | 134.921.414 | 134.921.700 |
| Entnahme N61 | 135.145.019 | 135.154.451 |

Dann stehen 28 Bewegungen aus, 95 Bytes liegen im Empfangsring.
Die E-Pulse abzüglich Vorhalt zuzüglich offenem Saldo ergeben
jeweils 58. Der vorherige Reglerdurchgang gehört zu Tick 77
mit Flag 133.643.776. Die beiden Heizprüfungen und alle früheren
Eintritte stimmen mit dem unveränderten Vorlauf überein. Bis zum
nächsten Flag bei 135.245.312 verbleiben bei Messende mindestens
90.861 Takte. Folglich ist in diesen Lagen die fragliche Heiz-CLI
nicht zugleich mit der N58–N63-Folge erreichbar.

Die [Zeitlagen von D](https://github.com/Nibbels/Repetier-Firmware/blob/c2775f75e1cf1b2a59b3c581f9e7024d47234277/research/task0032-ports/parallel/d/burst_edges.md)
unterscheiden weitere 49 zweite Enden zwischen UDR-Lesung und
RX-Rückkehr. Dazu kommen zwei zwischen Rückkehr und Auswahl.
Alle 178 Lagen stimmen bis zur zweiten Lesung überein. Diese
Gleichheit erfasst nicht den späteren Verlauf aller 178. Für
die weiteren Enden bei früherem Regler ist die [gemeinsame
Schranke von C und D](https://github.com/Nibbels/Repetier-Firmware/blob/c2775f75e1cf1b2a59b3c581f9e7024d47234277/research/task0032-ports/parallel/d/credit_x.md)
an eigene Voraussetzungen gebunden.

## Vier Grenzen innerhalb eines Schreibbefehls

In zwei Takten schreibt STS nach TIMSK0 (0x2b370) oder in den
FIFO-Zähler (0x2cc58). Der Beobachter sieht den Schreibzeitpunkt
t noch vor dem Aufruf der nächsten Instruktionsgrenze. Ein Byteende
bei t oder t−1 steht schon auf der Leitung fest. Das Modell
übernimmt es erst nach dem Schreibaufruf. Der Prüfer fordert für
die beobachtete UART die Belegung vom Eintritt t−2 und zusätzlich
die physikalische Belegung bis t, jeweils unter Beachtung aller
UDR-Lesungen. Beide Werte sind an vier Stellen verschieden, bei
Sendestarts 134.769.511/512 und 134.769.612/613. Alle vier gezielt
vertauschten Belegungen werden abgelehnt. Die [alte Paarprüfung](reloc_refill.md)
behält ihre Ausgabesumme.

14 Gegenproben. SHA-256 über die 129 aufsteigenden dezimalen Starts
mit je Nullbyte und binärem SHA-256 der Rohdatei
`e3a41aad0f03d1d32b77f3db84f6b7626110aad1c2770735410f1a81b70b3c59`.
