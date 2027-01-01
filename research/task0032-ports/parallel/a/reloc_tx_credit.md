# Letzte ACK-Bytes während aktiver Bewegung

In den sechs V1-Aufträgen bleiben genau drei der 402 heißen
Reglereintritte mit belegtem TX-Ring. In 384 Fällen ist auch
UCSR0B am Eintritt erfasst. Genau die drei haben UDRIE gesetzt.
Bei den 18 früheren Eintritten ist der Ring leer, zwischen Eintritt
und zweiter Heiz-CLI wird dort kein TX gewählt. Das ersetzt keine
Messung des Enable-Bits beim Eintritt.

| Verlauf | Regler R | Inhalt | Queue | TX aus | TX-RETI | LF fertig | Erstes RX-Ende frühestens | Heiz-CLI 1 / 2 |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| ack | 172094637 | 1 Byte von ok 133 | 40 | 935 | 958 | 1537 | 2177 | 11111 / 24107 |
| gap | 207318280 | 2 Bytes von ok 218 | 40 | 1336 | 1359 | 1938 | 2578 | 8235 / 17122 |
| aligned | 156066079 | 15 Bytes, Status | 0 | – | – | – | N63 läuft bereits | 11364 / 21330 |

Zeiten nach der Spalte R in Takten ab R. In ack fährt X von
5292 nach 5213. Drei X-Anstiege bis zur zweiten Heiz-CLI, der
erste nach 3396 Takten. Im gesamten Segment ändert sich auch
die E-Bilanz. Im hier betrachteten kurzen Reglerstück liegen
weder E-Buchung noch E-Flanke. In gap folgt auf Z 1946 das Ziel
2099, der nächste Z-Anstieg erst bei 25669. In aligned tritt der
Regler zwischen den Aufrufen von N58 und N59 ein.

## Warum die früheste Antwort zu spät für gleichzeitiges TX ist

Für die beiden aktiven Folgen ist n die noch ausstehende Bestätigung.
Das Fenster der fünf Aufträge n bis n+4 ist belegt. Vom letzten
Byte n+4 ist bereits RX zurückgekehrt. Sämtliche empfangenen Bytes
bis R sind gelesen. Die acht zusammenhängenden Bytes von
`ok n\r\n` enden nach acht Bytezeiten ab dem ersten UDR-Schreiben.
N138 bzw. N223 erhalten frühestens am LF-Ende Kredit. Selbst bei
Antwort ohne Verzögerung kostet das erste vollständige Byte 640
weitere Takte. Das sind in beiden Fällen **1219 Takte nach der
letzten TX-Rückkehr**. Die aufgezeichnete Host-Reaktion verbraucht
zusätzlich 640 Takte.

Bis zum frühestmöglichen neuen Byteende kann dessen Termin die
Auswahlfolge im Modell nicht ändern. Bis dahin ist UDRIE gelöscht,
der Ring leer und die erste Heiz-CLI noch nicht erreicht.
Die [ELF-Prüfung](reloc_reg_head.md) schließt eine neue
TX-Veröffentlichung oder Aktivierung von R bis zum Watchdog-Aufruf
einschließlich der betrachteten Interruptwege aus. Darum können
auch spätere Starts und zusätzliche Bytepausen ab diesem **selben**
Präfix keinen TX im Heizfenster erzeugen. Das setzt den sauberen
Speicher-, IRQ- und Transportzustand aus jener Prüfung voraus.
Andere Vorgeschichten, ein größeres Fenster, Antwort vor LF,
weitere Statusbytes oder bereits unterwegs befindliche RX-Bytes
sind damit nicht erledigt. Insbesondere wäre die Rechnung für
aligned unzulässig. Die Heiztermine in der Tabelle gelten nur für
die Originalspuren.

[Prüfer](reloc_tx_credit.py) nach [Paarbindung](reloc_native_pair.md),
mit beiden 21-Datei-Sätzen und erneuter Archiv- und ELF-Prüfung.
Vier Gegenproben verändern LF, UDRIE, letzte alte UDR-Lesung
und nächsten Paketstart einzeln. Alle werden erkannt.

```sh
python3 -B parallel/a/reloc_tx_credit.py "$OBJDUMP" "$A3006" "$N1442" "$A3007" "$N1443" "$PILOT_RAW" "$NATIVE_RAW"
```
