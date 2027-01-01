# H2 · Beide Drahtrichtungen am ersten Byte nach einer Sendepause

**Im gesunden V1-Fünfermodell scheidet die genaue
[vorbereitete Folge](../../joint/wait_powered.md) mit zwei TX vor
dem ersten RX für alle 3.979 Byteenden nach dem allerersten aus.**
Bei einer zusätzlichen künstlichen Pause vor N58 bleibt zunächst
auch das erste Byte von N58 offen. Die letzte TX-Ausgabe darf eine
beliebige Quittung oder Statuszeile sein. Eine
[andere Reihenfolge mit vorgezogenem RX](../../joint/wait_inflight.md),
anderer Vorlauf oder ein bereits eingetretener Verlust wird damit
nicht beurteilt. Die V2-Probe liefert keine V1-Vorgeschichte.

## Rechnung für jedes Byte

F = 640 Takte. Das Byte beginnt bei S und endet bei t + x, wobei
t die zweite TX-Auswahl ist und 1 ≤ x ≤ TX-Dauer ≤ 84 gilt.
Der untersuchte Timer1 beginnt p = 672 bis 695 Takte vor t.
UDR ist dann schon belegt. Bei der ersten Öffnung nach 165 Takten
wird TX1 ausgewählt. Dessen Schreibung bei +207 muss bis t im UDR
bleiben. Die [vorige Übergabe in den Schieber](../../joint/wait_train.md)
liegt exakt bei H = t − F = S − x. Sie liegt nach Timerbeginn und
vor der ersten Öffnung. Da UDR schon belegt war, muss bei H ein
früheres TX-Zeichen **enden**. Bei freiem Schieber wäre das wartende
Byte im Modell bereits bei der Schreibung übertragen worden.

1. **Direkter Anschluss auf RX.** Bei S endet bereits der Vorgänger.
   Das ist p + x − F = 33 bis 139 nach Timerbeginn. Er gewinnt bei
   +165 vor TX1. Das setzt freigegebenen, intakten RX voraus.
2. **Pause bis zum Kredit.** Q sei das vollständige LF der Freigabe.
   Startet der Sender bei S = Q + F, müsste bei H = Q + F − x ein
   weiteres TX-Zeichen enden. Zwischen Q und Q + F ist kein zweites
   Zeichenende möglich, selbst bei beliebigem Sendestau. Auch eine
   Sendepause auf TX hilft in diesem Fall nicht.

Der [Sender](../../joint/solo_host_avr.py) setzt für N20 bis N232
S auf das Maximum aus dem Ende des vorherigen Pakets und LF von
ACK(N−5) plus F. Bei Gleichheit reicht schon Fall 1. Das Bytebudget
bindet nicht, denn fünf Pakete benötigen höchstens 95 von 127 Bytes.

| [Gepufferte Folge](windows.py) einschließlich M400 und M140 S0 | Anzahl | Ausschluss |
|---|---:|---|
| Erstes Byte N15 | 1 | eigener Startzustand |
| Weitere Bytes innerhalb der Pakete | 3.762 | Fall 1 |
| Erstes Byte N16 bis N19 | 4 | Fall 1 |
| Erstes Byte N20 bis N232 | 213 | Fall 1 oder 2 |

Eine eigens verzögerte Freigabe eines Pakets ändert nur die
Einstufung seines ersten Bytes, wenn danach wieder das Modell gilt.
Für N58 mit Sonderpause bleiben also 3.978 Ausschlüsse. In der
Fehlerfahrt sind Wiederholung, Synchronisationsbytes und erneute
Kredite getrennt zu bewerten.

## Zusätzliche Pause und Restphase

Für ein späteres erstes Startbit sei D = S − Q − F ≥ 0. Bis H
müssen nach Q genau k ≥ 1 weitere TX-Zeichen geendet haben. Bei
insgesamt I Takten wirklicher Leerlaufzeit auf TX zwischen Q und H
folgt aus H = Q + kF + I die notwendige Bedingung

> D = (k − 1)F + I + x.

Bei lückenloser Ausgabe seit Q schließen damit auch ganze Vielfache
von 640 als Zusatzpause diese Überlagerung aus. Sonst muss der
Rest von D − I modulo 640 zwischen 1 und der TX-Dauer liegen,
bei D ≥ I + 1. Für den konkreten Verlustfall mit 74 Takten am Bett
und Z-Rest −15 engt die [FIFO-Rechnung](windows_tail.md) den Rest
auf 1 bis 13 einschließlich Gleichstand ein. Ein Rest von null
ist nicht Teil der vorbereiteten Probe. Mit D = 640 und I = 639
passt rechnerisch bereits x = 1, k = 1. Ohne Wissen über TX-Lücken
und Bytefolge folgt daraus keine allgemeine USB-Frist. Die
[7.794-Takt-Grenze](windows_ack.md) gilt nur für die dortige
Sonderlage von LF59.

## Alte Ausgabe im späten N58-Fenster

In [pause und aligned](../../joint/solo_focus.md) ist nach ACK57
`wait` die letzte alte Ausgabe, bei 140.843.458 vollständig
veröffentlicht. Bei Befehl 50 sind zwölf Bewegungsplätze belegt.
Bis zum ersten neuen Byteende gilt bei Vorverlegung des Starts
dieselbe alte Geschichte, solange kein anderes Ereignis geändert
wird. Für D gelten die [Bedingungen der X-Buchung](../../joint/wait_xdrain.md)
und die [reguläre Platzfolge](../../joint/solo_txturn.md).

* Nach Abzug von maximal vier Aufwärmplätzen oder eines begonnenen
  Platzes bleiben wenigstens acht vollständige Bewegungsplätze.
  N52 bis N57 brauchen höchstens sechs. Damit liegt N52 mit seinen
  80 X-Schritten noch vollständig vor uns. Zusammengelegte
  Wiederholungen verkürzen die Schrittfolge nicht.
* Selbst bei vollem Sendering und noch ausstehender Freigabe genügen
  72 vollständige X-Buchungen zum Abschalten von UDRIE0. Ab Flanke
  73 bleiben sieben Innenabstände bis Flanke 80. Schon mit nur
  [383 Takten je Abstand](planner.md) und zwei Zeichenzeiten für
  die Hardware ist der Draht spätestens 1.401 Takte vor Flanke 80 frei.
* Die [Timer1-Auswahl I55](planner.md) zur letzten Y-Flanke von N55
  folgt später. Ab Startbit I55 − 639 sind damit auch am Startbit
  mindestens 762 Takte Reserve. Alte Ausgabe kann vor der ersten
  neuen Ankunft keine der beiden TX-Auswahlen mehr auslösen.
  Die Aussage reicht bis zum ursprünglichen Start, ohne neue
  Veröffentlichung dazwischen. Für frühere Starts muss man den
  Abschaltzeitpunkt oder die erreichten Schritte separat belegen.

Daraus folgt keine Frist für die Bearbeitung von M105 oder den
Anschluss von N59. [Prüfer](windows_stream.py) und
[Grenztests](windows_stream_test.py) ab `research/task0032-ports`
mit NetworkX 3.4.2, Assertions aktiv, als Module
`parallel.c.windows_stream` und `unittest parallel.c.windows_stream_test`.
Die alte Tiefe und Publikationszeit stammen aus der Referenz,
keine erneute Ausführung, kein Hardware- oder Freigabenachweis.
