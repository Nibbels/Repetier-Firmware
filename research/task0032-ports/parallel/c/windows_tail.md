# H2 · Statuspakete und Restbytes an der Heizfreigabe

**Der genaue [vorbereitete Verlustpfad](../../joint/wait_powered.md)
kann kein inneres Byte einer lückenlosen Folge treffen.** Unmittelbar
davor hätte RX bereits bei der ersten Öffnung Vorrang vor TX.
Eine andere Folge mit früherem RX bleibt möglich. Für A und D sind
drei voneinander unabhängige Bedingungen zu unterscheiden.

## 1. Wann passt die erste TX-Auswahl?

Zeitnull ist hier die Auswahl von Timer1. Der zweite TX unmittelbar
vor `0xec26` beginnt in der Vorbereitung bei p = 672 bis 695.
Endet das erste betrachtete Byte x = 1 bis höchstens 84 Takte danach,
endet sein direkter Vorgänger ohne Drahtpause bei p + x − 640,
also bei +33 bis +139. Die erste Öffnung bei +165 muss dann RX
bedienen. Der geplante erste TX ist ausgeschlossen. Voraussetzung
sind intakte UART, freigegebener Empfang, keine frühere Lücke durch
Verlust und genau diese Auswahlfolge.

Geht eine Pause von d Takten zwischen den Bytes voraus, muss der
vorige RX bereits vor Timer1 abgeschlossen sein. Ein laufender RX
erlaubt keine Verschachtelung. Selbst wenn man Gleichheit und sofortige
Auswahl zulässt, braucht es d ≥ p + x − 640 + Kosten(RX). Für die
Bettprobe mit TX 74, Z-Rest −15, p = 672 und x = 1 sind das 99 Takte
bei 66 Mindestkosten und **115 Takte** bei regulär übernommenem Byte
mit 82 Takten. Die Ankunft des allerersten Bytes nach einer genügend
langen Pause bleibt offen. Der [frühere Ablauf mit zusätzlichem
RX](../../joint/wait_inflight.md) hat einen verschobenen TX-Beginn.
Dessen V2-Vorbereitung ist keine V1-Fahrt.

## 2. Wie weit darf der Empfang nach Reglereintritt reichen?

Jetzt zählt s ab Eintritt in die Temperaturregelung. Wie beim
[Nachweis für N58](../../joint/solo_restart_gate.md) seien vor dem
kritischen TX mindestens 6.698 Vordergrundtakte und 672 weitere
Takte **außerhalb** RX und COMPB nötig. Die 6.698 sind der gemessene
Wert von `aligned`, als Bedingung für andere Fälle zu prüfen.
Das warme 4.096-Takt-Raster, ununterbrochene RX-Bereitschaft, Vorrang
beider Vektoren und vollständige Bedienung älterer Ereignisse vor TX
gelten weiter. Bei durchgehenden Byteenden bis zum fraglichen TX gilt

> s ≥ 7.370 + 232 · ⌊(s−1)/4.096⌋ + 66 · ⌊(s−1)/640⌋.

Die kleinste Lösung ist 8.692. Ist das letzte mögliche Byteende bei
höchstens **+9.971**, bleiben höchstens zwei Abschlüsse ab s. Ein
Gleichstand am linken Rand zählt vorsorglich mit. Ohne Gutschrift
für RX, auch bei Drahtlücken, genügen s ≥ 7.602 und ein tatsächliches
letztes Ende bis **+8.881**. Keine spätere Freigabe darf davor neue
Bytes liefern. Das ist zum Beispiel erfüllt, wenn die nächste benötigte
nummerierte Quittung bis nach der Heizfreigabe unveröffentlicht bleibt.
Eine bloß noch unvollständige Übertragung ist getrennt zu prüfen.

Für einen lückenlosen Block ab erstem Startbit nennt die Tabelle
jeweils Bytezahl und frühesten ausreichenden Reglereintritt in
CPU-Takten. Es gilt die jeweils angegebene Grenze für das letzte
Paket. Die Regler- und Timerannahmen gehen nicht aus der Paketlänge hervor.

| M105 am Anfang | 5 Pakete | 6 Pakete | 7 Pakete |
|---|---:|---:|---:|
| N58 | 83 / 43.149 | 102 / 55.309 | 121 / 67.469 |
| N109 | 79 / 40.589 | 98 / 52.749 | 117 / 64.909 |
| N160 | 79 / 40.589 | 98 / 52.749 | 117 / 64.909 |
| N211 | 83 / 43.149 | 98 / 52.749 | 117 / 64.909 |

