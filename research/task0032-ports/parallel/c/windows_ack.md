# H2 · Wann LF59 selbst bei TX2 ins Schieberegister gelangt

**7.794 Takte sind eine notwendige Bedingung für genau eine
vorbereitete Vorgeschichte.** Das [V1-Modell](../../joint/solo_host_check.py)
sendet innerhalb N63 ohne Pause. Damit gewinnt der vorherige RX
bereits vor TX1. Das gilt auch bei langen Statusausgaben. Die
folgende Rechnung grenzt zusätzlich die Drahtlage ein, etwa für
einen Lauf mit früher eingeschobenem RX oder für eine untersuchte
Pause innerhalb eines Pakets. Andere CPU-Folgen brauchen eigene
Lesezeiten.

## Reihenfolge bei M105

Für den normalen, fehlerfreien Pfad im [Quellstand
c48c392c](https://github.com/Nibbels/Repetier-Firmware/tree/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier)
prüft [windows_ack.py](windows_ack.py) die Aufrufstellen.

* Bei leerer Befehls-FIFO und Annahme von N58 im normalen
  Schleifendurchlauf liest `readFrame` bis zu einem vollständigen
  Befehl. Die nummerierte Quittung muss vor Ausführung veröffentlicht
  sein. M105 kann nun einen Bericht ausgeben, danach der periodische
  Dienst `busy: processing`. Erst ein weiterer Leseaufruf kann N59
  annehmen. Ohne weitere Aufträge, Rückstau und Sonderpfade lautet
  die Folge ACK58, eventuell Bericht, eventuell busy, ACK59.
* Der zusätzliche Leseaufruf im `NotBusy`-Nachlauf kann N58 schon
  vor dem nächsten Schleifendurchlauf einstellen. Ist N59 dort
  vollständig und Platz frei, kann ACK59 vor Ausführung von M105
  erscheinen. Auch ein älterer Befehl vor N58 ändert die möglichen
  Reihenfolgen. Für die Rechnung zählt nur die tatsächliche Ausgabe
  **zwischen** beiden LF.
* `stageAck` setzt `pending`. Der unmittelbar folgende Aufruf
  `keepAlive(NotBusy)` kehrt deshalb ohne Aktualisierung von
  `lastBusySignal` zurück. Die 2.000-ms-Prüfung bei `Processing`
  kann schon direkt nach einem frisch quittierten M105 anschlagen.
  Die Temperaturausgabe hat eine eigene Sperre von mehr als 1.000 ms.
  Frische der Messungen und optionale Felder beeinflussen die Länge.
  Nur nummerierte Quittungen erteilen im Modell Kredit.

## Drahtzeit im Fünferfenster

Ab Startbit N58 sei A das Ende von LF58, b das Ende von N62 und
F = 640. N63 beginnt bei max(b, A + F). Eine zusätzliche Pause d
**direkt vor Byte 17** verschiebt das Ende E von N63 auf
max(b, A + F) + 19F + d. Alle anderen Bytes von N63 bleiben lückenlos.
Bei den [drei Restbytes](windows_tail.md) endet Byte 17 bei t + x.
Soll LF59 mit TX2 bei t in den Schieber gehen, muss sein Ende B bei
E − F − x liegen. Für x = 1 bis 13 einschließlich des Gleichstands gilt

> B − A − 7F = 12F − x + max(0, b − A − F) + d = mF + I.

m zählt zusätzliche Antwortbytes einschließlich CRLF. I ist die
Summe tatsächlicher Sendepausen auf dem Draht, auch zwischen
Antwortzeichen. Bei direkter Freigabe durch LF58 und d = 0 sind
nur 7.667 bis 7.679 Takte möglich. Schon ein einziges busy ist
dann zu lang. Im exakten Bettfall mit gesundem vorherigem RX
erfordert dessen rechtzeitiges Ende d ≥ 114 + x. Damit steigt
die linke Seite auf mindestens 7.794. Ohne Zwischenantwort braucht
man mindestens so viel reine Sendepause. Eine gleich lange Lücke
**vor** N63 erfüllt die RX-Bedingung nicht.

Bei vollständig durchgehendem Empfang N58 bis N63 ist E = 65.280.
B müsste bei **64.627 bis 64.639** liegen. Schon N58 und ACK58
brauchen zusammen mindestens 8.960 Takte, N59 endet frühestens
bei 16.640. Die Tabelle lässt Dekodierung und Publikationskosten
optimistisch weg. Alle Werte sind CPU-Takte ab Startbit N58.

| Zwischen beiden LF zusätzlich | m | Untergrenze B | Höchstens mögliche Sendepause I für das Fenster |
|---|---:|---:|---:|
| Keine Ausgabe | 0 | 21.120 | 51.199 |
| busy | 18 | 24.960 | 39.679 |
| Vollständiges T-Beispiel | 66 | 55.680 | 8.959 |
| T-Beispiel und busy | 84 | 67.200 | bereits 2.561 zu spät |

Schon 62 Berichtsbytes und busy schließen diese Lage aus. Der
[gebundene Wiederanlauf](../../joint/solo_restart_gate.md) belegt
busy unmittelbar vor ACK59. Bei Start 156.037.019 und E = 65.280
liegt B bei +97.279, also mindestens 32.640 Takte zu spät. Schon
die Veröffentlichung bei +92.746 liegt nach N63. Dieser Ausschluss
braucht keine Annahme zur Länge des Temperaturberichts.

## UDR-Folge und Freigabe

Im [vorbereiteten Bettfall](../../joint/wait_powered.py) mit Z-Rest
−15, frühem COMPA und später Wiederannahme nach OUT beginnt Timer1 bei
t − 672. Die 9 von ACK59 muss bis t − 640 laufen, CR schon bei
Timerbeginn in UDR stehen. TX1 bei t − 507 schreibt LF bei t − 465.
Erst bei t wechselt LF in den Schieber und UDR wird frei. **TX2
schreibt das nächste Zeichen** bei t + 42, sofern vorhanden.
Die Freigabe des Senders muss bereits aktiv sein. Die Veröffentlichung
des ACK allein belegt keine dieser Lagen.

| Bereits hinter LF59 veröffentlichte Bytes bei Timerbeginn | Folge bei fehlerfreiem TX ohne Resend-Marker |
|---|---|
| 0 | TX2 schaltet ab, 61 Takte. Erste UDR-Lesung bei +1.312. Für x ≥ 1 kein Verlust des dritten Bytes. |
| 1 bis 62 | Kosten von 74 Takten möglich. Erste Lesung im vorbereiteten Fall bei +1.325. |
| 63 bis 64 | LF59 kann nicht mehr im Software-Ring auf TX1 warten. |
| Ab 65 | Auch mit UDR und Schieber ist LF59 schon vom Draht. |

Für die [drei geprüften Bett-Reglerwege](../../joint/wait_column.md)
gilt unter den dortigen Vorlaufbudgets eine stärkere Bedingung.
Ein bei der CLI noch aktiver Sender braucht mindestens 18 Schreib-TX
seit Reglereintritt, unter der zusätzlichen Schieberannahme 20.
Damit LF59 noch auf TX1 wartet, müssen alle diese Entnahmen **vor**
LF59 liegen. ACK59 selbst hat dort nur sechs Bytes. Bei Reglereintritt
braucht es also noch mindestens 12 bzw. 14 ältere Ringbytes vor ACK59.
Für TX2 mit 74 Takten verlangt das insgesamt mindestens 20 bzw. 22
Ringbytes einschließlich LF59 und einem Folgebyte. Die beiden
Quittungen allein reichen auch dann nicht, wenn später ausgegebene
Antworten schon hinter ihnen im Ring stehen. Die zeitlichen und
inhaltlichen Reglerannahmen bleiben für jede Fahrt eigens zu prüfen.

Zwischen den beiden TX-Auswahlen läuft kein Vordergrundproduzent.
Eine vollständige 66-Byte-Ausgabe **nach** ACK59 und vor Reglereintritt
schließt damit die gesuchte Lage ebenfalls aus. N64 kann in diesem
Fall schon früher unterwegs sein. Der [lokale TX-Versuch](../../joint/wait_tx.py)
setzt für 74 Takte ein unnummeriertes `ok` hinter das LF.
Im gesunden Strom ist die Kostenklasse für ein beliebiges normales
Folgebyte übertragbar. Die konkrete Zeichenfolge beweist keine
reale Sendehistorie.

Für frühere Freigabe von N64, andere Restzahlen, Sechserfenster,
Resend und V2 gilt die 7.794-Grenze nicht allgemein. Zur Prüfung ab
`research/task0032-ports` erhält `python3 -B -m parallel.c.windows_ack`
den Quellordner und optional unveränderte gesunde V1-Rohspuren von
`refill` oder `solo_focus`. [Grenztests](windows_ack_test.py) mit
`python3 -B -m unittest parallel.c.windows_ack_test`, NetworkX 3.4.2,
Assertions aktiv. Keine allgemeine Frist- oder Gerätefreigabe.
