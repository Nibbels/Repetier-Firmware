# X44 · Vier aufeinanderfolgende Bytes während der Heizfreigabe

**Bei vorbereitetem Z-Warten kann das UART-Modell das dritte Byte
verlieren, wenn die E-Uhr vor dem ersten Empfang einen Schritt ausgibt.**
Das Ergebnis stimmt auf Arduino #2995 und #3000 sowie Native #1431
und #1436 überein. Es genügt ein normaler TX ohne Resend-Marker.
Der gemeinsame Eintritt aus einem vollständigen Druck ist offen.
Die Tabelle ist keine Schätzung der Ausfallhäufigkeit.

## Was wird im Modell sichtbar?

[Die Ausführung](wait_overlap.py) benutzt die
[vorbereiteten Register und Timer](wait_erx.md) mit einem ausstehenden
E-Schritt. Die Empfangsfolge beginnt ohne älteren Rückstand bei der
letzten TX-Auswahl. Das erste Byte ist bereits unterwegs.
Sein Abschluss liegt zwischen Takt 1 und dem Ende dieses TX.
Drei weitere Byteenden folgen jeweils 640 Takte später.
Die beiden Zeilen je TX unterscheiden die Reihenfolge bei
zeitgleichem Eingang und abgeschlossener UDR0-Lesung.

| TX | Reihenfolge bei Gleichstand | Erstes Lesen | Byte 3 verloren | Byte 3 erhalten, strenge Grenze verfehlt | Strenge Grenze erfüllt |
|---|---|---:|---|---|---|
| 74 ohne Marker | Eingang zuerst | 1.343 | 1–31 | 32–63 | 64–74 |
| 74 ohne Marker | Lesen zuerst | 1.343 | 1–30 | 31–63 | 64–74 |
| 84 mit Markertreffer | Eingang zuerst | 1.353 | 1–41 | 42–73 | 74–84 |
| 84 mit Markertreffer | Lesen zuerst | 1.353 | 1–40 | 41–73 | 74–84 |

Alle Angaben in den letzten drei Spalten sind Zeitlagen des ersten
Byteendes ab TX-Auswahl. **Bei umgekehrter Dienstreihenfolge** liest
RX1 vor dem E-Schritt bereits bei 1.110 bzw. 1.120. Dann bestehen
alle 74 bzw. 84 Zeitlagen unabhängig von der Gleichstandsregel.

Der Prüfer führt je Bild 632 Fälle aus. Das sind 74 + 84 Zeitlagen,
zwei E-Positionen und zwei Gleichstandsregeln. Der 74er verwendet zwei
aufeinanderfolgende TX-Dienste mit je 74 Takten. Die letzte TX-Auswahl
liegt bei TCNT1 = 672, B = −583. Beim 84er sind es 78 und 84 Takte,
TCNT1 = 676 und B = −587. In beiden Fällen verbleiben ab der
CLI `0xec26` genau 611 Takte, danach benötigt `0xe438` weitere 392
bis zur ersten Öffnung. Gewinnt COMPA, kommen 231 Takte für den
E-Schritt und zwei für POP hinzu. RX braucht dann 33 bis zum Lesen.

## Zwei unterschiedliche Grenzen

Für ein erstes Byteende bei x endet Byte drei bei x + 1.280.
Bis dahin muss der erste Lesezugriff für den strengen Nachweis
abgeschlossen sein, Gleichheit genügt nicht. Das Ereignismodell aus
`tools/task0032/usart_rx.py` unterscheidet davon den tatsächlichen
Verlust im simulierten Empfänger. Ein fertiges Byte darf bei vollem
FIFO noch im Schieberegister bleiben. Erst der nächste erkannte Start
verdrängt es. Im gewählten Modell liegt dieser Start 608 Takte vor
dem vierten Byteende, also bei x + 1.312. Das erklärt den Abstand
der beiden Grenzen und die einzelne unentschiedene Zeitlage.

Der [Zeitversuch mit zwei zusätzlichen Öffnungen](wait_slots.md)
prüft eine mögliche Abhilfe auf derselben Vorbereitung.

Die [Gegenproben](wait_overlap_test.py) prüfen die Gleichheit an
beiden Grenzen. Der Lauf vergleicht die Rechnung mit den Ereignissen,
den gelesenen Byte-IDs und dem Softwarepuffer. Im Verlustfall liegen
zwei Bytes im Ring, der UART hat den Überlauf vorgemerkt. Das vierte
Byte ist bei der ersten Empfangslücke noch unterwegs. Die spätere
Reaktion des Parsers und eine Wiederholung durch den Host sind offen.
Bei der strengen Grenze und frühestem ersten Abschluss bei Takt 1
müsste der erste Lesezugriff für diese beiden Beispiele um mindestens
63 bzw. 73 Takte vorgezogen werden.

## Gültigkeit und Wiederholung

Die E-Ausgabe steht auf vorwärts, Advance ist aktiv, ein Schritt
ist offen, der Rest ist null. Die vorherige Bewegung, die gemeinsame
Erreichbarkeit mit beiden TX-Diensten und dem Heizticket sowie die
physische Abtastung sind ungeklärt. Der Test verändert weder die
Firmware noch die Baudrate. Die [vier Druckläufe](../solo_pair_audit_timers.md)
haben dieses Adresspaar nicht getroffen. Der frühere [Zeitnachweis](wait_window.md)
verlangt eine spätere erste COMPA-Auswahl und bleibt bedingt gültig.

Mit den [Referenzeingaben](../solo_auto.md#wiederholen) aus
`research/task0032-ports` ausführen. Ein erfolgreicher Vergleich
bestätigt die Wiederholbarkeit einschließlich der modellierten
Verluste. `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.

```sh
python3 -B joint/wait_overlap.py "$W/source" "$W/2995.zip" "$W/1431.zip" \
    "$W/3000.zip" "$W/1436.zip" --jobs 4
python3 -B -m unittest joint.wait_overlap_test
```

SHA-256 der gemeinsamen Ausgabe bei einem und vier Prozessen
`f1213d713919855bf4022a51b04b90fdbf6e6197c47d11446853e2727d96f65e`.