Bei [fünf offenen Befehlen](windows.md) erlaubt erst die vollständige
Quittung des M105 den sechsten, die nächste Quittung den siebten.
Bei sechs Krediten erlaubt schon das quittierte M105 sieben Pakete
seit Beginn des Blocks. Sieben gleichzeitig offene Befehle sind
damit nicht vorausgesetzt. Im Lauf `aligned` folgt der Reglereintritt
bei +55.510 und das letzte Ende N63 bei +65.280. Für die
[beobachteten Sechserfolgen nach dem zweiten wait](../../joint/solo_restart_six.md)
gelten ab Startbit N54 bedingt +45.069 bei 86 Byte nach Antwortverlust
und +52.749 bei 98 Byte nach Befehlsverlust. Die Nachforderung mit
70 verbleibenden Bytes liegt zu früh für diesen Ausschluss.

## 3. Reichen drei Restbytes für den Verlust des dritten?

Zeitnull ist nun die zweite TX-Auswahl, der Empfangs-FIFO ist leer.
Der [Prüfer](windows_tail.py) gibt dem [USART-Ereignismodell](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/tools/task0032/usart_rx.py)
die letzten ein bis vier Bytes von N63 und gegebenenfalls den Anfang
von N64. Bei den drei Restbytes enden die Bytes 17 bis 19 des 19-Byte-G1
bei x, x + 640 und x + 1.280. Das letzte ist das zweite Prüfbyte.
N64 darf im Fünfermodell frühestens 640 Takte nach LF59 und erst
nach Ende N63 beginnen. Sein erkannter Start liegt damit frühestens bei

> max(x + 1.280, LF59 + 640) + 32.

Bei **vorgegebener** erster UDR-Lesung nach 1.325 Takten gilt die
strenge Drittbyte-Frist ab x = 46. Für x = 1 bis 74 liefert die
gesonderte Verlustprobe bei frühestmöglichem N64 die folgenden
Phasenzahlen. Die Fälle +653 und +654 prüfen die rechnerische
Grenze, keine nachgewiesenen LF-Termine der vorbereiteten UART.

| Ende LF59 | Drittes Byte verdrängt | Gleichstand | Erhalten |
|---|---:|---:|---:|
| Keine Freigabe | 0 | 0 | 74 |
| +640 | 12 | 1 | 61 |
| +653 | 0 | 13 | 61 |
| +654 | 0 | 0 | 74 |

Für LF59 bei +640 muss zudem N63 schon so früh beginnen, dass LF58
spätestens bei x − 18·640 endet. Selbst für x = 13 bleiben zwischen
beiden LF außer den sieben Zeichenzeiten von ACK59 mindestens 7.667
Takte für weitere Ausgabe oder Pausen. Mit der erforderlichen Pause
vor Byte 17 aus Abschnitt 1 sind es bei gesundem Vorgänger mindestens
7.794 für jedes x von 1 bis 13. Die nackten direkt aufeinanderfolgenden
ACKs genügen nicht. Ein Temperaturbericht kann die Zeitlage ändern.

Die 2.368 USART-Fälle prüfen beide Ereignisreihenfolgen bei Gleichstand.
Sie unterstellen einen Lesezeitpunkt und trennen den Drahttest von
der CPU-Vorgeschichte. Insbesondere erlaubt die Tabelle **keinen**
Schluss auf einen Verlust im laufenden Druck. Ein späterer vierter
Start kann das Ergebnis verbessern. Die Sperre des Softwarepuffers
garantiert ihrerseits keine rechtzeitige UDR-Lesung.

## Nachprüfung

Mit aktiven Assertions und NetworkX 3.4.2 ab `research/task0032-ports`
erhält `parallel.c.windows_tail` das Quellverzeichnis von
`c48c392c0f0d8cd2fa074e57079126c48d5ed70c`. Das unittest-Modul
`parallel.c.windows_tail_test` prüft die Grenzen und Gegenfälle.
Die geprüften Vektorpreise stammen aus [den beiden
Programmbildern](windows.md). Die beiden Sechserblöcke sind an die
Prüfsummen des PTY-Laufs 53128846559 gebunden. `runHistory=False`,
`releaseProof=False`.
