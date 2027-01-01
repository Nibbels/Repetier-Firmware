# X44 · Alle erreichbaren dichten Starts von N138 im Reglerfenster

Für das [ACK-Präfix](reloc_tx_credit.md) stimmen die beiden
AVR-Programme in **21.246 einzeln ausgeführten Startlagen und
einer späten Kontrolllage** bis zur Rückkehr aus dem
Watchdog-Aufruf überein. Kein verlorenes Byte, jede begonnene
RX-Bedienung vollständig zurückgekehrt, beide Heizfreigaben
und WDR in jeder Lage. Eine ganze Bytezeit als pauschale obere
Schranke für das Lesen wäre hier falsch.

## Abgrenzung

X44 Solo, #3006/#1442, identische jeweilige ELF in #3007/#1443.
Getrennte Boots mit der V1-Folge ack. Bei R = 172094637 steht
X auf 5288, Y auf 381, Z auf 1024, E netto 293 mit p = 0 und
Vorhalt eins. 40 Bewegungsplätze belegt, ein Kommando im FIFO,
N134 bis N137 bereits im Empfangsring. Das letzte LF von ok 133
liegt im Sendering. Nur der Termin des nächsten Hostpakets wird
verändert. Kein Eingriff in Firmware, Timer, Queue oder Register.

N138 beginnt k Takte nach LF-Ende 172096174, erstes Byteende
nach weiteren 640 Takten. Die 19 Bytes folgen im Abstand 640.
Ohne neuen Empfang bis zur Rückkehr bei 172118059 sind für
k noch 172118059 − 172096174 − 640 = 21245 Takte möglich.
Einschließlich Gleichstand werden alle k von 0 bis 21245
ausgeführt. Bei größerem k liegt das erste Byteende hinter
dieser Rückkehr. Weil das Modell vor dem Byteende keine
RX-Wirkung kennt, bleibt das Präfix dann unverändert.
Kontrolle k = 64000. Die reale Rückkehr unter Empfang wird
für jede Lage neu erreicht, sie wird nicht vorgegeben.

Die [Aufnahme](reloc_x_ack.py) kopiert den vollständigen
Interpreterzustand am Reglereintritt über joint_rx.snapshot.
Der [Durchlauf](reloc_x_body.py) verkürzt alte Diagnosehistorien
mit beibehaltenen Zählerphasen. Die Kontrollen k = 0, 640 und
64000 liefern mit ungekürzten Historien dieselben neuen Ereignisse.
Bei k = 640 stimmen Empfang, TX, Bewegungsflanken, Heiztermine,
beide Grants und sämtliche IRQ-Zeilen mit dem ursprünglichen
durchgehenden ack-Lauf überein. Die abschließende Prüfung vergleicht
den bestehenden RX-Inhalt plus alle neuen Bytes mit dem Ring.
Es gibt keinen COMPA-Aufruf, E-Puls, neue E-Buchung, Queue-Abgang
oder Kommandostart im Ausschnitt. Alle drei X-Schritte laufen
auf der aktiven Bahn. Die sechs COMPB-Termine 39495 bis 39500
enthalten keine neue ADC-Publikation.

## Messung im Interpreter

| Größe je Programm ohne späte Kontrolle | Ergebnis |
|---|---:|
| Byteenden mit UDR und RX-RETI | 308256 |
| N138 vollständig bis zur Rückkehr gelesen | 11202 Lagen |
| Jeweils 1 bis 18 Bytes bis zur Rückkehr | je 558 Lagen |
| Gruppen mit zwei RX bis zur nächsten Lücke | 422 |
| UDR frühestens eine Bytezeit nach Byteende | 179 |
| Davon ein folgendes Byte tatsächlich bis dahin eingetroffen | 177, davon 5 Gleichstände |
| Maximal bis UDR / RX-RETI ab Byteende | 677 / 726 |
| Ab erstem Byteende bis beide RX zurück sind | höchstens 810 |
| COMPB / Overflow bis Vektorbestätigung | höchstens 406 / 617 |
| Timer1 bis Auswahl / RETI | höchstens 402 / 3486 |
| Erste / zweite Heiz-CLI ab R | 9781…11275 / 19875…24107 |
| Watchdog-CALL / WDR ab R | 20499…24731 / 20733…24965 |
| Rückkehr ab R | 23504…24980 |

Bei k = 2583 beginnt die erste Heiz-CLI bei 172105156. Das
zehnte Byte endet einen Takt später. COMPB wird bei 172105216
fällig und von 172105535 bis 172105799 bedient. Das elfte Byte
endet bei 172105797. RX wird bei 172105801 gewählt, liest bei
172105834 und kehrt bei 172105883 zurück. Das zweite RX endet
bei 172105967. Bis zum zwölften Byteende verbleiben 470 Takte.
Das Beispiel ist eine zulässige Folge innerhalb dieses Modells.
Ein einzelner scheinbar zu spät gelesener Wert belegt keinen
Empfangsverlust.

Die Vordergrundeigenzeiten zwischen R, beiden Heiz-CLI, CALL,
WDR und Rückkehr betragen nach Abzug der Vereinigung aller
Interruptintervalle durchgehend 6704, 6820, 624, 234 und 15.
Der [Prüfer](reloc_x_check.py) bewertet gesondert 286618 vollständige
1280er-Fenster nach der [bedingten Timerrechnung](reloc_reg_stream.md).
Bei beibehaltenem Restpfad höchstens 1082 Takte. Für 21216 Gruppen
reicht der Ausschnitt nicht über den vollen Rechenhorizont.
Ihre tatsächlichen Rückkehrzeiten sind in den Messungen enthalten.
Es gilt 286618 + 21216 + 422 = 308256.

Aus den alten Timer3-Freigaben bei 170581640 und 170601634
bleiben bis zu ihren Erneuerungen mindestens 1674260 bzw.
1681390 Takte Reserve vor der jeweiligen Guard-Grenze.
Die [vorige Timer5-Probe](reloc_progress.md) bei 170602107
deckt selbst die späteste Rückkehr noch mit 1681343 Takten
Reserve. Höchstens 38977 Takte vom zugehörigen Tickflag bis
zur Rückkehr. Der neue WDR-Befehl wird tatsächlich erreicht.
Andere Sensorzustände, Pausen zwischen Paketbytes, frühere
abweichende Vorgeschichten, spätere Befehlsausführung und
Heizdienste nach der Rückkehr bleiben außerhalb dieser Aussage.

## Wiederholung

Wie [R0](reloc_reg_phase.md), PyPy 3.11 für die Aufnahme,
C-Module zuerst im PYTHONPATH. A und N sind getrennte neue
Ausgabeverzeichnisse. Die letzte Eingabe ist die gebundene
Timer5-Aufnahme aus reloc_progress.py. Der Auswerter fordert
beide Archivpaare, die Boot- und Programmkarten, vollständige
identische Daten und zehn zurückgewiesene Mutationen.

```sh
pypy3 -B parallel/a/reloc_x_ack.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$A"
pypy3 -B parallel/a/reloc_x_ack.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$N"
python3 -B parallel/a/reloc_x_check.py "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$A" "$N" "$PILOT_RAW/ack" "$T5/ack.t5"
```

SHA-256 je delays.jsonl
`2e1b4e7a9c5de278e2f6a15508a4408390ca52383ac35dc188706b3d823fadb7`.
