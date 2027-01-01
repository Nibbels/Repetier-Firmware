# X44 · Welche Bytes beim Wiederanlauf noch eintreffen können

**Der [vorbereitete Verlust](wait_powered.md) bei leerer Queue braucht
drei weitere Byteenden. Im Sendefenster des [Wiederanlaufs](solo_focus.md)
bleiben ab einer solchen TX-Auswahl höchstens zwei.** Das gilt auch
bei einem E-Schritt und einem offenen Z-Rest, sofern die folgenden
Bedingungen für den Vorlauf erhalten bleiben.

## Gemessen ab Start

Der [Prüfer](solo_restart_gate.py) bindet die vollständige Spur
`aligned` über [ihren Hash](solo_focus_pins.py) und wiederholt den
[Konturabgleich](solo_focus_check.py). Nach N58 M105 beginnt der
Regler bei 156.092.529. Im Ring stehen die letzten 17 Bytes von
`busy: processing` einschließlich CR und LF. Die letzten 16 Bytes
von N63 enden ab hier bei +170 bis +9.770 im Abstand 640.

Bis zur ersten Heiz-CLI vergehen 12.762 Takte. Davon gehören 6.698
dem Vordergrund, 2.492 Timer1, 861 COMPB, 80 dem Überlauf, 1.312 RX
und 1.319 TX. Die [Aufteilung](../solo_joint_cpu.py) rechnet jeden
verschachtelten Dienst nur einmal. Die beiden Heiz-CLI bei 156.105.291
und 156.114.935 liegen nach dem letzten TX-RETI bei 156.103.674.
Vom Sendestart N58 bis zur Veröffentlichung von `ok 59` gibt es keine
Schritte, E-Buchungen oder COMPA-Aufrufe.

Die erste Veröffentlichung von `ok 59` bei 156.129.765 liegt **vor**
dem Aufruf von N59 bei 156.132.279. Der [Ringabgleich](solo_focus_tx.py)
belegt den Zeitpunkt der Veröffentlichung und das Ende des LF bei
156.134.298. Erst 640 Takte danach startet N64.

## Bedingter Ausschluss bei verschobenen Diensten

Ab Reglereintritt endet der lückenlose Empfang spätestens bei +9.770
mit N63. Es gilt das [Modell mit fünf offenen Befehlen](solo_host_check.py).
Der Vordergrund hat noch kein Byte der Quittung N59 veröffentlicht
und kommt damit erst nach der betrachteten Freigabe an die Reihe.
N64 benötigt alle sieben Antwortbytes auf der Leitung, also allein
4.480 Takte. Das reicht über den gesamten vorbereiteten Verlustfall
mit höchstens 1.335 Takten von TX-Auswahl bis RX1 hinaus.

Sei s die TX-Auswahl vor `0xec26` im Timer1, der die CLI bei `0xe438`
unterbricht. Drei weitere Byteenden bis N63 verlangen s ≤ 8.490.
Ein Abschluss genau bei s zählt vorsorglich als neu. RX und COMPB
sind aktiv und haben Vorrang. Kein früherer Empfangsfehler, kein
verlorenes Flag, [warmes COMPB-Raster](wait_counts.md) mit 4.096
Takten. Bei TX kann kein früherer RX oder COMPB noch ausstehen oder
laufen. Insbesondere belegt kein älteres Byte den Empfangs-FIFO.
Dessen zwei Plätze genügen auch beim Gleichstand. Ein drittes Byte
im Schieberegister und die [Reihenfolge am vierten Start](wait_overlap.md)
sind dafür unerheblich.

Strikt zwischen Eintritt und s müssen mindestens ⌊(s−1)/640⌋ RX und
⌊(s−1)/4.096⌋ COMPB vollständig bedient sein. Mit den [Mindestkosten
der Vektoren](wait_ack.md) bleiben für **alle anderen Arbeiten** höchstens

> s − 66 · ⌊(s−1)/640⌋ − 232 · ⌊(s−1)/4.096⌋ ≤ 7.168 Takte.

Die Maxima liegen bei 8.192 und 8.490. Folglich schließen **7.169**
anderweitig verbrauchte Takte die dritte Ankunft aus. Zu den gemessenen
6.698 eigenen Takten genügen 471 weitere. Allein der vorbereitete Weg
von Timer1-Eintritt bis zum zweiten TX kostet mindestens 712 − 40 = 672
Takte einschließlich des ersten TX, ohne RX oder COMPB. Für diesen Weg
reichen also schon 6.497 Vordergrundtakte bis zur unterbrochenen CLI.
Die Rechnung setzt keine bestimmte Timer1-Phase und keinen bereits
abgeschalteten Sender voraus.

Eine frühere Veröffentlichung der Quittung, ein anderes Sendefenster,
ein unterbrochenes Empfangsraster oder ein kürzerer Vorlauf brauchen
eine eigene Beurteilung. Die Rechnung grenzt diesen ersten Verlust ein.
Sie garantiert keine allgemeine UART-Frist und keine Gerätefunktion.

## Nachprüfung

Ab `research/task0032-ports` erhält das Python-Modul
`joint.solo_restart_gate` mit aktiven Assertions die Datei `aligned`
aus der [Aufzeichnung](solo_focus.md#wiederholen). SHA-256 der
JSON-Zeile mit LF
`ba0b987ba4925cfc4c9889224c749e6845073e1fa41007eb5c5f835ccc8ee948`.
Die [Tests](solo_restart_gate_test.py) prüfen die Grenze unabhängig
durch fortlaufendes Zählen einschließlich der Gleichstände. Zusammen
mit `joint.wait_powered_test` bestehen zehn Tests. `releaseProof=False`.
