# Solo X44 · Dauer der Reservierung einer Heizprobe

[Der Prüfer](solo_auto_ticket.py) senkt die breite Grenze ab
`0xe438` von 544 auf **537 Takte** und ab `0x1f414` von 320 auf
**311 Takte**. Für `0xec26 × 0xe438` genügt damit für den direkten
Weg zur ersten RX-Lesung **84 + 625 + 537 + 33 = 1.279 < 1.280**,
auch ohne [Z-Kalibrierungsbedingung](solo_auto_zlimit.md).
Eine Auswahl von COMPA oder einem neuen Timer1 vor RX kostet
zusätzliche Zeit. Für die ganze Folge genügen in diesem Paar im
breiten Modell zum Beispiel beide Auswahlen ab Takt 1.415.
Die Aussage endet an der ersten Empfangslücke.

## Anzahl der gleichzeitig reservierten Kanäle

Die [bisherige Prüfung](solo_auto_sample.md) schließt den dritten
Kanal aus. Für die beiden übrigen bestimmt der Prüfer die Lebensdauer
im Vordergrund des verknüpften Programms. Jede Reservierung gehört zu
einem der drei lokalen Objekte. Der vierte Aufruf bei `0x38f84`
übergibt einen Nullzeiger. Bei `0x1f546` wird die Reservierung gesetzt
und bei `0x1f566` derselbe Index in das zugehörige Objekt geschrieben.
Kein Weg gelangt dazwischen zu einem weiteren Aufruf. Die Freigabe
bei `0xdcb0` löscht beide Reservierungsbits vor der Invalidierung
des Index. Eine frühere interne Freigabe ist zulässig.

| Messaufruf | Objekt relativ zum Rahmen | Freigaben oder Widerruf | Erreichbare Befehlsadressen ab Rückkehr bis zur Grenze |
|---|---:|---|---:|
| Regelung `0x2b84e` | +103 | `0x2b948` | 3.161 |
| Erste PID-Probe `0x3921a` | +150 | `0x393f2`, `0x3979e` | 1.839 |
| Weitere PID-Proben `0x39714` | +147 | `0x39784`, `0x398d8`, `0x399a0`, `0x3b162`, `0x3a7b0` | 5.421 |

Der Lauf verfolgt bei jedem Aufruf sowohl den Funktionskörper als auch
die Fortsetzung. Keine der drei Mengen erreicht vor ihrer Grenze eine
weitere Probenahme oder einen Rücksprung aus der zugehörigen Funktion.
Beim Speichern der PID-Werte kann die Wartefunktion der EEPROM-Ausgabe
die normale Regelung tatsächlich erneut aufrufen. Vorher führt
`0x3a7b0` über `finishAutotune` zum Löschen des Sollwerts am
selben Regler. Der Aufruf mit Leistung null bei `0x2b04c` widerruft
die Reservierung bei `0xdc5c`. Der Kontrolllauf ohne diese Grenze
erreicht die nächste Messung im Graphen.

Damit sind beim Lesen vor der Reservierung beide Kanäle frei. Bei
der Heizfreigabe ist mindestens einer frei. Auf einem solchen Kanal
geht der Bit-3-Test bei `0xd206` oder `0xd216` zum kurzen Rücksprung.
Der Test auf Bit 6 bleibt frei wählbar.

## Vorheriger Überlauf der ADC-Zeitbasis

Ist `heaterBatchPrevious` bei `0xd1ec` null, entfällt der Umweg
über `0xd24c`. Andernfalls gilt vor der Synchronisierung für jeden
Kanal, dass ein gesetztes Gültigkeitsbit 0 ein gesetztes Bit 5 erfordert.
Der einzige Schreiber, der das Vorlaufbyte auf einen positiven Wert
setzen kann, ist `0xd1f4`. Dann sind alle drei Zustände bereits
fortgeschrieben. Ein Prüflauf über alle 256 Eingangsbytes bestätigt
die Eigenschaft nach der Fortschreibung und ihren Erhalt unter den
übrigen Masken. Nur die ADC-Veröffentlichung kann eine neue gültige
Probe liefern. Sie setzt das Vorlaufbyte im selben gesperrten Aufruf
bei `0xe0c8` auf null. Die vollständige Pfadprüfung dieser Rückgaben
läuft im [Aufbau der RX-Tabelle](solo_tx_heater.py).

Im zweiten Fall können die drei Prüfungen bei `0xd1fe`, `0xd20e`
und `0xd21e` das Bit 0 nur frei vorfinden. Der Prüfer vereinigt die
beiden Fälle, die beiden möglichen freien Kanäle und beide Lagen des
Überlaufs. Er behält getrennt die bisherigen Obergrenzen für einen
Fehler und zwei Synchronisierungen. Für die teuerste Heizanforderung
ergeben sich 537 bzw. 536 Takte. Der Test der Altersgrenze allein
senkte das Maximum nicht.

## Abgleich

Der vollständige [Prüflauf](solo_auto.md) und der Einzellauf aus
[solo_auto_sample.py](solo_auto_sample.py) berechnen die sieben
Öffnungen neu. Der Wiederholungslauf prüft die Bindung der Tabellen,
die Lebensdauern und zehn gezielte Befehlsänderungen. Die Voraussetzungen
zu Besitz, Reglerkennung, Initialisierung, Stapel, erhaltenen Registern
und ausbleibenden fremden Schreibzugriffen bleiben bestehen.
Gegenüber dem vorherigen Stand mit TX bis 84 entfällt im breiten
Modell `0xe7a8 × 0x1f412`. Bei TX bis 74 entfallen in beiden Klassen
`0xec24 × 0x1f412` und `0xec26 × 0x1f40e`.
`releaseProof=False`.
