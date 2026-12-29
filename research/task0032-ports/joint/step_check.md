# X44 · Heizfreigabe und erste RX-Folge wiederholen

**Das Paar `0x2d216 × 0xe438` ist bei warmem Vorlauf, ausreichender
E-Kapazität und einem gespeicherten Z-Alter ab 114 Takten abgedeckt.**
Die Timer1-Rückkehr liegt am Schritt, der Vordergrund direkt vor
der Interruptsperre der Heizfreigabe. Der [Nachweis](step_motion.md)
gilt auch für einen späteren TX im selben Timer1. Es braucht dafür
weder eine weitere Wartezeit am Sender noch ein freies Vergleichsflag.

Die Firmware addiert zum [Alter der letzten Z-Flanke](step_third_z.md)
die tatsächlich gutgeschriebenen Perioden. Bei freiem Vergleich reichen
an der ersten Probe `398 + 114 = 512` Takte. Für einen gesetzten
Vergleich prüft der Lauf den [markierten Rückweg](step_retry.md)
gesondert. Bei einem bereits am ersten NOP wartenden TX in fortgesetzter
Fahrt gelten für das [Heizpaar](step_run.md) unter den beiden geprüften
Rückstandsgrenzen noch einfachere Bedingungen. Dort genügt es, einen
E-Aufschub bei gleichzeitig fälligem nominalem Z-Schritt auszuschließen.

## Was offen bleibt

Die [gemeinsamen Bedingungen](progress.md) gelten weiter, insbesondere
die 10.196 gemeinsamen Phasen, ein leerer Empfänger bei TX-Auswahl,
das erste Byteende während TX und mindestens 640 Takte Abstand der
Byteenden. Die [Vorgeschichte](step_any.md) muss die geprüften
Timer0- und Timer3-Bedingungen und die autonome E-Uhr mit I = 36
auch vor TX erfüllen. Die Tabelle zählt offene Paare für TX bis
84 Takte bei beliebigem Angebot. Jede Zeile ergänzt die vorige.

| Voraussetzungen | Fortgesetzte Fahrt | Breit |
|---|---:|---:|
| Bisherige gemeinsame Rechnung | 214 | 273 |
| Warmer Vorlauf | 200 | 261 |
| Dazu E-Aufnahme und Z-Alter ab 114 am Test | 196 | 253 |
| Dazu freies Flag bei `0xe796` in drei Fällen am dritten NOP | 193 | 250 |

Die letzte Zeile verlangt das zusätzliche freie Flag nur vor
`0xe7a8` mit `0xe438`, `0xf08c` und `0x2b4f8`. Dafür reicht mit
den [Voraussetzungen zur Flagbildung](step_third_clock.md) ein
vorheriger TOP ab 1.039. In fortgesetzter Fahrt sind damit alle hier
betrachteten Paare am dritten NOP und am Schritt abgedeckt.

Für [TX ab dem ersten NOP](step_coverage.md) bleiben je nach
Rückstand von 20 bzw. 16 Paaren noch sechs, mit E-Aufnahme drei.
Bei zusätzlich nichtnegativem Z-Alter und vorherigem TOP ab 930
bleibt in beiden Klassen keines. Die kleinere TOP-Grenze setzt die
beiden schon belegten Öffnungen voraus. Die E-Aufnahme kann über
die getrennten Rechnungen [mit Advance](step_capacity_clip.md)
und [ohne Advance](step_capacity_plain.md) nachgewiesen werden.

## Wiederholen

Ab `research/task0032-ports` die [Referenzeingaben](../solo_auto.md#wiederholen)
mit den dort erzeugten Berichten verwenden. Python 3.12.16 mit
NetworkX 3.4.2 und aktiven Assertions wurde geprüft. Der erste Aufruf
verwendet das Referenzpaar. Der zweite prüft zusätzlich die
[einzige Datumsänderung](step_date.md) am Arduino-X44 und übernimmt
die statischen Tabellen einschließlich der Bewegungsbedingungen.

```sh
python3 -B joint/step_check.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 4 --report "$W/heizfreigabe.json"
python3 -B joint/step_check.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/vergleich.json" --date-pair "$W/integration" "$W/3000.zip" \
    --jobs 4 --report "$W/heizfreigabe-3000.json"
python3 -B -m unittest discover -s joint -p '*_test.py'
python3 -B -m unittest discover -s . -p 'solo_auto_*_test.py'
```

Der [Prüfer](step_check.py) baut fehlende Stufen auf. Mit `--refresh`
berechnet er die Projektion und die folgenden Stufen einschließlich
der Bewegungsprüfung neu. Die beiden [RX-Basisberichte](verification.md)
werden dabei nach Prüfung wiederverwendet. Auch bei einem Treffer prüft
er Eingaben, Programme, Vorgänger und Ergebnissummen. Mit vorhandenen
Vorstufen dauerte die letzte Berechnung samt Datumsprüfung lokal
63 Sekunden. Die Wiederholung der Bewegungsprüfung allein dauerte
mit vorhandenem Ergebnis etwa vier Sekunden.
Die [Gegenproben](step_check_test.py) prüfen auch unpassende Modelle,
Vorgänger und Geltungsbereiche. Archive, Cache und Ausgaben bleiben
außerhalb des Repositories.

| Seriell und parallel bytegleich | SHA-256 |
|---|---|
| Bewegung auf Arduino #2995 | `306508646a6aa87415a54cea7652210055522db1efea41c6da712360ee2d05cd` |
| Mit statischer Übertragung auf Arduino #3000 | `fd488ebaa29f340be982da4740fc802f52af244db36c1610601190888202dbc1` |

Der Nachweis endet an der ersten Empfangslücke. Die Übertragung
gilt ausschließlich für die geprüfte Änderung. Tatsächliche
Vorgeschichten, spätere Empfangsfolgen, eine Übertragung auf Native
und die physische Abnahme bleiben offen. `releaseProof=False`.
