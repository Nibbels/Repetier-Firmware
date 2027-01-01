# X44 · Sechs offene Befehle beim Wiederanlauf

**In beiden [Modellfahrten](solo_window.md) ist zwischen dem ersten
neuen Startbit und dem ersten neuen G1-Aufruf kein Heizregler
angelaufen.** Bei verschobener Heizfreigabe unterscheiden sich die
beiden Fälle. Alle Zeiten im Folgenden zählen ab dem Startbit von
N54 nach dem zweiten `wait`, bei 16 MHz und 250 kBaud.

## Was die beiden Spuren zeigen

Der [Prüfer](solo_restart_six.py) kontrolliert die [gebundenen
Rohdaten](solo_window_pins.py) ab Start und wertet die erneute
Übertragung getrennt aus. Beim Leerwerden der Bewegungsqueue stehen
die tatsächliche und die nominelle Z-Position auf 561 und 563.
Die Korrektur an `0x46a` und `0x46e` ist mit −2 und −2 ausgeglichen.
Nach 352 bzw. 353 Takten folgt der letzte E-Rückschritt. Ein leerer
COMPA beendet den Dienst noch vor N54. Bis zum ersten G1-Aufruf
bei +106.582 bzw. +358.723 gibt es keine weitere E-Buchung, keine
erneute COMPA-Auswahl und keinen Z-Puls.

## ack · Das Empfangsfenster vor der Quittung N55

N54 bis N59 ergeben 86 Byte. Ihr letztes Byte endet bei +55.040.
Das LF der Temperaturausgabe auf N54 wird bei +56.179 veröffentlicht,
`busy: processing` beginnt bei +68.003. Erst `ok 55` gibt N60 frei.
Im [Sendermodell](solo_window.py) gilt nach dieser einmaligen
Sechserfolge wieder das Fünferfenster. `ok 55` wird bei +88.229
veröffentlicht und endet bei +92.762.

Für einen Reglereintritt nach der Temperaturausgabe und vor der
Veröffentlichung von `ok 55` ist die erste Folge bereits vollständig.
Selbst bei früherem Eintritt ab **+45.270** bleiben bis zum Ende
noch höchstens 9.770 Takte. Unter den [Bedingungen für den
Empfangsrest](solo_restart_gate.md) einschließlich 7.169 Takten
außerhalb RX und COMPB bis zum kritischen TX entfallen damit drei
weitere Byteenden. Auch hier muss die Veröffentlichung der nächsten
Quittung bis nach der Heizfreigabe warten.

## gap · 70 weitere Byte trotz leerer Queue

Die abgewiesenen N54 bis N59 umfassen 98 Byte bis +62.720. Schon
bei +18.099 veröffentlicht der Vordergrund die ganze 17-Byte-Antwort
`\r\nResend:48\r\nok\r\n`. Noch 70 Byte sind unterwegs. Hier reicht
das Argument über den Empfangsrest nicht aus. Die zeitweilige
Resend-Sperre im Softwarepuffer schützt auch nicht vor einem
Hardwareüberlauf im Modell.

Dafür sind die beiden UART-Richtungen zeitlich versetzt. Bei anfangs
leerem Sender endet die erste UDR-Schreibung bei +18.152. Bis das
Schieberegister den nächsten Wert übernimmt, hat jedes weitere
Schreiben mindestens 350 Takte Reserve. Die folgenden UDR-Freigaben
liegen daher bei 18.152 + 640 · k. Eingangsbytes enden bei 640 · n.
Das nächste Ende liegt jeweils **408 Takte nach der Freigabe**.
Im tatsächlichen Lauf folgen die TX-Auswahlen mit 0 bis 248 Takten
Verzögerung. Bei allen 18 TX-Diensten einschließlich der ersten
Schreibung und der abschließenden Leerprüfung liegen zwischen Auswahl
und nächstem Eingangsbyte mindestens 160 Takte.

Beim [vorbereiteten zweiten TX](wait_powered.md) vor `0xec26` ist
der unmittelbar vorangehende NOP bei `0xec24` eine freie Auswahl.
Bei aktivem Sendeinterrupt wäre eine ältere Freigabe dort schon zum
Zug gekommen. Die [bereits gefüllte UART](wait_train.md) gibt UDR
daher zur Auswahl selbst frei. Dasselbe gilt beim [vorgezogenen
Empfang](wait_inflight.md) an der früheren Öffnung. In beiden Fällen
endet kein neues Byte innerhalb der höchstens 84 TX-Takte. Damit
entfällt die für den vorbereiteten Verlust benötigte Überlagerung.

Allgemeiner darf die TX-Auswahl gegenüber diesem Raster um **−231
bis +323 Takte** verschoben sein. Darin zählen zusammen Änderungen
der ersten Schreibung, Sendelücken und Verzögerung bis zur Auswahl.
Der Abstand zum nächsten Byteende beträgt dann 639 bis 85 Takte.
Bei −232 entsteht Gleichstand am Anfang, bei +324 am Ende des
längsten TX. Außerhalb der Grenze ist ein Verlust damit weder
belegt noch ausgeschlossen. Die 350 Takte Schreibreserve messen
eine andere Größe. Keine allgemeine Frist für andere Serverfenster,
beliebige Interruptfolgen oder Hardware.

## Nachprüfung

Mit aktiven Assertions ab `research/task0032-ports` erhält das
Python-Modul `joint.solo_restart_six` das [Verzeichnis mit ack und
gap](solo_window.md#wiederholen). SHA-256 der JSON-Zeile mit LF
`7ff622d3ec4854c01b5b092e46e1f9c329280d27f5652f2410609c9b3a03c1e5`.
Die [Grenztests](solo_restart_six_test.py) prüfen Schreibfenster,
Gleichstände und eine verspätete Auswahl. `releaseProof=False`.
